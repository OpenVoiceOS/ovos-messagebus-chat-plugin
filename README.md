# OVOS Messagebus Chat Plugin
<!-- agent-hint
covers: what the plugin does, how to install it, one example and the configuration keys
source: ovos_messagebus_chat_plugin/__init__.py, pyproject.toml
generated: no
verify: python3 docs/check_examples.py
see: docs/index.md
-->

This [OpenVoiceOS](https://github.com/OpenVoiceOS) chat agent plugin sends a user utterance to a running OVOS instance over its messagebus.
The text that OVOS speaks in reply is the answer.
Use it to give a persona, or your own program, the skills of an OVOS instance.

## Install

```bash
uv pip install --prerelease=allow ovos-messagebus-chat-plugin
```

The package has only prereleases on PyPI. `--prerelease=allow` lets the installer take them.
Install it in the environment of the program that loads the plugin.
That program must be able to connect to the messagebus of the OVOS instance.

## Example

```python
from ovos_bus_client import MessageBusClient
from ovos_plugin_manager.templates.agents import AgentMessage, MessageRole
from ovos_messagebus_chat_plugin import OVOSMessagebusChatAgent

bus = MessageBusClient(host="127.0.0.1", port=8181)
bus.run_in_thread()
bus.connected_event.wait()

agent = OVOSMessagebusChatAgent(bus=bus)
reply = agent.continue_chat(
    [AgentMessage(role=MessageRole.USER, content="what time is it?")],
    session_id="kitchen",
)
print(reply.content)
```

The answer holds the text of each `speak` message of the turn, one on each line.
The text depends on the skills of the OVOS instance.

## Configuration

The plugin takes its settings from the `config` dictionary of its constructor.
It does not read a plugin section of `mycroft.conf`.
In a [persona](docs/persona.md), that dictionary is the block with the plugin name, `ovos-messagebus`:

```json
{
  "name": "Open Voice OS",
  "handlers": ["ovos-messagebus"],
  "ovos-messagebus": {
    "autoconnect": true,
    "host": "127.0.0.1",
    "port": 8181,
    "timeout": 30,
    "source_name": "messagebus_chat_agent",
    "max_sessions": 256
  }
}
```

| Key | Default | Effect |
| :--- | :--- | :--- |
| `autoconnect` | `false` | When true, and you give no `bus`, the plugin opens its own messagebus client. |
| `host` | `"127.0.0.1"` | The messagebus host for `autoconnect`. |
| `port` | `8181` | The messagebus port for `autoconnect`. |
| `timeout` | `30` | The length in seconds of one [wait period](docs/message_flow.md#wait-periods) for the reply. |
| `source_name` | `"messagebus_chat_agent"` | The `context.source` value of each utterance that the plugin sends. |
| `max_sessions` | `256` | The number of [chat sessions](docs/architecture.md) that the plugin keeps in memory. |

## Documentation

| Page | What you get there |
| :--- | :--- |
| [Run OVOS as a persona](docs/persona.md) | The persona file and the rules for this use. |
| [Use the plugin from Python](docs/python.md) | The class, its methods, its errors and the limits of streaming. |
| [Configuration](docs/configuration.md) | The connection to the messagebus and the effect of each key. |
| [Sessions between turns](docs/architecture.md) | How a follow-up turn keeps its context. |
| [Message flow](docs/message_flow.md) | The bus messages of one turn and the wait periods. |
| [Development](docs/development.md) | Tests, checks and releases. |
| [OVOS technical manual: personas](https://openvoiceos.github.io/beta-technical-manual/personas/) | Personas in OVOS, with `ovos-core` as a chat engine. |

## Related projects

- [ovos-bus-client](https://github.com/OpenVoiceOS/ovos-bus-client) gives the messagebus client and the `Session` class.
- [ovos-plugin-manager](https://github.com/OpenVoiceOS/ovos-plugin-manager) defines the `ChatEngine` template and the `opm.agents.chat` entry point group.
- [ovos-persona](https://github.com/OpenVoiceOS/ovos-persona) loads chat agent plugins as persona handlers.

## License

Apache 2.0. See [LICENSE.md](LICENSE.md).

## Credits

Developed by [TigreGótico](https://tigregotico.pt) for
[OpenVoiceOS](https://openvoiceos.org).

[![NGI0 Commons Fund](./ngi.png)](https://nlnet.nl/project/OpenVoiceOS)

This project was funded through the [NGI0 Commons Fund](https://nlnet.nl/commonsfund),
a fund established by [NLnet](https://nlnet.nl) with financial support from the
European Commission's [Next Generation Internet](https://ngi.eu) programme, under
the aegis of [DG Communications Networks, Content and Technology](https://commission.europa.eu/about-european-commission/departments-and-executive-agencies/communications-networks-content-and-technology_en)
under grant agreement No [101135429](https://cordis.europa.eu/project/id/101135429).
