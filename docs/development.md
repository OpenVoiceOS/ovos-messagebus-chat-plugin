# Development
<!-- agent-hint
covers: how to run the tests and the lint, and how a release happens
source: pyproject.toml, tests/conftest.py, .github/workflows/
generated: no
verify: python3 docs/check_examples.py
see: index.md
-->

This page is for a contributor to the plugin.

## Local setup

```bash
git clone https://github.com/OpenVoiceOS/ovos-messagebus-chat-plugin
cd ovos-messagebus-chat-plugin
uv venv
uv pip install --python .venv/bin/python --prerelease=allow -e ".[test]"
```

## Tests and lint

```bash
.venv/bin/python -m pytest tests/ -v
.venv/bin/python -m pytest tests/ --cov=ovos_messagebus_chat_plugin --cov-report=term-missing
uvx ruff check .
python3 docs/check_examples.py
```

The last command compares the tables of these pages with the source.
CI uses a pinned ruff release, so its findings can differ from the local findings.

The tests use `FakeBus` and start no OVOS instance and no messagebus server.
In a test of two turns, check the session of the `recognizer_loop:utterance` messages.
The fake pipeline must keep no session state, because OVOS keeps none.

## Branches and releases

- Open each pull request against `dev`.
- A merged pull request runs the workflow `release_workflow.yml`. It publishes an alpha to PyPI and proposes a stable release.
- A push to `master` runs `publish_stable.yml`, which publishes the stable release.
- The workflows change `ovos_messagebus_chat_plugin/version.py`. Do not edit it.

A pull request that changes only documentation makes no alpha and no release proposal.
A change to `docs/check_examples.py` is a code change.

---
[← Prev](message_flow.md) · [Home](index.md)
