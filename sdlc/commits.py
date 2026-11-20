"""Commit messages: the conventional form, the ticket footer, the breaking mark.

A working commit (red tests, a fix-up) may exist locally but must not be pushed. It is marked by
a `Working:` footer, or by git's own `fixup!` and `squash!` prefixes.
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path
from typing import Any

from sdlc import paths as globs

TYPES = ("feat", "fix", "docs", "style", "refactor", "perf", "test", "build", "ci", "chore",
         "revert")  # fmt: skip
HEADER = re.compile(rf"^({'|'.join(TYPES)})(\([a-z0-9][\w./-]*\))?(!)?: \S.*$")
FOOTER = re.compile(r"^(BREAKING CHANGE|[A-Za-z][A-Za-z-]*): \S.*$")
REFS = re.compile(r"^Refs: (.+)$", re.MULTILINE)
WORKING = re.compile(r"^Working: \S", re.MULTILINE)
ZERO = "0" * 40
FORM = "type(scope): subject, where type is one of " + ", ".join(TYPES)


def ref_text(ticket: str) -> str:
    """How a ticket is written in a footer: `#34` for a number, the id itself otherwise."""
    return f"#{ticket}" if ticket.isdigit() else ticket


def _body(message: str) -> str:
    """The message without the comment lines that git adds for the editor."""
    return "\n".join(line for line in message.splitlines() if not line.startswith("#")).strip()


def _header(message: str) -> str:
    body = _body(message)
    return body.splitlines()[0].strip() if body else ""


def is_working(message: str) -> bool:
    header = _header(message)
    return (
        header.startswith(("fixup! ", "squash! "))
        or header.lower().startswith("wip")
        or WORKING.search(_body(message)) is not None
    )


def is_breaking(message: str) -> bool:
    match = HEADER.match(_header(message))
    marked = bool(match and match.group(3))
    return marked or re.search(r"^BREAKING CHANGE: \S", _body(message), re.MULTILINE) is not None


WRONG_TICKET = "the `Refs:` footer doesn't name this branch's ticket"


def check(message: str, ticket: str | None, changed: list[str], cfg: dict[str, Any]) -> list[str]:
    """What is wrong with a message, as sentences. An empty list means nothing."""
    header = _header(message)
    if header.startswith(("Merge ", 'Revert "', "fixup! ", "squash! ")):
        return []
    problems = []
    if not HEADER.match(header):
        problems.append(f"the first line isn't in the conventional form: {FORM}")
    if ticket:
        wanted = ref_text(ticket)
        named = [token for line in REFS.findall(_body(message)) for token in re.split(r"[,\s]+", line)]
        if not named:
            problems.append(f"no ticket: add the footer `Refs: {wanted}`")
        elif wanted not in named:
            problems.append(f"{WRONG_TICKET}, {wanted}")
    hit = next((path for path in changed if globs.matches_any(path, cfg["breaking_paths"])), None)
    if hit and not is_breaking(message):
        problems.append(
            f"`{hit}` is on a breaking path, so the commit must be marked breaking: "
            "`!` after the type, or a `BREAKING CHANGE:` footer"
        )
    return problems


def add_refs(message: str, ticket: str | None) -> str:
    """The message with a `Refs:` footer for the ticket, unless it has one or is empty."""
    if not ticket:
        return message
    lines = message.splitlines()
    cut = next((i for i, line in enumerate(lines) if line.startswith("#")), len(lines))
    body = "\n".join(lines[:cut]).rstrip()
    comments = "\n".join(lines[cut:])
    if not body.strip() or REFS.search(body):
        return message
    paragraphs = body.split("\n\n")
    last = paragraphs[-1].splitlines()
    in_footers = len(paragraphs) > 1 and all(FOOTER.match(line) for line in last)
    out = body + ("\n" if in_footers else "\n\n") + f"Refs: {ref_text(ticket)}\n"
    if comments:
        out += "\n" + comments + "\n"
    return out


def _git(root: Path, *args: str) -> str:
    result = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, check=False)
    return result.stdout.strip() if result.returncode == 0 else ""


def staged_paths(root: Path) -> list[str]:
    return [line for line in _git(root, "diff", "--cached", "--name-only").splitlines() if line]


def commits_in(root: Path, *rev_list_args: str) -> list[str]:
    out = _git(root, "rev-list", "--no-merges", "--reverse", *rev_list_args)
    return [line for line in out.splitlines() if line]


def check_commit(
    root: Path, sha: str, ticket: str | None, cfg: dict[str, Any], allow_working: bool = False
) -> list[str]:
    """Problems with one commit, each led by its short SHA and first line."""
    message = _git(root, "log", "-1", "--format=%B", sha)
    changed = _git(root, "diff-tree", "--no-commit-id", "--name-only", "-r", sha).splitlines()
    problems = check(message, ticket, changed, cfg)
    if is_working(message) and not allow_working:
        problems.append("a working commit: fold it into its batch with `sdlc tidy` before pushing")
    lead = f"{sha[:7]} {_header(message)}"
    return [f"{lead}: {problem}" for problem in problems]


BASE_BRANCHES = ("main", "master")
BASE_REFS = tuple(f"refs/heads/{name}" for name in BASE_BRANCHES)


def base_refs(root: Path, *pushed: str) -> list[str]:
    """Local base branches whose commits a push of another branch doesn't answer for.

    `pushed` holds the refs a push touches, local and remote: a base branch among them is left out.
    """
    found = set(_git(root, "for-each-ref", "--format=%(refname)", *BASE_REFS).splitlines())
    return [ref for ref in BASE_REFS if ref in found and ref not in pushed]


def unpushed(root: Path, tip: str, *pushed: str, old_tip: str | None = None) -> list[str]:
    """The commits reachable from `tip` that the remote isn't known to have, oldest first.

    Known: every remote-tracking ref, each local base branch that isn't among `pushed`, and
    `old_tip`, the remote's old tip, which may be missing locally. A zero sha counts as no old tip.
    """
    known = ["--remotes", *base_refs(root, *pushed)]
    if old_tip and old_tip != ZERO:
        known += ["--ignore-missing", old_tip]
    return commits_in(root, tip, "--not", *known)
