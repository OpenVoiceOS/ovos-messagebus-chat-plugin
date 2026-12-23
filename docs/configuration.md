# Configuration
<!-- agent-hint
covers: how the plugin connects to the messagebus and what each configuration key changes
source: ovos_messagebus_chat_plugin/__init__.py:OVOSMessagebusChatAgent.__init__
generated: no
verify: python3 docs/check_examples.py
see: architecture.md
-->

This page tells you how the plugin gets a messagebus client and what each key changes.
The [README](../README.md#configuration) has the key table with the defaults.

## Connection

The plugin needs a messagebus client. It gets one in one of three ways.

| Way | Use |
| :--- | :--- |
| `autoconnect: true` | The plugin creates the client from `host` and `port`. |
| `OVOSMessagebusChatAgent(bus=client)` | Your program gives a connected client. |
| `agent.bind(client)` | Your program attaches a connected client after the constructor. |

```python
agent = OVOSMessagebusChatAgent(bus=existing_bus, config={"timeout": 15})
```

A `bus` argument has priority over `autoconnect`.
The plugin then does not use `host` or `port`.

With `autoconnect`, the constructor returns only after the connection opens.
When no messagebus answers, the constructor continues to wait.

The plugin always gives `host` and `port` to the client, so the `websocket` section of `mycroft.conf` does not set them.
The plugin has no key for the route or for TLS.
The messagebus client reads them from that section, and the default route is `/core`.

## Keys

- `timeout` sets the length of one [wait period](message_flow.md#wait-periods). A skill that speaks first after a longer time gives an empty answer.
- `source_name` sets `context.source` of each utterance. Rules on the OVOS side can use it to identify this traffic.
- `max_sessions` limits the number of chats that the plugin keeps. See [Sessions between turns](architecture.md#the-stored-sessions).

## Follow-up questions

A skill can ask a question and wait for the answer with `get_response`.
OVOS does not end the turn during this wait.
While the turn is open, `continue_chat` returns the question `timeout` to two times `timeout` seconds after it.

The skill waits in listen windows of `get_response_timeout` seconds.
This is a key of the `skills` section of the OVOS configuration, and its default in ovos-workshop is 20.
With the plugin default `timeout` of 30, the skill can stop its wait before your program receives the question.
For follow-up questions, set `timeout` to half of `get_response_timeout` or less.

---
[← Prev](python.md) · [Home](index.md) · [Next →](architecture.md)
