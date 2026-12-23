import threading

import pytest
from ovos_bus_client.message import Message
from ovos_bus_client.session import Session, SessionManager
from ovos_utils.fakebus import FakeBus

from ovos_messagebus_chat_plugin import OVOSMessagebusChatAgent


class CapturingFakeBus(FakeBus):
    """FakeBus that records every emitted Message for assertion."""

    def __init__(self):
        super().__init__()
        self.emitted_msgs = []

    def emit(self, message):
        self.emitted_msgs.append(message)
        super().emit(message)


@pytest.fixture(autouse=True)
def reset_session_manager():
    """Isolate SessionManager state between tests."""
    default = SessionManager.default_session
    SessionManager.sessions = {"default": default}
    yield
    SessionManager.sessions = {"default": default}


@pytest.fixture
def fake_bus():
    return CapturingFakeBus()


@pytest.fixture
def agent(fake_bus):
    return OVOSMessagebusChatAgent(bus=fake_bus, config={"timeout": 2})


def _pipeline_reply(bus: FakeBus, session_id: str, utterances, change=None):
    """Simulate OVOS for the *next* utterance of ``session_id``.

    As in OVOS, nothing about the session is kept between utterances: each
    reply carries the context of the request, with the session that arrived in
    it. ``change`` edits that session, as a skill does. Replies are emitted on
    a separate thread so the agent's blocking `continue_chat` can return.
    """
    fired = threading.Event()

    def _on_utterance(msg):
        if fired.is_set() or msg.context["session"]["session_id"] != session_id:
            return
        fired.set()

        def _respond():
            sess = Session.deserialize(msg.context["session"])
            if change:
                change(sess)
            ctx = {**msg.context, "session": sess.serialize()}
            for utt in utterances:
                bus.emit(Message("speak", {"utterance": utt}, ctx))
            bus.emit(Message("ovos.utterance.handled", {}, ctx))

        threading.Thread(target=_respond, daemon=True).start()

    bus.on("recognizer_loop:utterance", _on_utterance)
