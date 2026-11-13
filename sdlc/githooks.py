"""Install git's own hooks, so the commit rules hold for the author's commits as well as Claude's.

A hook is a three-line script that calls this plugin's `sdlc`. It is marked as managed, and an
existing hook that isn't ours is never overwritten. If the plugin has moved since (an update
changes its folder), the hook lets the commit through and says how to refresh it: CI's check
still holds.
"""

from __future__ import annotations

import stat
import subprocess
from pathlib import Path

MARKER = "# sdlc-managed"
BIN = Path(__file__).resolve().parent.parent / "bin" / "sdlc"
HOOKS = {"commit-msg": 'commit-msg "$1"', "pre-push": 'pre-push "$@"'}


class HooksError(RuntimeError):
    """The git hooks couldn't be installed."""


def hooks_dir(root: Path) -> Path | None:
    result = subprocess.run(
        ["git", "rev-parse", "--git-path", "hooks"],
        cwd=root, capture_output=True, text=True, check=False,
    )  # fmt: skip
    if result.returncode != 0:
        return None
    path = Path(result.stdout.strip())
    return path if path.is_absolute() else (Path(root) / path).resolve()


def _script(command: str) -> str:
    return (
        "#!/bin/sh\n"
        f"{MARKER}: installed by `sdlc hooks install`. Change .claude/sdlc.yaml, not this file.\n"
        f'SDLC="{BIN}"\n'
        'if [ ! -f "$SDLC" ]; then\n'
        '  echo "sdlc: the plugin has moved. Run /sdlc:init to refresh the git hooks." >&2\n'
        "  exit 0\n"
        "fi\n"
        f'exec python3 "$SDLC" {command}\n'
    )


def state(root: Path) -> str:
    """`installed`, `stale` (ours, but for another copy of the plugin) or `missing`."""
    folder = hooks_dir(root)
    if folder is None:
        return "missing"
    states = []
    for name, command in HOOKS.items():
        path = folder / name
        text = path.read_text(encoding="utf-8") if path.is_file() else ""
        if MARKER not in text:
            states.append("missing")
        elif text != _script(command):
            states.append("stale")
        else:
            states.append("installed")
    if "missing" in states:
        return "missing"
    return "stale" if "stale" in states else "installed"


def install(root: Path) -> Path:
    folder = hooks_dir(root)
    if folder is None:
        raise HooksError("this is not a git repository")
    foreign = [
        name
        for name in HOOKS
        if (folder / name).is_file() and MARKER not in (folder / name).read_text(encoding="utf-8")
    ]
    if foreign:
        raise HooksError(
            f"{folder} already has its own {' and '.join(foreign)} hook. Nothing was changed. "
            f"Add a call to `python3 {BIN} <hook> ...` to it by hand, or remove it and run again."
        )
    folder.mkdir(parents=True, exist_ok=True)
    for name, command in HOOKS.items():
        path = folder / name
        path.write_text(_script(command), encoding="utf-8")
        path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return folder
