"""The author's way past the gate for one session, with a record of why.

The marker that the hook reads is under `.sdlc/`, which is never committed. The record is in
`status.yaml`, which is.
"""

from __future__ import annotations

import re
from pathlib import Path

from sdlc import status

SESSION = re.compile(r"^[A-Za-z0-9_-]+$")
DIR = Path(".sdlc") / "bypass"


class BypassError(ValueError):
    """The bypass can't be granted."""


def _marker(root: Path, session_id: str | None) -> Path:
    if not session_id or not SESSION.match(session_id):
        raise BypassError(f"`{session_id}` is not a session id")
    return Path(root) / DIR / session_id


def grant(root: Path, folder: Path, session_id: str | None, reason: str, date: str) -> None:
    marker = _marker(root, session_id)
    data = status.load(folder)
    status.record_bypass(data, reason=reason, date=date)
    status.save(folder, data)
    _write_marker(root, marker, reason)


def grant_without_ticket(root: Path, session_id: str | None, reason: str) -> None:
    """The marker alone, for a branch with no ticket: there is no status.yaml to record in."""
    if not reason.strip():
        raise BypassError("a bypass needs a reason")
    _write_marker(root, _marker(root, session_id), reason)


def _write_marker(root: Path, marker: Path, reason: str) -> None:
    marker.parent.mkdir(parents=True, exist_ok=True)
    ignore = Path(root) / ".sdlc" / ".gitignore"
    if not ignore.exists():
        ignore.write_text("*\n", encoding="utf-8")
    marker.write_text(reason.strip() + "\n", encoding="utf-8")


def is_granted(root: Path, session_id: str | None) -> bool:
    try:
        return _marker(root, session_id).is_file()
    except BypassError:
        return False
