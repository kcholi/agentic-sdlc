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
    return name.startswith("_") and not name.startswith("__")


def borrowed_private_names(source: str, own: str, modules: set[str]) -> list[tuple[int, str]]:
    """Each place where a module of the package names another package module's private attribute."""
    tree = ast.parse(source)
    aliases: dict[str, str] = {}  # a local name bound to a package module
    package_names: set[str] = set()  # local names bound to the package itself
    found: list[tuple[int, str]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                parts = alias.name.split(".")
                if parts[0] != PACKAGE:
                    continue
                if alias.asname and len(parts) == 2 and parts[1] in modules:
                    aliases[alias.asname] = parts[1]
                elif not alias.asname:
                    package_names.add(PACKAGE)
        elif isinstance(node, ast.ImportFrom):
            if node.level == 1 or (node.level == 0 and node.module == PACKAGE):
                source_module = node.module if node.level == 1 else None
            elif node.level == 0 and node.module and node.module.startswith(f"{PACKAGE}."):
                source_module = node.module.split(".", 1)[1]
            else:
                continue
            if source_module is None:  # `from sdlc import x` or `from . import x`
                for alias in node.names:
                    if alias.name in modules:
                        aliases[alias.asname or alias.name] = alias.name
            elif source_module in modules and source_module != own:
                for alias in node.names:
                    if _private(alias.name):
                        found.append((node.lineno, f"{source_module}.{alias.name}"))
    for node in ast.walk(tree):
        if not (isinstance(node, ast.Attribute) and _private(node.attr)):
            continue
        value = node.value
        if isinstance(value, ast.Name) and value.id in aliases:
            module = aliases[value.id]
        elif (
            isinstance(value, ast.Attribute)
            and isinstance(value.value, ast.Name)
            and value.value.id in package_names
            and value.attr in modules
        ):
            module = value.attr
        else:
            continue
        if module != own:
            found.append((node.lineno, f"{module}.{node.attr}"))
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
    ],
)
def test_the_private_name_check_finds_each_form(source, own, expected):
    found = borrowed_private_names(source, own, {"accept", "build", "cli"})
    assert [name for _, name in found] == expected


def test_the_borrowed_helpers_have_no_private_names():
    from sdlc import accept, build

    assert not hasattr(accept, "_head")
    assert not hasattr(accept, "_commit")
    assert not hasattr(build, "_git")
