# Message flow
<!-- agent-hint
covers: the bus messages of one turn and when a call returns
source: ovos_messagebus_chat_plugin/__init__.py:OVOSMessagebusChatAgent.bind, _start_round, continue_chat, stream_sentences
generated: no
verify: python3 docs/check_examples.py
see: development.md
-->

One call sends one utterance and collects the replies for its session.

```mermaid
sequenceDiagram
    participant C as Caller
    participant P as Plugin
    participant O as OVOS messagebus
    C->>P: continue_chat(messages, session_id)
    P->>O: recognizer_loop:utterance
    O-->>P: speak
    O-->>P: speak
    O-->>P: ovos.utterance.handled
    P-->>C: AgentMessage
```

## Bus messages

| Message | Direction | Content that the plugin uses |
| :--- | :--- | :--- |
| `recognizer_loop:utterance` | sends | data `utterances`, `lang`; context `session`, `source`, `messagebus_chat_round` |
| `speak` | receives | data `utterance`; context `session`, `messagebus_chat_round` |
| `ovos.utterance.handled` | receives | context `session`, `messagebus_chat_round` |

The plugin matches a reply to a call by the session id.
A reply with no session in its context counts as the session `default`.
The [round id](architecture.md#late-messages-of-an-earlier-round) rejects a reply of an earlier turn.

## Wait periods

`continue_chat` waits for `ovos.utterance.handled` in periods of `timeout` seconds.

1. When `ovos.utterance.handled` arrives, the call returns.
2. When a period ends and a `speak` arrived during it, the call waits one more period.
3. When a period ends with no `speak`, the call returns the text that it has.

The call joins the texts of the `speak` messages with newlines.
When none arrived, the answer is an empty string.

`stream_sentences` uses other wait rules.
See its [limits](python.md#limits-of-stream_sentences).

---
[← Prev](architecture.md) · [Home](index.md) · [Next →](development.md)
