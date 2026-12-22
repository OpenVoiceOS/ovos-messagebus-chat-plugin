# Message Flow

A single turn from `continue_chat` to `AgentMessage`.

## Turn lifecycle

```
caller                       OVOSMessagebusChatAgent             OVOS bus
  |                                  |                              |
  | continue_chat(messages, sid) --->|                              |
  |                                  | look up the stored session   |
  |                                  | of sid (create if absent)    |
  |                                  | apply lang/units overrides   |
  |                                  |                              |
  |                                  | emit recognizer_loop:utterance ->
  |                                  |   context.session = sess.serialize()
  |                                  |                              |
  |                                  |              (pipeline runs)
  |                                  |                              |
  |                                  |<--- speak (utt #1, session)  |
  |                                  |  query.responses.append      |
  |                                  |  _extend_timeout = True      |
  |                                  |                              |
  |                                  |<--- speak (utt #2, session)  |
  |                                  |  query.responses.append      |
  |                                  |                              |
  |                                  |<--- ovos.utterance.handled    |
  |                                  |  store the session of sid    |
  |                                  |  query.handled.set()         |
  |                                  |                              |
  |<--- AgentMessage(ASSISTANT, ...) |                              |
```

## The session between turns

Turn 1 (`session_id="kitchen"`):

1. No session is stored for `kitchen`, so the agent creates
   `Session(session_id="kitchen")`.
2. It emits the utterance with that session attached.
3. A skill (say, "weather") activates itself and calls `get_response`. It
   changes the session: adds itself to `active_skills`, enters response-mode,
   writes entity context.
4. Every reply message carries the changed session in `context.session`.
5. The agent stores the session of the replies.

Turn 2 (`session_id="kitchen"`):

1. The agent reads the stored session: **the one that turn 1 changed**.
2. It emits the new utterance with that session attached.
3. The "weather" skill sees its own `active_skills` entry and its
   `response-mode` flag, treats the new utterance as a follow-up, and resolves
   the conversation.

See [Architecture](architecture.md#who-owns-the-session) for the ownership rule
and for [late messages](architecture.md#late-messages-of-an-old-round).

## End-of-turn detection

The OVOS pipeline emits exactly one `ovos.utterance.handled` per utterance,
after every skill that wanted to respond has spoken. The agent uses that as
the turn-complete signal.

The rolling timeout handles multi-`speak` responses:

```
speak           -> _extend_timeout = True
speak           -> _extend_timeout = True
... pause ...
(timeout slice elapses with _extend_timeout=True → wait once more)
ovos.utterance.handled -> _extend_timeout = False, handled.set()
```

The wait loop only exits when either `handled` is set or a full `timeout`
slice elapses with no further `speak` activity. This means a skill that
streams sentences one at a time over several seconds still completes cleanly.

## Streaming

`stream_sentences` yields each `speak` content as it arrives instead of
joining at the end. It uses the same end-of-turn detection and the same
rolling timeout. The yield ordering matches the OVOS bus emission order,
which is the order skills emitted their `speak` calls.

## What does *not* flow through this plugin

- Binary payloads (audio data): a different OVOS subsystem entirely.
- Wake-word activation, STT, TTS: the agent's input is already text and its
  output is text.
- Pipeline routing decisions (which skill handles what): owned by OVOS.
- `mycroft.session.update` direct events: the agent does not listen to them.

---
[← Configuration](configuration.md) · [Home](README.md) · [Development →](development.md)
