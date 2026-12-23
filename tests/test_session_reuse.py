"""Follow-up turns: the session that OVOS returns must go out with the next turn.

OVOS keeps no state for a named session (OVOS-SESSION-2 §2.2), so the fake
pipeline of these tests keeps none either. Everything is checked on the
utterance messages that reach the bus.
"""
import threading
import time

import pytest
from ovos_bus_client.message import Message
from ovos_bus_client.session import Session, SessionManager
from ovos_plugin_manager.templates.agents import AgentMessage, MessageRole

from ovos_messagebus_chat_plugin import OVOSMessagebusChatAgent
from tests.conftest import _pipeline_reply


def _user(content):
    return [AgentMessage(role=MessageRole.USER, content=content)]


def _requests(bus, session_id):
    return [m for m in bus.emitted_msgs
            if m.msg_type == "recognizer_loop:utterance"
            and m.context["session"]["session_id"] == session_id]


def _active(message):
    return [skill[0] for skill in message.context["session"]["active_skills"]]


def _activate(skill_id):
    return lambda sess: sess.activate_skill(skill_id)


def _speak(request, utterance, skill_id=None, msg_type="speak"):
    """A reply to ``request`` from a skill that activated itself."""
    sess = Session.deserialize(request.context["session"])
    if skill_id:
        sess.activate_skill(skill_id)
    return Message(msg_type, {"utterance": utterance},
                   {**request.context, "session": sess.serialize()})


class TestFollowUp:
    def test_active_skill_reaches_the_next_turn(self, agent, fake_bus):
        _pipeline_reply(fake_bus, "kitchen", ["which city?"], _activate("weather.skill"))
        agent.continue_chat(_user("weather please"), session_id="kitchen")
        _pipeline_reply(fake_bus, "kitchen", ["it is sunny"])
        agent.continue_chat(_user("london"), session_id="kitchen")

        first, second = _requests(fake_bus, "kitchen")
        assert _active(first) == []
        assert _active(second) == ["weather.skill"]

    def test_context_value_reaches_the_next_turn(self, agent, fake_bus):
        def remember(sess):
            sess.context.inject_context({"data": [("london", "City")], "key": "london"}, {})

        _pipeline_reply(fake_bus, "kitchen", ["it is sunny in london"], remember)
        agent.continue_chat(_user("weather in london"), session_id="kitchen")
        _pipeline_reply(fake_bus, "kitchen", ["rain"])
        agent.continue_chat(_user("and tomorrow?"), session_id="kitchen")

        sess = Session.deserialize(_requests(fake_bus, "kitchen")[1].context["session"])
        assert [e["key"] for e in sess.context.get_context()] == ["london"]

    def test_state_survives_a_silent_second_turn(self, agent, fake_bus):
        _pipeline_reply(fake_bus, "kitchen", ["ok"], _activate("weather.skill"))
        agent.continue_chat(_user("one"), session_id="kitchen")
        _pipeline_reply(fake_bus, "kitchen", [])
        agent.continue_chat(_user("two"), session_id="kitchen")
        _pipeline_reply(fake_bus, "kitchen", ["ok"])
        agent.continue_chat(_user("three"), session_id="kitchen")
        assert _active(_requests(fake_bus, "kitchen")[2]) == ["weather.skill"]

    def test_streamed_turn_keeps_the_session(self, agent, fake_bus):
        _pipeline_reply(fake_bus, "kitchen", ["which city?"], _activate("weather.skill"))
        list(agent.stream_sentences(_user("weather please"), session_id="kitchen"))
        _pipeline_reply(fake_bus, "kitchen", ["it is sunny"])
        list(agent.stream_sentences(_user("london"), session_id="kitchen"))
        assert _active(_requests(fake_bus, "kitchen")[1]) == ["weather.skill"]

    def test_language_of_the_first_turn_is_kept(self, agent, fake_bus):
        _pipeline_reply(fake_bus, "lab", ["ok"])
        agent.continue_chat(_user("hej"), session_id="lab", lang="sv-se")
        _pipeline_reply(fake_bus, "lab", ["ok"])
        agent.continue_chat(_user("tack"), session_id="lab")
        assert _requests(fake_bus, "lab")[1].data["lang"].lower() == "sv-se"


class TestGetResponse:
    """The skill answers with the context of the round that asked the question."""

    def _ask(self, fake_bus, session_id="kitchen"):
        """Round 1: the skill asks and waits, so OVOS sends no end marker."""
        agent = OVOSMessagebusChatAgent(bus=fake_bus, config={"timeout": 0.1})
        waiting = {}

        def on_utterance(msg):
            sess = Session.deserialize(msg.context["session"])
            sess.enable_response_mode("weather.skill")
            waiting["context"] = {**msg.context, "session": sess.serialize()}
            fake_bus.emit(Message("speak", {"utterance": "which city?"}, waiting["context"]))

        fake_bus.once("recognizer_loop:utterance", on_utterance)
        assert agent.continue_chat(_user("weather"), session_id=session_id).content == "which city?"
        agent.config["timeout"] = 2
        return agent, waiting["context"]

    def _finish(self, fake_bus, context, text):
        """The waiting handler gets its answer, speaks and ends."""
        sess = Session.deserialize(context["session"])
        sess.disable_response_mode("weather.skill")
        ctx = {**context, "session": sess.serialize()}
        fake_bus.once("recognizer_loop:utterance", lambda _: threading.Thread(target=lambda: (
            fake_bus.emit(Message("speak", {"utterance": text}, ctx)),
            fake_bus.emit(Message("ovos.utterance.handled", {}, ctx))), daemon=True).start())

    def _check_normal_turn(self, agent, fake_bus, session_id="kitchen"):
        _pipeline_reply(fake_bus, session_id, ["hi"])
        assert agent.continue_chat(_user("hello"), session_id=session_id).content == "hi"
        assert "response_mode" not in _requests(fake_bus, session_id)[-1].context["session"]

    @pytest.mark.parametrize("session_id", ["kitchen", "default"])
    def test_answer_has_the_id_of_the_first_round(self, fake_bus, session_id):
        agent, context = self._ask(fake_bus, session_id)
        self._finish(fake_bus, context, "weather in lisbon")
        assert agent.continue_chat(_user("lisbon"), session_id=session_id).content == "weather in lisbon"
        self._check_normal_turn(agent, fake_bus, session_id)

    def test_default_session_opens_the_wait_after_the_question(self, fake_bus):
        """OVOS publishes its own session apart from the ``speak`` message."""
        agent = OVOSMessagebusChatAgent(bus=fake_bus, config={"timeout": 0.1})
        seen = []
        fake_bus.once("recognizer_loop:utterance", lambda msg: (
            seen.append(msg),
            fake_bus.emit(Message("speak", {"utterance": "which city?"}, msg.context))))
        assert agent.continue_chat(_user("weather")).content == "which city?"
        agent.config["timeout"] = 2
        self._finish(fake_bus, seen[0].context, "weather in lisbon")
        SessionManager.sessions["default"].enable_response_mode("weather.skill")
        try:
            assert agent.continue_chat(_user("lisbon")).content == "weather in lisbon"
        finally:
            SessionManager.sessions["default"].disable_response_mode("weather.skill")

    def test_second_question_of_the_same_handler(self, fake_bus):
        agent, context = self._ask(fake_bus)
        agent.config["timeout"] = 0.1
        fake_bus.once("recognizer_loop:utterance", lambda _: fake_bus.emit(
            Message("speak", {"utterance": "which city, again?"}, context)))
        assert agent.continue_chat(_user("mumble"), session_id="kitchen").content == "which city, again?"
        # a turn with no answer at all does not lose the wait
        assert agent.continue_chat(_user("mumble"), session_id="kitchen").content == ""
        agent.config["timeout"] = 2
        self._finish(fake_bus, context, "weather in lisbon")
        assert agent.continue_chat(_user("lisbon"), session_id="kitchen").content == "weather in lisbon"
        self._check_normal_turn(agent, fake_bus)

    def test_late_end_of_the_answer_round_does_not_reopen_the_wait(self, fake_bus):
        agent, context = self._ask(fake_bus)
        self._finish(fake_bus, context, "weather in lisbon")
        agent.continue_chat(_user("lisbon"), session_id="kitchen")
        answer_round = _requests(fake_bus, "kitchen")[1]
        assert "response_mode" in answer_round.context["session"]
        fake_bus.emit(Message("ovos.utterance.handled", {}, answer_round.context))
        self._check_normal_turn(agent, fake_bus)


class TestIsolation:
    def test_two_chats_at_the_same_time_do_not_mix(self, fake_bus):
        agent = OVOSMessagebusChatAgent(bus=fake_bus, config={"timeout": 5})
        arrived = threading.Barrier(3, timeout=5)
        answers = {}

        def ask(session_id, text):
            answers[session_id] = agent.continue_chat(_user(text), session_id=session_id).content

        def on_utterance(msg):
            # answer nobody before both requests are open
            threading.Thread(target=lambda: (arrived.wait(), respond(msg)), daemon=True).start()

        def respond(msg):
            session_id = msg.context["session"]["session_id"]
            fake_bus.emit(_speak(msg, f"answer for {session_id}", f"{session_id}.skill"))
            fake_bus.emit(_speak(msg, "", f"{session_id}.skill", "ovos.utterance.handled"))

        fake_bus.on("recognizer_loop:utterance", on_utterance)
        for turn in ("one", "two"):
            threads = [threading.Thread(target=ask, args=(sid, turn)) for sid in ("kitchen", "office")]
            for t in threads:
                t.start()
            arrived.wait()
            for t in threads:
                t.join(10)
            assert answers == {"kitchen": "answer for kitchen", "office": "answer for office"}

        assert _active(_requests(fake_bus, "kitchen")[1]) == ["kitchen.skill"]
        assert _active(_requests(fake_bus, "office")[1]) == ["office.skill"]

    def test_least_recently_used_session_is_dropped(self, fake_bus):
        agent = OVOSMessagebusChatAgent(bus=fake_bus, config={"timeout": 2, "max_sessions": 2})
        for sid in ("a", "b", "a", "c", "a", "b"):
            _pipeline_reply(fake_bus, sid, ["ok"], _activate("some.skill"))
            agent.continue_chat(_user("hi"), session_id=sid)
        assert list(agent.chats) == ["a", "b"]
        assert _active(_requests(fake_bus, "a")[2]) == ["some.skill"]
        assert _active(_requests(fake_bus, "b")[1]) == []


class TestLateMessages:
    def _time_out(self, fake_bus):
        agent = OVOSMessagebusChatAgent(bus=fake_bus, config={"timeout": 0.1})
        agent.continue_chat(_user("slow question"), session_id="kitchen")
        agent.config["timeout"] = 2
        return agent, _requests(fake_bus, "kitchen")[0]

    def test_late_end_of_an_old_round_does_not_replace_a_newer_session(self, fake_bus):
        agent, old = self._time_out(fake_bus)
        _pipeline_reply(fake_bus, "kitchen", ["ok"], _activate("new.skill"))
        agent.continue_chat(_user("second question"), session_id="kitchen")
        fake_bus.emit(_speak(old, "late answer", "old.skill"))
        fake_bus.emit(_speak(old, "", "old.skill", "ovos.utterance.handled"))

        _pipeline_reply(fake_bus, "kitchen", ["ok"])
        agent.continue_chat(_user("third question"), session_id="kitchen")
        assert _active(_requests(fake_bus, "kitchen")[2]) == ["new.skill"]

    def test_late_answer_does_not_end_the_open_round(self, fake_bus):
        agent, old = self._time_out(fake_bus)

        def on_utterance(msg):
            def respond():
                fake_bus.emit(_speak(old, "late answer", "old.skill"))
                fake_bus.emit(_speak(old, "", "old.skill", "ovos.utterance.handled"))
                fake_bus.emit(_speak(msg, "right answer", "new.skill"))
                fake_bus.emit(_speak(msg, "", "new.skill", "ovos.utterance.handled"))
            threading.Thread(target=respond, daemon=True).start()

        fake_bus.on("recognizer_loop:utterance", on_utterance)
        assert agent.continue_chat(_user("second"), session_id="kitchen").content == "right answer"

    def test_late_end_is_adopted_when_no_newer_round_exists(self, fake_bus):
        agent, old = self._time_out(fake_bus)
        fake_bus.emit(_speak(old, "", "slow.skill", "ovos.utterance.handled"))
        _pipeline_reply(fake_bus, "kitchen", ["ok"])
        agent.continue_chat(_user("second question"), session_id="kitchen")
        assert _active(_requests(fake_bus, "kitchen")[1]) == ["slow.skill"]

    def test_reply_without_a_round_id_is_accepted(self, agent, fake_bus):
        def on_utterance(msg):
            sess = Session.deserialize(msg.context["session"])
            sess.activate_skill("plain.skill")
            ctx = {"session": sess.serialize()}
            threading.Thread(target=lambda: (
                fake_bus.emit(Message("speak", {"utterance": "hi"}, ctx)),
                fake_bus.emit(Message("ovos.utterance.handled", {}, ctx))), daemon=True).start()

        fake_bus.on("recognizer_loop:utterance", on_utterance)
        assert agent.continue_chat(_user("one"), session_id="kitchen").content == "hi"
        agent.continue_chat(_user("two"), session_id="kitchen")
        assert _active(_requests(fake_bus, "kitchen")[1]) == ["plain.skill"]

    def test_round_that_times_out_leaves_the_newer_query_open(self, fake_bus):
        agent = OVOSMessagebusChatAgent(bus=fake_bus, config={"timeout": 0.3})
        first = threading.Thread(target=agent.continue_chat, args=(_user("one"),),
                                 kwargs={"session_id": "kitchen"})
        first.start()
        while not _requests(fake_bus, "kitchen"):
            time.sleep(0.01)
        agent.config["timeout"] = 5

        def on_utterance(msg):
            def respond():
                first.join(5)
                fake_bus.emit(_speak(msg, "second answer"))
                fake_bus.emit(_speak(msg, "", msg_type="ovos.utterance.handled"))
            threading.Thread(target=respond, daemon=True).start()

        fake_bus.on("recognizer_loop:utterance", on_utterance)
        assert agent.continue_chat(_user("two"), session_id="kitchen").content == "second answer"
