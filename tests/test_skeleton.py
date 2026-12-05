import ast
import json
from pathlib import Path

import pytest

import sdlc

ROOT = Path(__file__).resolve().parent.parent


def test_plugin_manifest_names_the_plugin():
    manifest = json.loads((ROOT / ".claude-plugin" / "plugin.json").read_text())
    assert manifest["name"] == "sdlc"
    assert manifest["version"] == sdlc.__version__


def test_marketplace_lists_the_plugin_at_the_repo_root():
    market = json.loads((ROOT / ".claude-plugin" / "marketplace.json").read_text())
    assert [(p["name"], p["source"]) for p in market["plugins"]] == [("sdlc", "./")]


PACKAGE = "sdlc"
MODULES = {path.stem for path in (ROOT / PACKAGE).glob("*.py")}


def _private(name: str) -> bool:
    """A name that starts with `_`, other than a dunder such as `__version__`."""
    return name.startswith("_") and not (name.startswith("__") and name.endswith("__"))


INIT = "__init__"  # the package itself, `sdlc/__init__.py`


def borrowed_private_names(source: str, own: str, modules: set[str]) -> list[tuple[int, str]]:
    """Each place where a module of the package names another package module's private attribute.

    Names are bound per file, not per scope, and an imported name that shares a package module's
    name is taken for that module: a local, or a function such as `accept.accept`, may be reported
    in error. Rename it, or import its module instead.
    """
    tree = ast.parse(source)
    aliases: dict[str, str] = {}  # a local name bound to a package module, or to the package (INIT)
    found: list[tuple[int, str]] = []

    def report(line: int, module: str, name: str) -> None:
        if module != own:
            found.append((line, f"{PACKAGE if module == INIT else module}.{name}"))

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                parts = alias.name.split(".")
                if parts[0] != PACKAGE:
                    continue
                if alias.asname:
                    if len(parts) == 1:
                        aliases[alias.asname] = INIT
                    elif len(parts) == 2 and parts[1] in modules:
                        aliases[alias.asname] = parts[1]
                else:
                    aliases[PACKAGE] = INIT
        elif isinstance(node, ast.ImportFrom):
            if node.level == 1:
                source_module = node.module or INIT
            elif node.level == 0 and node.module == PACKAGE:
                source_module = INIT
            elif node.level == 0 and node.module and node.module.startswith(f"{PACKAGE}."):
                source_module = node.module.split(".", 1)[1]
            else:
                continue
            for alias in node.names:
                if _private(alias.name) and (source_module in modules or source_module == INIT):
                    report(alias.lineno, source_module, alias.name)
                elif alias.name in modules:  # `from sdlc import accept`, `from sdlc.accept import commits`
                    aliases[alias.asname or alias.name] = alias.name

    def resolve(node: ast.expr) -> str | None:
        """The package module an expression names, if it names one."""
        if isinstance(node, ast.Name):
            return aliases.get(node.id)
        if isinstance(node, ast.Attribute) and node.attr in modules and resolve(node.value) is not None:
            return node.attr
        return None

    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute) and _private(node.attr):
            module = resolve(node.value)
            if module is not None:
                report(node.lineno, module, node.attr)
    return sorted(found)


def test_no_module_names_another_modules_private_names():
    places = [
        f"{path.relative_to(ROOT)}:{line} {name}"
        for path in sorted((ROOT / PACKAGE).glob("*.py"))
        for line, name in borrowed_private_names(path.read_text(encoding="utf-8"), path.stem, MODULES)
    ]
    assert places == []


@pytest.mark.parametrize(
    ("source", "own", "expected"),
    [
        ("from sdlc import accept\naccept._head(r)\n", "cli", ["accept._head"]),
        ("from sdlc import build as b\nb._git(r)\n", "cli", ["build._git"]),
        ("import sdlc.build as b\nb._git\n", "cli", ["build._git"]),
        ("from sdlc.accept import _commit\n", "cli", ["accept._commit"]),
        ("import sdlc.accept\nsdlc.accept._head(r)\n", "cli", ["accept._head"]),
        ("import sdlc\nsdlc.accept._head(r)\n", "cli", ["accept._head"]),
        ("from . import accept\naccept._head(r)\n", "cli", ["accept._head"]),
        ("from .accept import _commit\n", "cli", ["accept._commit"]),
        ("def f(r):\n    from sdlc import accept\n    accept._head(r)\n", "cli", ["accept._head"]),
        ("from sdlc import accept\naccept._git(r)\n", "accept", []),
        ("from sdlc.accept import _git\n", "accept", []),
        ("import sdlc\nfrom sdlc import accept\nsdlc.__version__\naccept.__doc__\n", "cli", []),
        ("import subprocess\nsubprocess._args\n", "cli", []),
        ("from sdlc import accept\naccept.commits._git(r)\n", "cli", ["commits._git"]),
        ("from sdlc.accept import commits\ncommits._git(r)\n", "cli", ["commits._git"]),
        ("import sdlc as s\ns.accept._head(r)\n", "cli", ["accept._head"]),
        ("from sdlc import build\nbuild.__run(r)\n", "cli", ["build.__run"]),
        ("from sdlc import _ROOT\n", "cli", ["sdlc._ROOT"]),
        ("import sdlc\nsdlc._ROOT\n", "cli", ["sdlc._ROOT"]),
        ("import sdlc\nsdlc._ROOT\n", "__init__", []),
        ("from sdlc import _util\n", "cli", ["sdlc._util"]),
    ],
)
def test_the_private_name_check_finds_each_form(source, own, expected):
    found = borrowed_private_names(source, own, {"__init__", "accept", "build", "cli", "commits"})
    assert [name for _, name in found] == expected


def test_the_borrowed_helpers_have_no_private_names():
    from sdlc import accept, build

    assert not hasattr(accept, "_head")
    assert not hasattr(accept, "_commit")
    assert not hasattr(build, "_git")
