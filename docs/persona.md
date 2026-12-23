# Run OVOS as a persona
<!-- agent-hint
covers: how to use a running OVOS instance as a handler of an ovos-persona persona
source: ovos_messagebus_chat_plugin/__init__.py, pyproject.toml, ovos-persona: ovos_persona/__init__.py and ovos_persona/solvers.py
generated: no
verify: python3 docs/check_examples.py
see: python.md
-->

A persona can send each question to another OVOS instance and speak the reply of that instance.
Use this to bridge two OVOS installs, for example a container and its host.

## Example

```json
{
  "name": "Open Voice OS",
  "handlers": ["ovos-messagebus"],
  "ovos-messagebus": {
    "autoconnect": true,
    "host": "127.0.0.1",
    "port": 8181
  }
}
```

## Steps

1. Install the plugin and [ovos-persona](https://github.com/OpenVoiceOS/ovos-persona) on the machine that runs the persona.

   ```bash
   uv pip install --prerelease=allow ovos-messagebus-chat-plugin ovos-persona
   ```

   `--prerelease=allow` is necessary: the stable release of ovos-persona does not load chat engines.

2. Save the example as a `.json` file in `~/.config/ovos_persona/`.
3. Set `host` and `port` to the messagebus of the target OVOS instance.
4. Restart the program that loads ovos-persona.
5. Select the persona. The [persona pipeline page](https://openvoiceos.github.io/beta-technical-manual/persona-pipeline/) of the manual tells you how.

## Rules

- Set `autoconnect` to `true`. ovos-persona gives the plugin no messagebus client.
- Without a client, each call fails. ovos-persona then tries the next handler in `handlers`.
- When the reply is empty, ovos-persona also tries the next handler.
- ovos-persona creates the plugin when it loads the persona. The load waits until the [connection opens](configuration.md#connection).
- Do not use this persona on the OVOS instance that it connects to. The utterance goes through the pipeline of that instance, so the persona can receive its own request.
- The plugin has no key for a password or an access key. It connects directly to the messagebus.

## What the persona sends

ovos-persona gives the plugin the session id, the language and the unit system of the current session.
The plugin sends only the last user message.
See [Sessions between turns](architecture.md) for the state that the target instance receives.

The session id `default` is the session of the target device itself.
A request that carries it shares that session with the local user of the target.

ovos-persona reads the reply through `stream_sentences`.
A sentence can reach you late: see the [limits of streaming](python.md#limits-of-stream_sentences).

---
[Home](index.md) · [Next →](python.md)
