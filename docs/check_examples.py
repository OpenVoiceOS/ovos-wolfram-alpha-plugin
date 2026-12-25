#!/usr/bin/env python3
"""Compare the tables and examples of the pages with the source files.

Standard library only: the package is read as an AST and is not imported.
"""
import ast
import json
import re
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCE = (ROOT / "ovos_wolfram_alpha_plugin" / "__init__.py").read_text(encoding="utf-8")
TREE = ast.parse(SOURCE)
CLASSES = {n.name: n for n in TREE.body if isinstance(n, ast.ClassDef)}
PAGES = [ROOT / "README.md"] + sorted((ROOT / "docs").glob("*.md"))
errors = []


def compare(what, documented, code):
    print(f"compared {what}: {len(code)} in the code")
    if documented != code:
        errors.append(f"{what}: pages have {documented}, code has {code}")


def rows(page, first_header):
    """Cells of the table whose first header is ``first_header``, without backticks."""
    found, inside = [], False
    for line in (ROOT / page).read_text(encoding="utf-8").splitlines():
        cells = [c.strip().replace("`", "") for c in line.strip().strip("|").split("|")]
        if not line.startswith("|"):
            inside = False
        elif cells[0] == first_header:
            inside = True
        elif inside and not cells[0].startswith(":"):
            found.append(cells)
    return found


def methods(cls):
    return {n.name: n for n in CLASSES[cls].body if isinstance(n, ast.FunctionDef)}


def constant(cls, name):
    for node in CLASSES[cls].body:
        if isinstance(node, (ast.Assign, ast.AnnAssign)):
            target = node.targets[0] if isinstance(node, ast.Assign) else node.target
            if target.id == name:
                return ast.literal_eval(node.value)
    raise KeyError(name)


def config_keys(cls):
    keys = {}
    for node in ast.walk(CLASSES[cls]):
        if isinstance(node, ast.Call) and ast.unparse(node.func) == "self.config.get":
            default = ast.literal_eval(node.args[1]) if len(node.args) > 1 else None
            keys[node.args[0].value] = "none" if default is None else json.dumps(default)
    return keys


# entry points
project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
entry_points = {(group, name, target.split(":")[1])
                for group, items in project["entry-points"].items()
                for name, target in items.items()}
compare("entry points", {tuple(r) for r in rows("README.md", "Group")}, entry_points)

# configuration keys
compare("engine keys",
        {r[0]: r[1] for r in rows("README.md", "Key")},
        config_keys("WolframAlphaRetrievalEngine"))
compare("toolbox keys", {"appid"} if "one configuration key, `appid`" in
        (ROOT / "docs/toolbox.md").read_text(encoding="utf-8") else set(),
        set(config_keys("WolframAlphaToolbox")))

# tool name and arguments
tool_args = {}
for node in CLASSES["SearchWolframAlphaArgs"].body:
    if isinstance(node, ast.AnnAssign):
        default = node.value.args[0]
        tool_args[node.target.id] = "required" if default.value is Ellipsis else default.value
compare("tool arguments", {r[0]: r[1] for r in rows("docs/toolbox.md", "Argument")}, tool_args)
tools = {kw.value.value for node in ast.walk(CLASSES["WolframAlphaToolbox"])
         if isinstance(node, ast.Call) and ast.unparse(node.func) == "AgentTool"
         for kw in node.keywords if kw.arg == "name"}
compare("tool name", set(re.findall(r"one tool, `(\w+)`",
        (ROOT / "docs/toolbox.md").read_text(encoding="utf-8"))), tools)

# endpoints and timeouts
endpoints = {}
for name, func in methods("WolframAlphaApi").items():
    urls = [n.value.value for n in ast.walk(func)
            if isinstance(n, ast.Assign) and ast.unparse(n.targets[0]) == "url"]
    if urls:
        timeout = "REQUEST_TIMEOUT"
        for node in ast.walk(func):
            if isinstance(node, ast.keyword) and node.arg == "timeout":
                timeout = node.value.attr
        endpoints[name] = (urls[0], f"{constant('WolframAlphaApi', timeout):g}")
compare("endpoints", {r[0]: (r[1], r[2]) for r in rows("docs/python.md", "Method")},
        {name: (url.split("://")[1], timeout) for name, (url, timeout) in endpoints.items()})

# engine method signatures
signatures = {}
for name in ("query", "get_spoken_answer", "get_expanded_answer", "get_image", "make_speakable"):
    args = methods("WolframAlphaRetrievalEngine")[name].args
    names = [a.arg for a in args.args if a.arg != "self"]
    defaults = [ast.unparse(d) for d in args.defaults]
    plain = len(names) - len(defaults)
    signatures[name] = ", ".join(names[:plain] + [f"{n}={d}" for n, d in zip(names[plain:], defaults)])
documented = dict(re.match(r"(\w+)\((.*)\)", r[0]).groups()
                  for r in rows("docs/python.md", "Engine method"))
compare("engine signatures", documented, signatures)

# skipped pod titles, no-answer replies, retry pause
python_page = (ROOT / "docs/python.md").read_text(encoding="utf-8")
skip_line = re.search(r"with these titles: (.*)", python_page)
lists = {ast.unparse(n.targets[0]): ast.literal_eval(n.value) for n in ast.walk(TREE)
         if isinstance(n, ast.Assign) and ast.unparse(n.targets[0]) in ("skip", "bad_answers")}
compare("skipped pods", re.findall(r"`([^`]+)`", skip_line.group(1)), lists["skip"])
engine_page = (ROOT / "docs/retrieval-engine.md").read_text(encoding="utf-8")
replies = re.search(r"Wolfram Alpha replies `([^`]+)` or `([^`]+)`", engine_page)
compare("no-answer replies", [r.lower() for r in replies.groups()], lists["bad_answers"])
compare("retry pause", re.findall(r"(\d+) seconds or more", engine_page),
        [f"{constant('WolframAlphaRetrievalEngine', 'TX_RETRY_PAUSE'):g}"])

# container image
entry = (ROOT / "entrypoint.sh").read_text(encoding="utf-8")
docker_page = (ROOT / "docs/docker.md").read_text(encoding="utf-8")
compare("port", re.findall(r"listens on port `(\d+)`", docker_page), re.findall(r"--port (\d+)", entry))
compare("persona name", re.findall(r"one persona, `(\w+)`", docker_page),
        sorted(set(re.findall(r'"name": "(\w+)"', entry))))
compare("variables", [r[0] for r in rows("docs/docker.md", "Variable")],
        sorted(set(re.findall(r'os\.environ\["(\w+)"\]', entry))))

# examples: Python parses and names exist, JSON parses and names our entry points
variables = {"engine": "WolframAlphaRetrievalEngine", "tb": "WolframAlphaToolbox", "api": "WolframAlphaApi"}
module_names = {n.name for n in TREE.body if isinstance(n, (ast.ClassDef, ast.FunctionDef))}
ours = {name for _, name, _ in entry_points}
blocks = 0
for page in PAGES:
    for lang, code in re.findall(r"^```(python|json)\n(.*?)^```", page.read_text(encoding="utf-8"), re.M | re.S):
        blocks += 1
        where = page.relative_to(ROOT)
        if lang == "json":
            for name in re.findall(r'"(ovos-wolfram[\w-]*)"', json.dumps(json.loads(code))):
                if name not in ours:
                    errors.append(f"{where}: {name} is not an entry point of this package")
            continue
        for node in ast.walk(ast.parse(code)):
            if isinstance(node, ast.ImportFrom):
                errors.extend(f"{where}: {a.name} is not in the module"
                              for a in node.names if a.name not in module_names)
            elif isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) \
                    and getattr(node.func.value, "id", None) in variables:
                cls = variables[node.func.value.id]
                if node.func.attr not in methods(cls):
                    errors.append(f"{where}: {cls} has no method {node.func.attr}")
print(f"compared example blocks: {blocks}")

for error in errors:
    print("DIFF", error)
print(f"differences: {len(errors)}")
sys.exit(1 if errors else 0)
