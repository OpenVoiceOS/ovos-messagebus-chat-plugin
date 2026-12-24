# Sessions between turns
<!-- agent-hint
covers: which session the plugin sends with each turn and which reply messages change it
source: ovos_messagebus_chat_plugin/__init__.py:OVOSMessagebusChatAgent._session_for, _start_round, _adopt, tests/test_session_reuse.py
generated: no
verify: python3 docs/check_examples.py
see: message_flow.md
-->

A follow-up turn needs the state that the skills of the turn before wrote in the OVOS `Session`.
This state includes the active skills, the intent context, the response mode and the language.

OVOS keeps no state for a named session between utterances (OVOS-SESSION-2 §2.2).
The client of the session keeps it, and this plugin is that client.

## The stored sessions

The plugin keeps one session for each `session_id`, in memory.
A restart of the program removes all of them.

- The first turn of a chat starts with a fresh `Session`. Its language, unit system and pipeline come from the configuration of the program that runs the plugin, unless the call gives `lang` or `units`.
- `lang` and `units` in a call replace the values of the stored session.
- Before the turn ends, each `speak` message that the plugin adds to an answer updates the stored session.
- Each `ovos.utterance.handled` of the open round updates it too, also after the call returned.
- When the number of chats is more than `max_sessions`, the plugin removes one. It removes the chat with the oldest last turn.

A different `session_id` is a different conversation.

## The default session

The session id `default` belongs to the OVOS device (OVOS-SESSION-2 §2.5).
For this id, the plugin does not send its stored copy.
It sends the default session that `SessionManager` holds in the program.

Give each chat its own `session_id`.
A reply that has no round id matches on the session id only.
With `default`, another turn of that session can thus add text to the answer, or end the call.

## History and memory

The plugin keeps no conversation history.
It reads the last user message of `messages` and sends only that text to OVOS.
A memory plugin that adds earlier messages or a system prompt does not change what OVOS receives.

## Late messages of an earlier round

A call can return before OVOS ends the turn.
The messages of that turn can then arrive during the next turn of the same chat.

Each utterance carries a unique id in `context.messagebus_chat_round`.
OVOS copies the context of a request to its replies.
When a reply has the id of an earlier round, the plugin ignores it:

- the text does not enter the answer,
- the open round does not end,
- the stored session does not change.

When no later round exists, a late `ovos.utterance.handled` updates the stored session.

## The answer to a skill question

A skill that uses `get_response` speaks its question and waits.
The next call brings the answer.
The skill then speaks with the context of the first round.

While the session has a `response_mode`, the plugin also accepts the id of that first round.
The first `ovos.utterance.handled` closes the turn.
After that, only a message of the round that gave the stored session can change it, or a message with no round id.

For the timing of this exchange, see [Follow-up questions](configuration.md#follow-up-questions).

---
[← Prev](configuration.md) · [Home](index.md) · [Next →](message_flow.md)
