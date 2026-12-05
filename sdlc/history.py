"""Fold a ticket's bookkeeping into one commit, at ship (#90).

The branch's own commits are rebuilt with git's plumbing: each keeps its message, author and changes
outside the ticket's folder; those that change only the folder are dropped; one last commit holds
the folder in its final form. The new tip's tree is the old tip's, so the diff against the base, the
review's patch id and the working tree are unchanged. Nothing moves until a single `update-ref`,
which refuses if the branch moved meanwhile. The working tree and the index are never touched.
"""

from __future__ import annotations

import os
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from sdlc import commits

SUBJECT = "docs: record the ticket's documents"


@dataclass(frozen=True)
class Folded:
    old: str  # the branch's tip before the rewrite
    new: str  # its tip after
    kept: int  # code commits rebuilt
    dropped: int  # bookkeeping commits folded into the docs commit


class HistoryError(RuntimeError):
    """The branch can't be folded, or the fold failed and the branch is as it was."""


def _run(
    root: Path, *args: str, env: dict[str, str] | None = None, stdin: str | None = None
) -> subprocess.CompletedProcess[str]:
    # UTF-8 whatever the locale, so names and messages aren't decoded in, say, cp1252.
    return subprocess.run(
        ["git", *args], cwd=root, env=env, input=stdin, capture_output=True, text=True, encoding="utf-8",
        errors="replace", check=False,
    )  # fmt: skip


def _out(root: Path, *args: str, env: dict[str, str] | None = None, stdin: str | None = None) -> str:
    """The output of a git step that must succeed. Raises HistoryError when it fails."""
    result = _run(root, *args, env=env, stdin=stdin)
    if result.returncode != 0:
        detail = result.stderr.strip() or f"exit {result.returncode}"
        raise HistoryError(f"`git {args[0]}` failed: {detail}")
    return result.stdout.strip()


def docs_message(data: dict[str, Any]) -> str:
    """The docs commit's message: the subject, an `Accepted:` footer per accepted artifact, the ticket."""
    footers = [f"Accepted: {artifact}" for artifact in sorted(data.get("accepted") or {})]
    footers.append(f"Refs: {commits.ref_text(str(data['issue']))}")
    return SUBJECT + "\n\n" + "\n".join(footers) + "\n"


def _branch(root: Path) -> str:
    ref = _run(root, "symbolic-ref", "-q", "HEAD")
    if ref.returncode != 0 or not ref.stdout.strip():
        raise HistoryError("HEAD is detached: check out the ticket's branch to fold it")
    return ref.stdout.strip()


def _range(root: Path, base: str, branch: str) -> list[list[str]]:
    """The branch's own commits, oldest first, each as its sha followed by its parents."""
    known = [base, *commits.base_refs(root, branch)]
    out = _out(root, "rev-list", "--reverse", "--parents", "HEAD", "--not", *known)
    return [line.split() for line in out.splitlines() if line]


def check(root: Path, base: str) -> None:
    """Raise HistoryError when the branch can't be folded: a detached HEAD, or a merge in the range."""
    for entry in _range(root, base, _branch(root)):
        if len(entry) > 2:
            raise HistoryError(
                f"the branch holds a merge commit ({entry[0][:7]}): rebase it onto the main branch first, "
                "so its history is a line"
            )


class _Trees:
    """Each commit's tree with the ticket's folder as it is at the starting point."""

    def __init__(self, root: Path, folder: str, start: str | None, index: str) -> None:
        self.root, self.folder, self.index = root, folder, index
        self.env = {**os.environ, "GIT_INDEX_FILE": index}
        self.base_folder = None
        if start is not None:
            found = _run(root, "rev-parse", "-q", "--verify", f"{start}:{folder}")
            if found.returncode == 0:
                self.base_folder = found.stdout.strip()

    def stripped(self, sha: str) -> str:
        _out(self.root, "read-tree", sha, env=self.env)
        _out(self.root, "rm", "-r", "-q", "-f", "--cached", "--ignore-unmatch", "--", self.folder, env=self.env)
        if self.base_folder is not None:
            _out(self.root, "read-tree", f"--prefix={self.folder}/", self.base_folder, env=self.env)
        return _out(self.root, "write-tree", env=self.env)


@dataclass(frozen=True)
class _Original:
    """What a rebuilt commit copies, as git stored it: bytes, so no decoding can change it."""

    message: bytes
    encoding: str | None  # the commit's `encoding` header, when it has one
    env: dict[str, str]  # the author's name, email and date


def _original(root: Path, sha: str) -> _Original:
    raw = subprocess.run(["git", "cat-file", "commit", sha], cwd=root, capture_output=True, check=False)
    if raw.returncode != 0:
        raise HistoryError(f"`git cat-file` failed: {raw.stderr.decode(errors='replace').strip()}")
    header, _, message = raw.stdout.partition(b"\n\n")
    encoding = None
    env = dict(os.environ)
    for line in header.split(b"\n"):
        if line.startswith(b"encoding "):
            encoding = line[len(b"encoding ") :].decode("ascii", errors="replace").strip()
        elif line.startswith(b"author "):
            who, _, when = line[len(b"author ") :].rpartition(b"> ")
            name, _, email = who.partition(b" <")
            # The environment is text: surrogateescape carries bytes that aren't UTF-8 through unchanged.
            env["GIT_AUTHOR_NAME"] = os.fsdecode(name)
            env["GIT_AUTHOR_EMAIL"] = os.fsdecode(email)
            env["GIT_AUTHOR_DATE"] = "@" + when.decode("ascii")
    return _Original(message=message, encoding=encoding, env=env)


def _commit_tree(root: Path, tree: str, parent: str | None, message: bytes, original: _Original | None) -> str:
    # Always named: else a user's i18n.commitEncoding would label UTF-8 bytes as something else.
    encoding = (original.encoding if original is not None else None) or "UTF-8"
    args = ["-c", f"i18n.commitEncoding={encoding}", "commit-tree", tree]
    if parent is not None:
        args += ["-p", parent]
    if _run(root, "config", "--type=bool", "commit.gpgsign").stdout.strip() == "true":
        args.append("-S")
    made = subprocess.run(
        ["git", *args, "-F", "-"], cwd=root, env=original.env if original else None, input=message,
        capture_output=True, check=False,
    )  # fmt: skip
    if made.returncode != 0:
        raise HistoryError(f"`git commit-tree` failed: {made.stderr.decode(errors='replace').strip()}")
    return made.stdout.decode().strip()


def fold(root: Path, folder: Path, base: str, message: str) -> Folded | None:
    """Rebuild the branch's own commits with the folder's changes in one last commit.

    None when there is nothing to fold: no commit before the last one touches the folder, whether or not
    the last one changes only the folder. Any failure is a HistoryError, and leaves the branch as it was.
    """
    try:
        return _fold(Path(root), folder, base, message)
    except HistoryError:
        raise
    except (OSError, ValueError) as error:  # a scratch folder that can't be made, output git didn't give
        raise HistoryError(f"the fold failed: {error}") from error


def _fold(root: Path, folder: Path, base: str, message: str) -> Folded | None:
    check(root, base)
    branch = _branch(root)
    entries = _range(root, base, branch)
    if not entries:
        return None
    old = entries[-1][0]
    start = entries[0][1] if len(entries[0]) > 1 else None
    rel = Path(folder).resolve().relative_to(root.resolve()).as_posix()

    with tempfile.TemporaryDirectory() as scratch:
        trees = _Trees(root, rel, start, str(Path(scratch) / "index"))
        parent = start
        current = _out(root, "rev-parse", f"{start}^{{tree}}") if start else None
        kept = dropped = 0
        untouched = True  # no commit before the last one touched the folder or was folder-only
        for position, entry in enumerate(entries):
            sha = entry[0]
            tree = trees.stripped(sha)
            last = position == len(entries) - 1
            if tree == current:
                dropped += 1
                untouched = untouched and last
                continue
            if not last and tree != _out(root, "rev-parse", f"{sha}^{{tree}}"):
                untouched = False
            original = _original(root, sha)
            parent = _commit_tree(root, tree, parent, original.message, original)
            current = tree
            kept += 1

    if untouched:
        return None
    final = _out(root, "rev-parse", f"{old}^{{tree}}")
    if current != final:
        parent = _commit_tree(root, final, parent, message.encode(), None)
    new = parent
    if new is None or _out(root, "rev-parse", f"{new}^{{tree}}") != final:
        raise HistoryError("the folded branch's tree differs from the old one, so nothing was moved")
    moved = _run(root, "update-ref", "-m", "sdlc ship: fold the ticket's bookkeeping", branch, new, old)
    if moved.returncode != 0:
        detail = moved.stderr.strip() or f"exit {moved.returncode}"
        raise HistoryError(f"the branch moved during the fold, so it was left as it is: {detail}")
    return Folded(old=old, new=new, kept=kept, dropped=dropped)
