"""Where a ticket's work happens: the main checkout, or a worktree beside it."""

from __future__ import annotations

import os
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from sdlc import commits, lookup, status

FETCH_TIMEOUT = 30


class WorktreeError(RuntimeError):
    """The branch or the worktree couldn't be made ready."""


@dataclass(frozen=True)
class Choice:
    use_worktree: bool
    reason: str


def _git(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=False)


def main_root(root: Path) -> Path:
    """The main checkout, also when asked from inside one of its worktrees."""
    listing = _git(root, "worktree", "list", "--porcelain").stdout
    for line in listing.splitlines():
        if line.startswith("worktree "):
            return Path(line[len("worktree ") :])
    return Path(root)


def decide(root: Path, cfg: dict[str, Any]) -> Choice:
    mode = cfg["worktrees"]["mode"]
    if mode == "never":
        return Choice(False, "the project's policy is to branch in the main checkout")
    if mode == "always":
        return Choice(True, "the project's policy is a worktree for every ticket")

    if _git(root, "status", "--porcelain").stdout.strip():
        return Choice(True, "the checkout has uncommitted changes")
    branch = lookup.current_branch(root)
    ticket = lookup.ticket_from_branch(branch, cfg["ticket_pattern"]) if branch else None
    if ticket:
        folder = lookup.find_folder(root, cfg, ticket)
        try:
            done = folder is not None and status.load(folder)["stage"] == "done"
        except status.StatusError:
            done = False
        if not done:
            return Choice(True, f"the checkout is on `{branch}`, a ticket that isn't done")
    return Choice(False, "the checkout is clean and not on an unfinished ticket")


def path_for(root: Path, cfg: dict[str, Any], branch: str) -> Path:
    main = main_root(root)
    parent = cfg["worktrees"]["dir"].replace("{repo}", main.name)
    return Path(os.path.normpath(main / parent)) / branch


def _ref_exists(root: Path, ref: str) -> bool:
    return _git(root, "rev-parse", "--verify", "--quiet", ref).returncode == 0


def branch_exists(root: Path, branch: str) -> bool:
    return _ref_exists(root, f"refs/heads/{branch}")


def _start_ref(root: Path, base: str) -> str:
    """What to give git for a base: the branch in full, as a tag may share its name.

    A name that is also a remote-tracking branch, such as `origin/main`, is left as it is, so a local
    branch of that name never stands in for it. Nor does a branch named `HEAD` for a detached `HEAD`.
    """
    if base == "HEAD" or not branch_exists(root, base) or _ref_exists(root, f"refs/remotes/{base}"):
        return base
    return f"refs/heads/{base}"


def create(root: Path, cfg: dict[str, Any], branch: str, base: str) -> Path:
    """Make the branch in a new worktree and run the project's setup commands there."""
    if branch_exists(root, branch):
        raise WorktreeError(f"the branch `{branch}` already exists")
    path = path_for(root, cfg, branch)
    path.parent.mkdir(parents=True, exist_ok=True)
    added = _git(root, "worktree", "add", "-q", "--no-track", "-b", branch, str(path), _start_ref(root, base))
    if added.returncode != 0:
        raise WorktreeError(f"`git worktree add` failed: {added.stderr.strip()}")
    main = main_root(root)
    for command in cfg["worktrees"]["setup"]:
        filled = command.replace("{main}", str(main))
        ran = subprocess.run(filled, cwd=path, shell=True, capture_output=True, text=True, check=False)
        if ran.returncode != 0:
            detail = (ran.stderr.strip() or ran.stdout.strip())[-2000:]
            raise WorktreeError(
                f"the setup command `{filled}` failed with exit {ran.returncode} in {path}: "
                f"{detail}\nThe worktree is left in place. Fix the cause, run the remaining "
                "setup commands there by hand, and carry on."
            )
    return path


def create_branch(root: Path, branch: str, base: str) -> None:
    if branch_exists(root, branch):
        raise WorktreeError(f"the branch `{branch}` already exists")
    start = _start_ref(root, base)
    switched = _git(root, "switch", "-q", "--no-track", "-c", branch, start)
    if switched.returncode != 0:
        raise WorktreeError(f"`git switch --no-track -c {branch} {start}` failed: {switched.stderr.strip()}")


def default_base(root: Path) -> str:
    """The branch that new work starts from: main or master if there is one, else the current."""
    for name in commits.BASE_BRANCHES:
        if branch_exists(root, name):
            return name
    return lookup.current_branch(root) or "HEAD"


def start_point(root: Path) -> tuple[str, str | None]:
    """Where a new ticket's branch starts, and a warning if that isn't the freshest point.

    That is `origin/main` (or `origin/master`) after a fetch. With no remote, or no such branch
    there, it is the local default branch; if the fetch fails, the same plus a warning.
    """
    name = default_base(root)
    if name not in commits.BASE_BRANCHES or _git(root, "remote", "get-url", "origin").returncode != 0:
        return name, None
    refspec = f"+refs/heads/{name}:refs/remotes/origin/{name}"
    try:
        fetched = subprocess.run(
            ["git", "fetch", "-q", "origin", refspec],
            cwd=root,
            capture_output=True,
            text=True,
            check=False,
            timeout=FETCH_TIMEOUT,
            env={**os.environ, "GIT_TERMINAL_PROMPT": "0"},
        )
        failure = "" if fetched.returncode == 0 else " ".join(fetched.stderr.split()) or "no detail"
    except subprocess.TimeoutExpired:
        failure = f"timed out after {FETCH_TIMEOUT} seconds"
    if failure:
        return (
            name,
            f"warning: could not fetch origin, so the branch starts from local `{name}`, which may be stale: {failure}",
        )
    return f"origin/{name}", None
