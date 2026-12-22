"""OVOS messagebus chat agent plugin.

A `ChatEngine` plugin that proxies user utterances to a connected OVOS
messagebus and returns the synthesized response. OVOS keeps no state for a
named session, so the plugin stores the session of each chat and sends it with
the next request. Skills that rely on multi-turn dialog (`get_response`,
common_query disambiguation, context-managed intents) depend on it.
"""
import threading
import uuid
from collections import OrderedDict
from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Optional

from ovos_bus_client import MessageBusClient
from ovos_bus_client.message import Message
from ovos_bus_client.session import Session, SessionManager
from ovos_plugin_manager.templates.agents import (AgentMessage, ChatEngine,
                                                  MessageRole, ToolsArg)
from ovos_utils.log import LOG
from pyee import EventEmitter

from ovos_messagebus_chat_plugin.version import __version__

# Message.context key that OVOS copies from the request to every reply
ROUND_KEY = "messagebus_chat_round"


@dataclass
class _Query:
    """Tracks an in-flight question for a single turn on a given session."""
    utterance: str
    session: Session
    round_id: str = ""
    responses: List[str] = field(default_factory=list)
    handled: threading.Event = field(default_factory=threading.Event)
    _extend_timeout: bool = False


@dataclass
class _Chat:
    """The stored session of one chat and the round that it belongs to."""
    round_id: str
    session: Dict


def _in_round(message: Message, round_id: str) -> bool:
    """False for a late message of another round. A message with no round id passes."""
    return message.context.get(ROUND_KEY, round_id) == round_id


class OVOSMessagebusChatAgent(ChatEngine):
    """Chat engine that runs each turn through the OVOS messagebus pipeline.

    Entry point group: ``opm.agents.chat``.

    Configuration keys:

    - ``autoconnect`` (bool, default ``False``): if ``True``, the plugin opens
      its own ``MessageBusClient`` on init.
    - ``host`` (str, default ``"127.0.0.1"``): OVOS messagebus host.
    - ``port`` (int, default ``8181``): OVOS messagebus port.
    - ``timeout`` (int, default ``30``): per-utterance wait timeout, refreshed
      on each ``speak`` so multi-utterance responses don't truncate.
    - ``source_name`` (str, default ``"messagebus_chat_agent"``): value placed
      on the outgoing message ``context.source``; useful for routing rules.
    - ``max_sessions`` (int, default ``256``): number of chat sessions to keep.
      The least recently used one is dropped first.

    The plugin is the client that owns each named session (OVOS-SESSION-2
    §2.5). It adopts the session of the replies and sends it with the next
    turn of the same ``session_id``. The ``"default"`` session belongs to OVOS,
    and ``SessionManager`` holds it.
    """

    def __init__(self, config: Optional[Dict] = None,
                 bus: Optional[MessageBusClient] = None):
        super().__init__(config=config or {})
        self.bus: Optional[MessageBusClient] = bus
        self.queries: Dict[str, _Query] = {}
        self.chats: "OrderedDict[str, _Chat]" = OrderedDict()
        self._lock = threading.Lock()

        if self.bus is None and self.config.get("autoconnect"):
            host = self.config.get("host", "127.0.0.1")
            port = self.config.get("port", 8181)
            self.bus = MessageBusClient(host=host, port=port, emitter=EventEmitter())
            self.bus.run_in_thread()
            self.bus.connected_event.wait()

        if self.bus is not None:
            self.bind(self.bus)

    def bind(self, bus: MessageBusClient) -> None:
        """Attach this agent to an already-connected messagebus."""
        self.bus = bus
        self.bus.on("speak", self._on_speak)
        self.bus.on("ovos.utterance.handled", self._on_turn_end)

    def _on_speak(self, message: Message) -> None:
        utt = message.data.get("utterance")
        if not utt:
            return
        sess = SessionManager.get(message)
        with self._lock:
            query = self.queries.get(sess.session_id)
            if query is None or not _in_round(message, query.round_id):
                return
            query.responses.append(utt)
            query._extend_timeout = True
            if not query.handled.is_set():
                self._adopt(message, sess)

    def _on_turn_end(self, message: Message) -> None:
        sess = SessionManager.get(message)
        with self._lock:
            self._adopt(message, sess)
            query = self.queries.get(sess.session_id)
            if query is not None and _in_round(message, query.round_id):
                query._extend_timeout = False
                query.handled.set()

    def _adopt(self, message: Message, sess: Session) -> None:
        """Store ``sess`` as the state of its chat. The caller holds the lock."""
        chat = self.chats.get(sess.session_id)
        if chat is not None and _in_round(message, chat.round_id):
            chat.session = sess.serialize()

    def _session_for(self, session_id: str,
                     lang: Optional[str] = None,
                     units: Optional[str] = None) -> Session:
        """Get the stored Session of a chat, or create it. The caller holds the lock."""
        if session_id == "default":
            sess = SessionManager.sessions.get(session_id) or Session(session_id=session_id)
        elif session_id in self.chats:
            sess = Session.deserialize(self.chats[session_id].session)
        else:
            sess = Session(session_id=session_id)
        if lang:
            sess.lang = lang
        if units:
            sess.system_unit = units
        if session_id == "default":
            SessionManager.update(sess)
        return sess

    def _start_round(self, utterance: str, session_id: str,
                     lang: Optional[str], units: Optional[str]) -> _Query:
        """Register a query and send its utterance with the session of the chat."""
        with self._lock:
            sess = self._session_for(session_id, lang=lang, units=units)
            query = _Query(utterance=utterance, session=sess, round_id=uuid.uuid4().hex)
            self.queries[session_id] = query
            if session_id != "default":
                self.chats[session_id] = _Chat(query.round_id, sess.serialize())
                self.chats.move_to_end(session_id)
                if len(self.chats) > self.config.get("max_sessions", 256):
                    self.chats.popitem(last=False)
        self.bus.emit(Message(
            "recognizer_loop:utterance",
            {"utterances": [utterance], "lang": sess.lang},
            {
                "session": sess.serialize(),
                "source": self.config.get("source_name", "messagebus_chat_agent"),
                ROUND_KEY: query.round_id,
            },
        ))
        return query

    def continue_chat(self,
                      messages: List[AgentMessage],
                      session_id: str = "default",
                      lang: Optional[str] = None,
                      units: Optional[str] = None,
                      tools: ToolsArg = None) -> AgentMessage:
        """Run the latest user utterance through the OVOS pipeline.

        Args:
            tools: unused. Accepted for contract conformance with
                ``ChatEngine.continue_chat`` — this engine relays to the OVOS
                intent bus, which has no notion of function/tool selection,
                so ``supports_tools`` stays False and any ``tools`` passed
                here is ignored rather than acted on.
        """
        if self.bus is None:
            raise RuntimeError("OVOSMessagebusChatAgent is not bound to a bus")

        last_user = next(
            (m for m in reversed(messages) if m.role == MessageRole.USER),
            None,
        )
        if last_user is None:
            raise ValueError("no user message in history")

        try:
            query = self._start_round(last_user.content, session_id, lang, units)
            timeout = self.config.get("timeout", 30)
            query.handled.wait(timeout=timeout)
            while query._extend_timeout:
                query._extend_timeout = False
                query.handled.wait(timeout=timeout)

            content = "\n".join(query.responses)
            return AgentMessage(role=MessageRole.ASSISTANT, content=content)
        finally:
            with self._lock:
                self.queries.pop(session_id, None)

    def stream_sentences(self,
                         messages: List[AgentMessage],
                         session_id: str = "default",
                         lang: Optional[str] = None,
                         units: Optional[str] = None) -> Iterable[str]:
        """Yield each `speak` utterance as it arrives.

        Useful for downstream TTS that wants to start vocalising before the
        whole turn is complete.
        """
        if self.bus is None:
            raise RuntimeError("OVOSMessagebusChatAgent is not bound to a bus")

        last_user = next(
            (m for m in reversed(messages) if m.role == MessageRole.USER),
            None,
        )
        if last_user is None:
            raise ValueError("no user message in history")

        try:
            query = self._start_round(last_user.content, session_id, lang, units)
            timeout = self.config.get("timeout", 30)
            while not query.handled.is_set():
                query.handled.wait(timeout=0.5)
                while query.responses:
                    yield query.responses.pop(0)
                if not query.handled.is_set() and not query._extend_timeout:
                    query.handled.wait(timeout=timeout)
                    if not query.responses and not query._extend_timeout:
                        break

            while query.responses:
                yield query.responses.pop(0)
        finally:
            with self._lock:
                self.queries.pop(session_id, None)


__all__ = ["OVOSMessagebusChatAgent", "__version__"]
