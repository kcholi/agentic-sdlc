"""Accept the design: one commit that holds the document, its content hash and a footer.

The commit is found later by its `Accepted:` footer, whatever SHA a rebase has given it.
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path
from typing import Any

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


def _head(root: Path) -> str:
    """The current commit, or an empty string on a branch with none. It never raises for a git error."""
    result = subprocess.run(["git", "rev-parse", "-q", "--verify", "HEAD"],
                            cwd=root, capture_output=True, text=True, check=False)  # fmt: skip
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


def source_lines(text: str) -> list[tuple[int, str]]:
    """Each line outside fenced code and comment blocks, numbered from 1, with its inline code.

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
        if _BLOCK_COMMENT.match(_without_code(line)):
            commented, line = True, ""
        out.append((number, line))
    return out


def _without_code(line: str) -> str:
    return _CLOSED_COMMENT.sub("", _CODE_SPAN.sub("", line))


def _prose_lines(text: str) -> list[tuple[int, str]]:
    """The source lines without their inline code and HTML comments."""
    return [(number, _without_code(line)) for number, line in source_lines(text)]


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


def accept(
    root: Path, folder: Path, artifact: str, date: str, cfg: dict[str, Any] | None = None, auto: bool = False
) -> dict:
    """Record the acceptance and commit it. Returns the status as saved.

    With `auto`, it is autopilot's acceptance, which is refused unless `autopilot.refusals` finds
    nothing. `cfg` is needed for that.
    """
    from sdlc import autopilot  # it reads documents with this module's helpers

    if auto and artifact != "design":
        raise AcceptError(f"`--auto` accepts only the design, not `{artifact}`")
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

    returned = again and artifact == "design" and autopilot.needs_author(data)
    if not again and data["stage"] != "design":
        raise AcceptError(f"the design is accepted at stage `design`, and the ticket is at `{data['stage']}`")
    if auto:
        if cfg is None:
            raise AcceptError("an automatic acceptance needs the project's settings")
        reasons = autopilot.refusals(root, folder, data, cfg)
        if reasons:
            raise AcceptError("the design can't be accepted automatically, so ask the author: " + "; ".join(reasons))
    changed = artifact in status.mismatches(data, folder)
    if again and not changed and not returned:
        raise AcceptError(f"{path.name} is accepted and hasn't changed since")
    _check_text(path, tier, artifact)

    status.record_acceptance(data, folder, artifact, date, by=autopilot.NAME if auto else None)
    if not again:
        status.set_stage(data, tiers.next_stage(tier, data["stage"]))
    before = (Path(folder) / status.FILE).read_bytes()
    head = _head(root)
    verb = "accept the changed" if changed else "accept the"
    message = f"docs({artifact}): {verb} {artifact}\n\nAccepted: {artifact}\n"
    try:
        status.save(folder, data)
        _commit(root, folder, [path.name, status.FILE], message, data["issue"])
    except BaseException:
        # Else the gate would be open with no acceptance commit, and accepting again refused.
        if _head(root) not in ("", head):  # interrupted after the commit was made
            raise
        (Path(folder) / status.FILE).write_bytes(before)
        names = [str(Path(folder) / name) for name in (path.name, status.FILE)]
        subprocess.run(["git", "reset", "-q", "--", *names], cwd=root, capture_output=True, check=False)
        raise
    return data


def acceptance_commit(root: Path, artifact: str) -> str | None:
    """The newest commit on this branch that accepted the artifact, by its footer."""
    out = _git(root, "log", "-1", "--format=%H", f"--grep=^Accepted: {artifact}$")
    return out or None
