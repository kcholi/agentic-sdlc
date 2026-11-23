"""From where a session is to the feature it is working on: branch, ticket, folder."""

from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from sdlc import config, paths


class FolderError(ValueError):
    """The feature folder for a ticket can't be told apart."""


@dataclass(frozen=True)
class Located:
    root: Path | None
    branch: str | None
    ticket: str | None
    folder: Path | None
    config: dict[str, Any] | None


def _git(cwd: Path, *args: str) -> str | None:
    try:
        result = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, timeout=5, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return result.stdout.strip() if result.returncode == 0 else None


def current_branch(cwd: Path) -> str | None:
    """The branch's name, `HEAD` when detached, or None outside a repo or with no commits.

    Not `rev-parse --abbrev-ref`: it prints `heads/34-x` when a tag is also named `34-x`.
    """
    ref = current_ref(cwd) or "HEAD"
    # The full ref where there is one: a tag named `HEAD` would stand in for a branch with no commits.
    if _git(Path(cwd), "rev-parse", "-q", "--verify", ref) is None:
        return None
    return ref.removeprefix("refs/heads/")


def current_ref(cwd: Path) -> str | None:
    """HEAD's full branch ref, such as `refs/heads/main`, or None when detached or outside a repo."""
    return _git(Path(cwd), "symbolic-ref", "-q", "HEAD") or None


def repo_root(cwd: Path) -> Path | None:
    """The top of the checkout that holds cwd. In a worktree, the worktree's own top."""
    top = _git(Path(cwd), "rev-parse", "--show-toplevel")
    return Path(top) if top else None


def ticket_from_branch(branch: str, pattern: str) -> str | None:
    """The ticket id at the start of a branch's name: all of it, or up to the first `-` after it."""
    match = re.match(f"({pattern})(?:-|$)", branch)
    return match.group(1) if match else None


def lacks_ticket(cfg: dict[str, Any], branch: str | None, *, head_is_detached: bool = True) -> bool:
    """Whether a project that requires a ticket has none for this branch.

    `HEAD` is how git names a detached checkout, so it is not judged. A pushed remote name is a
    real branch even when it is called `HEAD`, so pre-push passes `head_is_detached=False`.
    """
    if not cfg["require_ticket"] or branch is None:
        return False
    if branch == "HEAD" and head_is_detached:
        return False
    if ticket_from_branch(branch, cfg["ticket_pattern"]) is not None:
        return False
    return not paths.matches_any(branch, cfg["exempt_branches"])


def find_folder(root: Path, cfg: dict[str, Any], ticket: str) -> Path | None:
    features = Path(root) / cfg["features_dir"]
    if not features.is_dir():
        return None
    found = sorted(
        child
        for child in features.iterdir()
        if child.is_dir() and (child.name == ticket or child.name.startswith(ticket + "-"))
    )
    if len(found) > 1:
        names = ", ".join(child.name for child in found)
        raise FolderError(f"ticket {ticket} has more than one folder in {features}: {names}")
    return found[0] if found else None


def locate(cwd: Path) -> Located:
    root = repo_root(cwd)
    if root is None:
        return Located(None, None, None, None, None)
    cfg = config.load(root)
    branch = current_branch(root)
    ticket = ticket_from_branch(branch, cfg["ticket_pattern"]) if branch else None
    folder = find_folder(root, cfg, ticket) if ticket else None
    return Located(root, branch, ticket, folder, cfg)
