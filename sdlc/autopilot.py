"""When a design may be accepted without the author, and when such an acceptance goes back to them.

Anything uncertain is a refusal: its cost is one question to the author.
"""

from __future__ import annotations

import posixpath
import re
from pathlib import Path
from typing import Any

from sdlc import accept, markdown, paths, status

NAME = "autopilot"
_HEADING = re.compile(r"^ {0,3}(#{1,6})(?:\s+(.*))?$")
_BATCH = re.compile(r"batch\b", re.IGNORECASE)
_BATCH_LEVELS = (2, 3, 4)
_ITEM = re.compile(r"^(\s*)(?:[-*+]|\d+[.)])(?:\s+|$)")
_FILES = re.compile(r"^(\s*)(?:(?:[-*+]|\d+[.)])\s+)?(?:\*\*|__)files:?(?:\*\*|__):?", re.IGNORECASE)
_SPAN = re.compile(r"(?<!`)(`+)(?!`)(.+?)(?<!`)\1(?!`)")
_NOT_PLAIN = re.compile(r"""[*?{}\[\]\s,:;#|<>"'\\]""")
_NEXT_FIELD = re.compile(r"\*\*(?:mark|tests):?\*\*", re.IGNORECASE)
_UP = re.compile(r"(?<![a-z0-9.])\.\./")
_SAME_FOLDER = re.compile(r"/(?:\.?/)+")
_GLOB_PART = re.compile(r"\*\*/|\*\*|\*|\?")
_GLOB_FOR = {"**/": r"(?:\S*/)?", "**": r"\S*", "*": r"[^/\s]*", "?": r"[^/\s]"}


def _risk(scores: list[int] | None) -> str | None:
    if scores is None:
        return "the rubric's scores aren't recorded"
    if status.RISKY_SCORE in scores:
        return f"a rubric score is {status.RISKY_SCORE}"
    return None


def needs_author(data: dict[str, Any]) -> bool:
    """Whether autopilot accepted the design and the scores now call for the author."""
    entry = data["accepted"].get("design")
    return isinstance(entry, dict) and entry.get("by") == NAME and _risk(data["scores"]) is not None


def _entries(lines: list[str]) -> tuple[list[list[str]], int, bool]:
    """The text of each `Files` entry, how many batches there are, and whether each batch has
    exactly one and none is outside a batch."""
    found: list[list[str]] = []
    counts: list[int] = []
    stray = inside = False
    level = 0
    entry: list[str] | None = None
    indent = 0
    for line in lines:
        heading = _HEADING.match(line)
        if heading:
            entry = None
            depth = len(heading.group(1))
            if depth in _BATCH_LEVELS and _BATCH.match(heading.group(2) or ""):
                inside, level = True, depth
                counts.append(0)
            elif depth <= level:
                inside = False
            continue
        opened = _FILES.match(line)
        if opened:
            if inside:
                counts[-1] += 1
            else:
                stray = True
            indent = len(opened.group(1))
            entry = [line[opened.end() :]]
            found.append(entry)
            continue
        if entry is None:
            continue
        item = _ITEM.match(line)
        if item and len(item.group(1)) <= indent and _NEXT_FIELD.match(line[item.end() :]):
            entry = None
            continue
        entry.append(line[item.end() :] if item else line)
    return found, len(counts), not stray and all(count == 1 for count in counts)


def files(text: str) -> tuple[list[str], list[str]]:
    """The paths that the design's batches list, and why they can't be read for certain.

    They are read twice, and both must be certain: once with the lines in comments and code fences,
    so nothing is hidden from this, and once without, so a hidden entry can't stand in for a real one.
    """
    visible = [line for _, line in markdown.source_lines(text)]
    every, problems = _read(markdown.lines(text))
    shown, more = _read(visible)
    return list(dict.fromkeys(every + shown)), list(dict.fromkeys(problems + more))


def _read(lines: list[str]) -> tuple[list[str], list[str]]:
    entries, batches, matched = _entries(lines)
    if not batches:
        return [], ["the design has no `### Batch` heading to read files from"]
    problems = []
    if not matched:
        problems.append("the files can't be read: each batch needs exactly one `**Files:**` entry")
    out: list[str] = []
    for entry in entries:
        body = "\n".join(entry)
        spans = [span.group(2).strip() for span in _SPAN.finditer(body)]
        if not spans or body.rstrip().endswith(",") or _SPAN.sub("", body).replace(",", "").strip():
            problems.append("the files can't be read: a `**Files:**` entry holds only paths in backticks and commas")
        out += spans
    return out, problems


def _forms(text: str) -> list[str]:
    """The text with its backslashes as separators, as on Windows, and without them, as Markdown's escapes."""
    return [_SAME_FOLDER.sub("/", text.lower().replace("\\", mark)) for mark in ("/", "")]


def mentions(text: str, pattern: str) -> bool:
    """Whether a path that the glob matches appears anywhere in the text, in any letter case.

    The raw text is searched, not the paths read from it, so nothing that Markdown hides, or that
    is written around a path, gets past. A path spelled another way, such as through a symlink,
    isn't found here: the listed files are checked for that.
    """
    glob = pattern.lower().removeprefix("**/")
    if not glob:
        return False
    out, end = [], 0
    for part in _GLOB_PART.finditer(glob):
        out += [re.escape(glob[end : part.start()]), _GLOB_FOR[part.group()]]
        end = part.end()
    out.append(re.escape(glob[end:]))
    before = "(?<![a-z0-9])" if glob[0] not in "*?" else ""
    after = "(?![a-z0-9])" if glob[-1].isalnum() else ""
    found = re.compile(before + "".join(out) + after)
    return any(found.search(form) for form in _forms(text))


def _resolved(root: Path, path: str) -> str | None:
    """The path from the repo's root with its symlinks followed, or None when it leaves the repo."""
    try:
        return (root / path).resolve().relative_to(root.resolve()).as_posix()
    except (ValueError, OSError, RuntimeError):
        return None


def refusals(root: Path, folder: Path, data: dict[str, Any], cfg: dict[str, Any]) -> list[str]:
    """Each reason why the ticket's design can't be accepted without the author."""
    reasons = []
    if "design" in data["accepted"]:
        reasons.append("the design is already accepted, and a changed design is the author's to accept again")
    if not data["autopilot"]:
        reasons.append("autopilot is off for this ticket")
    risk = _risk(data["scores"])
    if risk:
        reasons.append(risk)
    text = (Path(folder) / "design.md").read_text(encoding="utf-8")
    if not accept.has_review(text):
        reasons.append(f"design.md has no `{accept.REVIEW_HEADING}` section with a `{accept.REVIEWER_LINE}` line")
    if accept.MARKER in text:
        reasons.append(f"design.md holds {accept.MARKER}")
    listed, problems = files(text)
    for pattern in cfg["protected_paths"]:
        if mentions(text, pattern):
            reasons.append(f"design.md names a protected path (`{pattern}`)")
    if cfg["protected_paths"] and any(_UP.search(form) for form in _forms(text)):
        reasons.append("design.md has a path with a `..` part, which may lead to a protected path")
    protected = [pattern.lower() for pattern in cfg["protected_paths"]]
    reasons += problems
    for name in listed:
        path = posixpath.normpath(name)
        plain = not (name.endswith("/") or name.startswith("/") or ".." in name.split("/") or _NOT_PLAIN.search(name))
        target = _resolved(Path(root), path) if plain else None
        if target is None or (Path(root) / path).is_dir():
            reasons.append(f"the files list `{name}`, which isn't a plain path to one file in the repo")
        elif paths.matches_any(path.lower(), protected):
            reasons.append(f"`{path}` is a protected path")
        elif paths.matches_any(target.lower(), protected):
            reasons.append(f"`{path}` leads to a protected path, `{target}`")
    return reasons
