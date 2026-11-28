"""Markdown as GitHub shows it, read with the standard library only.

`sdlc accept` reads a design's open decisions and review line through it, autopilot its visible
lines, and `sdlc pr-check` a description's closing line.
"""

from __future__ import annotations

import re

_FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
_COMMENT_END = "-->"
_CLOSED_COMMENT = re.compile(r"<!--.*?-->")
_BLOCK_COMMENT = re.compile(r"^ {0,3}<!--")
_CODE_SPAN = re.compile(r"(`+).*?\1")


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


def prose_lines(text: str) -> list[tuple[int, str]]:
    """The source lines without their inline code and HTML comments."""
    return [(number, _without_code(line)) for number, line in source_lines(text)]
