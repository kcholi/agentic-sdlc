"""Accept the design: one commit that holds the document, its content hash and a footer.

The commit is found later by its `Accepted:` footer, whatever SHA a rebase has given it.
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

from sdlc import commits, status, tiers

MARKER = "[NEEDS DECISION]"
REVIEW_HEADING = "## Review"
REVIEWER_LINE = "Reviewer:"
_FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
_COMMENT_END = "-->"
_CLOSED_COMMENT = re.compile(r"<!--.*?-->")
_BLOCK_COMMENT = re.compile(r"^ {0,3}<!--")
_CODE_SPAN = re.compile(r"(`+).*?\1")


class AcceptError(RuntimeError):
    """The document can't be accepted as things stand."""


def _git(root: Path, *args: str) -> str:
    result = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, check=False)
    if result.returncode != 0:
        detail = result.stderr.strip() or result.stdout.strip()
        raise AcceptError(f"`git {' '.join(args[:2])}` failed: {detail}")
    return result.stdout.strip()


def _commit(root: Path, folder: Path, names: list[str], message: str, ticket: str) -> None:
    paths = [str(folder / name) for name in names if (folder / name).exists()]
    _git(root, "add", "--", *paths)
    _git(root, "commit", "-q", "-m", commits.add_refs(message, ticket), "--", *paths)


def _opens_fence(line: str) -> str | None:
    """The fence a line opens, as CommonMark reads it: up to three spaces of indent, and a
    backtick fence's info string holds no backtick."""
    found = _FENCE.match(line)
    if not found:
        return None
    fence = found.group(1)
    if fence[0] == "`" and "`" in line[found.end() :]:
        return None
    return fence


def _closes_fence(line: str, fence: str) -> bool:
    found = _FENCE.match(line)
    return (
        bool(found)
        and found.group(1)[0] == fence[0]
        and len(found.group(1)) >= len(fence)
        and not line.strip(f"{fence[0]} \t")
    )


def _prose_lines(text: str) -> list[tuple[int, str]]:
    """Each line outside fenced code, numbered from 1, without its inline code and HTML comments.

    A fence closes only on the same character, at least as long, as the one that opened it.
    Code spans are removed before comments, so a `<!--` in code opens nothing. A comment that
    spans lines starts only at the start of a line; an unclosed `<!--` inside a line is text.
    """
    out: list[tuple[int, str]] = []
    fence: str | None = None
    commented = False
    for number, line in enumerate(text.splitlines(), 1):
        if fence is not None:
            if _closes_fence(line, fence):
                fence = None
            continue
        if commented:
            end = line.find(_COMMENT_END)
            if end < 0:
                continue
            commented, line = False, line[end + len(_COMMENT_END) :]
        elif _opens_fence(line):
            fence = _opens_fence(line)
            continue
        line = _CLOSED_COMMENT.sub("", _CODE_SPAN.sub("", line))
        if _BLOCK_COMMENT.match(line):
            commented, line = True, ""
        out.append((number, line))
    return out


def open_decisions(text: str) -> list[int]:
    """The line numbers that still hold the open-decision marker outside code."""
    return [number for number, line in _prose_lines(text) if MARKER in line]


def has_review(text: str) -> bool:
    """Whether a `## Review` section holds a line that starts `Reviewer:`."""
    inside = False
    for _, line in _prose_lines(text):
        if line.startswith("## "):
            inside = line.strip() == REVIEW_HEADING
        elif inside and line.strip().startswith(REVIEWER_LINE):
            return True
    return False


def _check_text(path: Path, tier: int, artifact: str) -> None:
    text = path.read_text(encoding="utf-8")
    lines = open_decisions(text)
    if lines:
        where = ", ".join(f"line {number}" for number in lines)
        raise AcceptError(
            f"{path.name} still holds {MARKER} at {where}. Settle each decision with the author, "
            "or write it as deferred, then accept."
        )
    if artifact == "design" and tier >= 2 and not has_review(text):
        raise AcceptError(
            f"a tier {tier} design is reviewed before it is accepted, and {path.name} has no "
            f"`{REVIEW_HEADING}` section with a `{REVIEWER_LINE}` line. Run the reviewer pass "
            "with /sdlc:design first."
        )


def accept(root: Path, folder: Path, artifact: str, date: str) -> dict:
    """Record the acceptance and commit it. Returns the status as saved."""
    data = status.load(folder)
    tier = data["tier"]
    again = status.is_accepted(data, artifact)
    if artifact == "design" and artifact not in tiers.artifacts_for(tier):
        raise AcceptError(f"a tier {tier} ticket has no design to accept")
    if artifact != "design" and not again:
        raise AcceptError(
            f"`{artifact}` is a document from before the design stage, and this ticket hasn't "
            f"accepted one. Accept the design instead: `sdlc accept design`."
        )
    path = Path(folder) / f"{artifact}.md"
    if not path.is_file():
        raise AcceptError(f"{path.name} isn't in {folder.name}/ yet")

    if again:
        if artifact not in status.mismatches(data, folder):
            raise AcceptError(f"{path.name} is accepted and hasn't changed since")
    elif data["stage"] != "design":
        raise AcceptError(f"the design is accepted at stage `design`, and the ticket is at `{data['stage']}`")
    _check_text(path, tier, artifact)

    status.record_acceptance(data, folder, artifact, date)
    if not again:
        status.set_stage(data, tiers.next_stage(tier, data["stage"]))
    status.save(folder, data)
    verb = "accept the changed" if again else "accept the"
    message = f"docs({artifact}): {verb} {artifact}\n\nAccepted: {artifact}\n"
    _commit(root, folder, [path.name, status.FILE], message, data["issue"])
    return data


def acceptance_commit(root: Path, artifact: str) -> str | None:
    """The newest commit on this branch that accepted the artifact, by its footer."""
    out = _git(root, "log", "-1", "--format=%H", f"--grep=^Accepted: {artifact}$")
    return out or None
