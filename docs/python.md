# Use the plugin from Python
<!-- agent-hint
covers: the constructor, the methods, the errors and the streaming limits of OVOSMessagebusChatAgent
source: ovos_messagebus_chat_plugin/__init__.py:OVOSMessagebusChatAgent
generated: no
verify: python3 docs/check_examples.py
see: configuration.md
-->

This page is for a program that calls the plugin directly.

## Example

```python
from ovos_plugin_manager.agents import load_chat_plugin
from ovos_plugin_manager.templates.agents import AgentMessage, MessageRole

agent_class = load_chat_plugin("ovos-messagebus")
agent = agent_class(config={"autoconnect": True, "host": "127.0.0.1", "port": 8181})

messages = [AgentMessage(role=MessageRole.USER, content="what time is it?")]
for sentence in agent.stream_sentences(messages, session_id="kitchen"):
    print(sentence)
```

The class is also importable as `ovos_messagebus_chat_plugin.OVOSMessagebusChatAgent`.
Its entry point is `ovos-messagebus`, in the group `opm.agents.chat`.

## Methods

| Method | Result |
| :--- | :--- |
| `OVOSMessagebusChatAgent(config=None, bus=None)` | The agent. With a `bus`, it subscribes to the bus at once. |
| `bind(bus)` | Attaches an agent that has no bus to a connected messagebus client. |
| `continue_chat(messages, session_id="default", lang=None, units=None, tools=None)` | One `AgentMessage` with role `assistant`. |
| `stream_sentences(messages, session_id="default", lang=None, units=None)` | An iterator with one string for each `speak` message. |

- `messages` is a list of `AgentMessage`. The plugin sends only the last message with role `user`.
- `session_id` selects the chat. See [Sessions between turns](architecture.md).
- `lang` and `units` replace the language and the unit system of the session.
- `tools` has no effect: the plugin does not support tools.

`ChatEngine`, the base class from ovos-plugin-manager, also gives `get_response(utterance)` and `stream_tokens(messages)`.
Both call `continue_chat`.

## Errors

| Error | Cause |
| :--- | :--- |
| `RuntimeError` | The agent has no messagebus client. |
| `ValueError` | `messages` has no message with role `user`. |

`stream_sentences` raises these errors at the first iteration.

When no `speak` message arrives, the answer is empty and no error occurs.

## Limits of stream_sentences

`stream_sentences` does not always yield a sentence when the sentence arrives.

- When no `speak` arrives in the first 0.5 seconds, the method waits before the first yield. It waits for the end of the turn, at most `timeout` seconds.
- After the first `speak`, `timeout` does not apply. The iteration ends only on `ovos.utterance.handled`.

A skill that asks a question keeps the turn open.
The iteration then continues until OVOS ends the turn.
`continue_chat` ends after its [wait periods](message_flow.md#wait-periods) in the same case.

## Calls at the same time

Calls with different `session_id` values can run at the same time.
Do not run two calls with the same `session_id` at the same time.
The first call then receives no more replies.

---
[← Prev](persona.md) · [Home](index.md) · [Next →](configuration.md)
