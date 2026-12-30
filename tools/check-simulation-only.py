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
NAMES = {
    "__import__",
    "__builtins__",
    "__loader__",
    "importlib",
    "eval",
    "exec",
    "compile",
}
# One module reached through another, or through the interpreter's own tables.
INSIDE = {
    "os",
    "sys",
    "builtins",
    "importlib",
    *("ctypes", "ctypeslib", "subprocess", "socket", "multiprocessing"),
    *(
        "mj_loadPluginLibrary",
        "mj_loadAllPluginLibraries",
    ),  # MuJoCo loads any program as a plugin
    "__builtins__",
    "__globals__",
    "__subclasses__",
    "__dict__",
    "__loader__",
}


def docstrings(tree):
    """Strings that stand alone are remarks, not values."""
    return {id(node.value) for node in ast.walk(tree) if isinstance(node, ast.Expr)}


def is_private(name):
    """`_os`: how a module names what it imported for itself."""
    return name.startswith("_") and not name.startswith("__")


def is_allowed(file, module):
    """A module on the list, or a part of one that is not there alone."""
    if module in LISTS["alone"]:
        only = LISTS["alone"][module]
        return only is None or file in only
    return any(
        module == name or module.startswith(name + ".") for name in LISTS["imports"]
    )


def is_module_of_another(node):
    """`x._os` for any x but self: a module under a second name still gives what it imported for itself."""
    own = isinstance(node.value, ast.Name) and node.value.id == "self"
    return not own and node.attr.lstrip("_") in sys.stdlib_module_names


def root_of(node):
    """The name a chain of attributes starts with: `a` of `a.b.c`."""
    while isinstance(node, ast.Attribute):
        node = node.value
    return node.id if isinstance(node, ast.Name) else None


def look(file, tree):
    """Yield every finding of one file."""
    remarks = docstrings(tree)
    members = {
        name for name, only in LISTS["os"].items() if only is None or file in only
    }
    names = {"os": {"os"}, "sys": {"sys"}}
    modules, bases = set(), set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            others = [name for name in node.names if not name.name.startswith("jf_sim")]
            modules |= {name.asname or name.name.split(".")[0] for name in others}
            for name in node.names:
                if name.name in names and name.asname:
                    names[name.name].add(name.asname)
        if isinstance(node, ast.Attribute):
            bases.add(id(node.value))
    for node in ast.walk(tree):
        match node:
            case ast.Import():
                for name in node.names:
                    if not is_allowed(file, name.name):
                        yield f"imports {name.name}"
            case ast.ImportFrom(level=0):
                if not is_allowed(file, node.module):
                    yield f"imports {node.module}"
                elif node.module == "os" and any(
                    name.name not in members for name in node.names
                ):
                    yield "uses from os"
                for name in node.names:
                    private = is_private(name.name) and not node.module.startswith(
                        "jf_sim"
                    )
                    if (
                        private
                        or name.name in INSIDE
                        or (node.module, name.name) == ("sys", "modules")
                    ):
                        yield f"uses .{name.name}"
            case ast.Attribute(value=ast.Name(id=base)) if base in names["os"]:
                if node.attr not in members:
                    yield f"uses os.{node.attr}"
            case ast.Attribute(value=ast.Name(id=base), attr="modules") if (
                base in names["sys"]
            ):
                yield "uses .modules"
            case ast.Attribute() if node.attr in INSIDE or (
                is_private(node.attr)
                and (root_of(node) in modules or is_module_of_another(node))
            ):
                yield f"uses .{node.attr}"
            case ast.Name() if node.id in NAMES:
                yield f"uses {node.id}"
            case ast.Name() if (
                id(node) not in bases and node.id in names["os"] | names["sys"]
            ):
                yield f"uses {'os' if node.id in names['os'] else 'sys'}"
            case ast.Constant(value=str() | bytes() as value) if (
                id(node) not in remarks
            ):
                text = value if isinstance(value, str) else value.decode("latin-1")
                if found := re.search(LISTS["device"], text):
                    yield f"uses {found[0]}"


def packages():
    """Yield what sim/pyproject.toml ships with; its dependency groups are for development."""
    settings = tomllib.loads((ROOT / "sim/pyproject.toml").read_text("utf-8"))
    project = settings.get("project", {})
    for name in project.get("dynamic", []):
        if name.endswith("dependencies"):
            yield f"depends on dynamic {name}"
    extras = project.get("optional-dependencies", {}).values()
    for needed in [
        *project.get("dependencies", []),
        *(name for extra in extras for name in extra),
    ]:
        name = re.match(r"[\w.-]+", needed)[0]
        if "@" in needed or name not in LISTS["dependencies"]:
            yield f"depends on {needed if '@' in needed else name}"
    for name in settings.get("tool", {}).get("uv", {}).get("sources", {}):
        yield f"depends on {name} from tool.uv.sources"


def main():
    found = []
    for path in sorted((ROOT / "sim").rglob("*.py*")):
        file = path.relative_to(ROOT).as_posix()
        if path.suffix not in (".py", ".pyw") or file.startswith(
            ("sim/.venv/", "sim/tests/")
        ):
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
