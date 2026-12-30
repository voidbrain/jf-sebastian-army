"""The Python half of check-simulation-only.mjs, which passes the folder of the project and what is allowed.

Prints a JSON list of findings about sim/: its code, read with Python's own parser, and what it ships with.
"""

import ast
import json
import re
import sys
import tomllib
from pathlib import Path

ROOT, LISTS = Path(sys.argv[1]), json.loads(sys.argv[2])
NAMES = {"__import__", "__builtins__", "__loader__", "importlib", "eval", "exec", "compile"}
# One module reached through another, or through the interpreter's own tables.
INSIDE = {
    "os",
    "sys",
    "builtins",
    "modules",
    "__builtins__",
    "__globals__",
    "__subclasses__",
    "__dict__",
    "__loader__",
}


def docstrings(tree):
    """Strings that stand alone are remarks, not values."""
    return {id(node.value) for node in ast.walk(tree) if isinstance(node, ast.Expr)}


def look(file, tree):
    """Yield every finding of one file."""
    remarks = docstrings(tree)
    members = {name for name, only in LISTS["os"].items() if only is None or file in only}
    os_names, bases = {"os"}, set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            os_names |= {name.asname for name in node.names if name.name == "os" and name.asname}
        if isinstance(node, ast.Attribute):
            bases.add(id(node.value))
    for node in ast.walk(tree):
        match node:
            case ast.Import():
                for name in node.names:
                    if name.name.split(".")[0] not in LISTS["imports"]:
                        yield f"imports {name.name}"
            case ast.ImportFrom(level=0):
                if node.module.split(".")[0] not in LISTS["imports"]:
                    yield f"imports {node.module}"
                elif node.module == "os" and any(name.name not in members for name in node.names):
                    yield "uses from os"
                elif any(name.name in INSIDE for name in node.names):
                    yield f"uses .{next(name.name for name in node.names if name.name in INSIDE)}"
            case ast.Attribute(value=ast.Name(id=base)) if base in os_names:
                if node.attr not in members:
                    yield f"uses os.{node.attr}"
            case ast.Attribute() if node.attr in INSIDE:
                yield f"uses .{node.attr}"
            case ast.Name() if node.id in NAMES:
                yield f"uses {node.id}"
            case ast.Name() if node.id in os_names and id(node) not in bases:
                yield "uses os"
            case ast.Constant(value=str() | bytes() as value) if id(node) not in remarks:
                text = value if isinstance(value, str) else value.decode("latin-1")
                if found := re.search(LISTS["device"], text):
                    yield f"uses {found[0]}"


def packages():
    """Yield what sim/pyproject.toml ships with; its dependency groups are for development."""
    settings = tomllib.loads((ROOT / "sim/pyproject.toml").read_text("utf-8"))
    project = settings.get("project", {})
    extras = project.get("optional-dependencies", {}).values()
    for needed in [*project.get("dependencies", []), *(name for extra in extras for name in extra)]:
        name = re.match(r"[\w.-]+", needed)[0]
        if "@" in needed or name not in LISTS["dependencies"]:
            yield f"depends on {needed if '@' in needed else name}"
    for name in settings.get("tool", {}).get("uv", {}).get("sources", {}):
        yield f"depends on {name} from tool.uv.sources"


def main():
    found = []
    for path in sorted((ROOT / "sim").rglob("*.py*")):
        file = path.relative_to(ROOT).as_posix()
        if path.suffix not in (".py", ".pyw") or file.startswith(("sim/.venv/", "sim/tests/")):
            continue
        try:
            tree = ast.parse(path.read_text("utf-8"))
        except (SyntaxError, ValueError):
            found.append(f"{file}: is not Python this check can read")
            continue
        found += dict.fromkeys(f"{file}: {what}" for what in look(file, tree))
    found += [f"sim/pyproject.toml: {what}" for what in packages()]
    print(json.dumps(found))


main()
