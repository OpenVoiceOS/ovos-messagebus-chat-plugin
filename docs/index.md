# OVOS Messagebus Chat Plugin documentation
<!-- agent-hint
covers: the reading order of the docs and one line for each page
source: docs/
generated: no
verify: python3 docs/check_examples.py
see: ../README.md
-->

The plugin gives a persona or a program the answers of a running OVOS instance, turn by turn.
The [README](../README.md) has the install command, one example and the configuration keys.

| Page | What you get there |
| :--- | :--- |
| [Run OVOS as a persona](persona.md) | The persona file and the rules for this use. |
| [Use the plugin from Python](python.md) | The class, its methods, its errors and the limits of streaming. |
| [Configuration](configuration.md) | The connection to the messagebus and the effect of each key. |
| [Sessions between turns](architecture.md) | How a follow-up turn keeps its context. |
| [Message flow](message_flow.md) | The bus messages of one turn and the wait periods. |
| [Development](development.md) | Tests, checks and releases. |
