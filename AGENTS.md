# ovos-messagebus-chat-plugin

An OVOS `ChatEngine` plugin (`opm.agents.chat`, entry point `ovos-messagebus`).
It sends one utterance to a running OVOS messagebus and returns the spoken reply.

## Map

| Path | Content |
| :--- | :--- |
| `ovos_messagebus_chat_plugin/__init__.py` | All the code: `OVOSMessagebusChatAgent`, rounds and stored sessions. |
| `ovos_messagebus_chat_plugin/version.py` | Version block. The release workflows edit it. |
| `tests/conftest.py` | `FakeBus` fixtures and the fake OVOS reply helper. |
| `tests/test_session_reuse.py` | Sessions between turns, `get_response`, late messages, two chats. |
| `tests/test_continue_chat.py`, `tests/test_streaming.py` | The two call methods. |
| `tests/test_bus_handlers.py`, `tests/test_statelessness.py`, `tests/test_import.py` | Subscriptions, history, entry point. |
| `docs/` | User and contributor pages. `docs/index.md` gives the order. |

## Setup and tests

```bash
uv venv
uv pip install --python .venv/bin/python --prerelease=allow -e ".[test]"
.venv/bin/python -m pytest tests/ -v
```

CI runs these checks:

- `.github/workflows/build-tests.yml` builds the package, installs it and runs `pytest` on `tests/`.
- `.github/workflows/coverage.yml` runs the tests with `--cov=ovos_messagebus_chat_plugin`. It sets no minimum coverage.
- `.github/workflows/lint.yml` runs `ruff check`. Ruff findings do not fail the job.
- `.github/workflows/opm-check.yml` runs the OPM plugin check.

Check the docs tables against the source with `python3 docs/check_examples.py`.

## Rules that tests enforce

- The entry point `ovos-messagebus` stays in the group `opm.agents.chat`.
- The package exports no solver class.
- `continue_chat` accepts `tools` and ignores it.
- Only the last user message goes to the bus.
- A turn uses the session that the replies of the turn before carried.
- A late message of an earlier round changes nothing when a later round of the chat exists.

## Rules

- Open pull requests against `dev`.
- Do not edit `version.py`.
- When you change a config key, a method signature or a bus message, change the docs tables too.
