#!/usr/bin/env python3
"""Compare the README and docs pages with the source. Standard library only."""
import ast
import json
import re
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "ovos_messagebus_chat_plugin" / "__init__.py"
PAGES = [ROOT / "README.md", *sorted((ROOT / "docs").glob("*.md"))]

errors = []


def check(what, documented, actual):
    print(f"compared: {what}")
    if documented != actual:
        errors.append(f"{what}: docs have {documented!r}, source has {actual!r}")


def table(page, header):
    """The body rows of the table whose first header cell is ``header``."""
    rows, inside = [], False
    for line in (ROOT / page).read_text(encoding="utf-8").splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if line.startswith("|") and cells[0] == header:
            inside = True
        elif inside and line.startswith("|"):
            if not cells[0].startswith(":--"):
                rows.append(cells)
        elif inside:
            break
    return rows


tree = ast.parse(SOURCE.read_text(encoding="utf-8"))
agent = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "OVOSMessagebusChatAgent")
calls = [n for n in ast.walk(tree) if isinstance(n, ast.Call)]

# config keys and defaults
defaults = {}
for call in calls:
    if ast.unparse(call.func) == "self.config.get":
        key = ast.literal_eval(call.args[0])
        value = ast.literal_eval(call.args[1]) if len(call.args) > 1 else False
        defaults[key] = value
documented = {row[0].strip("`"): json.loads(row[1].strip("`")) for row in table("README.md", "Key")}
check("README key table", documented, defaults)

project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
entry_points = project["entry-points"]["opm.agents.chat"]
check("entry point", entry_points, {"ovos-messagebus": "ovos_messagebus_chat_plugin:OVOSMessagebusChatAgent"})

# persona JSON blocks: real handler name, real keys; the README block shows the defaults
for page in PAGES:
    for block in re.findall(r"```json\n(.*?)```", page.read_text(encoding="utf-8"), re.S):
        persona = json.loads(block)
        name = page.relative_to(ROOT)
        check(f"{name} handlers", persona["handlers"], list(entry_points))
        config = persona[persona["handlers"][0]]
        check(f"{name} unknown keys", set(config) - set(defaults), set())
        if page.name == "README.md":
            check(f"{name} values", config, {**defaults, "autoconnect": True})

# method signatures
methods = {n.name: n for n in agent.body if isinstance(n, ast.FunctionDef)}
rows = table("docs/python.md", "Method")
for row in rows:
    shown = ast.parse(f"def {row[0].strip('`')}: pass").body[0]
    name = "__init__" if shown.name == agent.name else shown.name
    real = methods[name].args
    real_names = [a.arg for a in real.args[1:]]
    real_defaults = [ast.unparse(d) for d in real.defaults]
    check(f"signature of {name}",
          ([a.arg for a in shown.args.args], [ast.unparse(d) for d in shown.args.defaults]),
          (real_names, real_defaults))
check("public methods", sorted(ast.parse(f"def {r[0].strip('`')}: pass").body[0].name for r in rows),
      sorted([agent.name] + [n for n in methods if not n.startswith("_")]))

# bus messages
used = {}
for call in calls:
    func = ast.unparse(call.func)
    if func == "self.bus.on":
        used[ast.literal_eval(call.args[0])] = "receives"
    elif func == "Message":
        used[ast.literal_eval(call.args[0])] = "sends"
documented = {row[0].strip("`"): row[1] for row in table("docs/message_flow.md", "Message")}
check("bus message table", documented, used)

# errors
raised = sorted({ast.unparse(n.exc.func) for n in ast.walk(tree) if isinstance(n, ast.Raise)})
check("error table", sorted(r[0].strip("`") for r in table("docs/python.md", "Error")), raised)

# Python blocks parse, and the plugin names that they import exist
classes = {n.name for n in tree.body if isinstance(n, ast.ClassDef)}
for page in PAGES:
    for block in re.findall(r"```python\n(.*?)```", page.read_text(encoding="utf-8"), re.S):
        for node in ast.walk(ast.parse(block)):
            if isinstance(node, ast.ImportFrom) and node.module == "ovos_messagebus_chat_plugin":
                for alias in node.names:
                    check(f"{page.name} import {alias.name}", alias.name in classes, True)
            if isinstance(node, ast.Call) and ast.unparse(node.func) in (agent.name, "agent_class"):
                keywords = {k.arg: k.value for k in node.keywords}
                check(f"{page.name} constructor arguments", set(keywords) - {"config", "bus"}, set())
                if "config" in keywords:
                    keys = ast.literal_eval(keywords["config"])
                    check(f"{page.name} constructor config keys", set(keys) - set(defaults), set())
            if isinstance(node, ast.Call) and ast.unparse(node.func) == "load_chat_plugin":
                check(f"{page.name} plugin name", ast.literal_eval(node.args[0]) in entry_points, True)

# names that the text takes from the source and from the workflow folder
round_key = next(ast.literal_eval(n.value) for n in tree.body
                 if isinstance(n, ast.Assign) and n.targets[0].id == "ROUND_KEY")
for page in [*PAGES, ROOT / "AGENTS.md"]:
    text = page.read_text(encoding="utf-8")
    for key in re.findall(r"context\.(messagebus_[a-z_]+)", text):
        check(f"{page.name} round key", key, round_key)
    for workflow in re.findall(r"([A-Za-z_-]+\.yml)", text):
        check(f"{page.name} workflow {workflow}", (ROOT / ".github" / "workflows" / workflow).is_file(), True)

# the index lists every page, in the order of the footers
index = re.findall(r"^\| \[[^\]]*\]\(([a-z_]+\.md)\)", (ROOT / "docs" / "index.md").read_text(encoding="utf-8"), re.M)
pages = sorted(p.name for p in PAGES[1:] if p.name != "index.md")
check("index page table", sorted(index), pages)
for position, name in enumerate(index):
    footer = (ROOT / "docs" / name).read_text(encoding="utf-8").strip().splitlines()[-1]
    links = dict(re.findall(r"\[(← Prev|Next →)\]\(([a-z_]+\.md)\)", footer))
    wanted = {}
    if position > 0:
        wanted["← Prev"] = index[position - 1]
    if position < len(index) - 1:
        wanted["Next →"] = index[position + 1]
    check(f"footer of {name}", links, wanted)

for error in errors:
    print(f"DIFF {error}")
print(f"differences: {len(errors)}")
sys.exit(1 if errors else 0)
