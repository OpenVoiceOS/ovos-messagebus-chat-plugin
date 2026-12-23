# Architecture

```
                    +------------------------+
                    |   ChatEngine consumer  |
                    | (ovos-persona, pipeline|
                    |  matchers, tests, ...) |
                    +-----------+------------+
                                |
              continue_chat(messages, session_id, lang, units)
                                |
                                v
                    +------------------------+
                    | OVOSMessagebusChatAgent|       opm.agents.chat
                    | (this package)         |       entry point
                    +-----------+------------+
                                |
                  recognizer_loop:utterance + context.session
                                |
                                v
                       +-----------------+
                       |   OVOS bus      |
                       +--------+--------+
                                |
              speak ... speak ... ovos.utterance.handled
                                |
                                v
                       (responses collected,
                        Session state mutated
                        by skills/pipeline)
```

## Responsibilities

`OVOSMessagebusChatAgent` does three things, nothing more:

1. **Looks up the stored `Session`** of the call's `session_id`. If absent,
   creates a fresh one.
2. **Emits one `recognizer_loop:utterance`** on the OVOS bus, with the latest
   user utterance from the `messages` argument and the serialized `Session`
   attached to `context.session`.
3. **Collects `speak` messages** addressed to that `session_id` until the
   pipeline emits `ovos.utterance.handled`, then returns the joined content as
   an `AgentMessage(role=ASSISTANT, ...)`. The session of these messages
   replaces the stored one.

It does **not** own:

- The `"default"` session. OVOS owns it, and the plugin reads it from
  `SessionManager`.
- TTS, STT, audio output. Those live elsewhere in the OVOS stack.
- Conversation history. The caller passes `messages` on every call. The agent
  reads only the latest user message and lets OVOS handle the rest through the
  stored Session.
- Multi-skill orchestration, common_query disambiguation, dialog flow. The
  OVOS pipeline owns all of this. The agent just hands the utterance over.

## Who owns the session

OVOS holds no state for a named session between utterances. The client that
uses a named `session_id` is the store for its state (OVOS-SESSION-2 §2.2 and
§2.5), and `SessionManager` keeps only the `"default"` session. This plugin is
that client.

`OVOSMessagebusChatAgent.chats` holds one serialized session per `session_id`,
in memory. The `max_sessions` setting limits their number, and the session with
the oldest last turn is dropped first.

The plugin adopts the session of each `speak` that it returns to the caller,
and of each `ovos.utterance.handled`. The latter is the recommended point for a
client to adopt a session (OVOS-SESSION-2 §3.3).

## Multi-turn semantics

Each `continue_chat` call:

1. Reads the stored session of the `session_id`, or creates one.
2. Sends the utterance with that session attached.
3. OVOS skills change the session: they activate themselves, write to
   `IntentContextManager`, enter response-mode, and change `lang`. Every reply
   message carries the changed session in `context.session`.
4. The plugin stores the session of the replies.
5. The next `continue_chat` with the same `session_id` sends that session.

This is what makes `MycroftSkill.get_response()`, common_query
disambiguation, and context-managed intent matching work across turns.

## Late messages of an old round

A call can time out while OVOS still works on the request. The messages of that
round can then arrive during or after the next round of the same chat, and the
bus guarantees no order.

Each request carries a unique id in `context.messagebus_chat_round`. OVOS copies
the context of a request to its replies. When a reply carries the id of an older
round, the plugin ignores it: it adds no text to the answer, does not end the
open round and does not replace the session. When no newer round exists, the
session of a late `ovos.utterance.handled` is adopted.

There is one exception: the answer to `get_response`. The handler of round 1
asks a question and waits. Round 2 brings the answer, but the skill then speaks
and ends with the context of round 1, and OVOS sends no
`ovos.utterance.handled` for round 2 until its handler timeout. While a skill
waits, the session has a `response_mode`. When the session of a new request or
the stored one has it, the plugin also accepts the id of the round that this
session came from, for each new round until the wait ends.

The first `ovos.utterance.handled` closes the turn, and only messages of its
round can change the session after that. The later marker of round 2 carries a
session from before the end of the wait, so it is ignored.

A reply without the id is matched by `session_id` only.

## Layering: this agent keeps no history, memory plugins are a no-op

`OVOSMessagebusChatAgent` treats every `continue_chat` call as a **one-off
query**. It reads only the latest `MessageRole.USER` entry from `messages`
and ignores the rest. It does not store history, summarize prior turns,
embed anything, or carry conversation context across calls in its own state.

This is intentional. AgentMemory plugins (`opm.agents.memory`,
`AgentContextManager` and friends) exist to augment the `messages` list:
prepend recall, inject summaries, retrieve embeddings, all **before** a
`ChatEngine` sees it. Layering one in front of this agent is supported and
recommended for LLM-style memory. As far as this agent is concerned, that
layering has **no effect on how the OVOS pipeline behaves**. The agent only
forwards the most recent user utterance to the bus, exactly as if it arrived
from a microphone.

What makes multi-turn conversations work is not memory at the agent layer.
It is **the OVOS session that travels with each turn**:

- `active_skills`, response-mode flags, intent-context entities, and language
  all live on the `Session` object.
- Skills change it, and each reply carries it back.
- The plugin stores it and sends it with the next turn of the same
  `session_id`.

If a caller
changes `session_id` between turns, OVOS sees a brand-new conversation. That
is the correct, documented behavior, not a bug.

In short:

| Concern                                            | Lives where                                     |
|----------------------------------------------------|-------------------------------------------------|
| Conversation history fed to an LLM                 | `opm.agents.memory` plugin (separate package)   |
| OVOS pipeline state (skills, context, dialog flow) | `Session`, stored per chat by this plugin       |
| Forwarding a turn to the OVOS bus                  | This plugin                                     |

The three layers compose cleanly because they own disjoint slices of state.

## Threading

- The OVOS `MessageBusClient` (when autoconnected) runs its own background
  thread.
- `_on_speak` and `_on_turn_end` execute on the bus thread.
- `continue_chat` and `stream_sentences` execute on the caller's thread and
  block on `query.handled.wait()`.
- An internal `Lock` guards `self.queries` and `self.chats` because the bus
  thread and the caller thread both touch them.

## End-of-turn signal

The plugin treats `ovos.utterance.handled` as authoritative for "this turn is
done." Skills emit zero or more `speak` messages, then the pipeline emits
exactly one `ovos.utterance.handled`. A rolling timeout
(`_extend_timeout`) protects against pipelines that pause between speaks
without the agent giving up too early.

If `ovos.utterance.handled` never arrives, the configured `timeout` bounds
the wait and the agent returns whatever it has.

---
[Home](README.md) · [Configuration →](configuration.md)
