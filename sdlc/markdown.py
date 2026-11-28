"""Markdown as GitHub shows it, read with the standard library only.

`sdlc accept` reads a design's open decisions and review line through it, autopilot its visible
lines, and `sdlc pr-check` a description's closing line. Only what decides whether text is shown
is modelled: block quotes, list items, fenced and indented code, HTML comments, code spans, and
the one-line blocks that end a paragraph. Everything else reads as prose.

The text is read in two passes. The first goes line by line through the blocks, as CommonMark
does: each line is matched against the open containers, then read at the column they leave. The
second reads each paragraph's code spans and comments over all its lines together, since both can
cross a line break, and maps what is hidden back to the lines.
"""

from __future__ import annotations

import re
import string
from dataclasses import dataclass, field

_TAB = 4
_FENCE = re.compile(r" {0,3}(`{3,}|~{3,})(.*)$")
_ITEM = re.compile(r" {0,3}([-+*]|(\d{1,9})[.)])(?= |$)")
_BREAK = re.compile(r" {0,3}([-*_])(?: *\1){2,} *$")
_HEADING = re.compile(r" {0,3}#{1,6}(?: |$)")
_SETEXT = re.compile(r" {0,3}(?:=+|-+) *$")
_DELIMITER = re.compile(r" {0,3}\|? *:?-+:? *(?:\| *:?-+:? *)*\|? *$")
_COMMENT = re.compile(r" {0,3}<!--")
_QUOTE = re.compile(r" {0,3}>")
_PUNCTUATION = frozenset(string.punctuation)

Interval = tuple[int, int]


@dataclass
class _Line:
    raw: str
    shown: bool = True
    start: int = 0  # where the line's content begins in `raw`, after its containers' markers
    comments: list[Interval] = field(default_factory=list)  # hidden in both views
    code: list[Interval] = field(default_factory=list)  # hidden in prose only


@dataclass
class _Unit:
    """A run of lines read together: inline text, or an HTML comment block."""

    kind: str  # "inline" or "comment"
    lines: list[int]
    closed: bool = False  # a comment block: whether its `-->` came
    end: int = 0  # a closed comment block: where its `-->` ends on its last line


def source_lines(text: str) -> list[tuple[int, str]]:
    """Each line outside code blocks and HTML comment blocks, numbered from 1. The text is as
    written, including any `>` or list marker, with code spans kept and HTML comments removed."""
    return [(number, _cut(line.raw, line.comments)) for number, line in _read(text)]


def prose_lines(text: str) -> list[tuple[int, str]]:
    """The same lines with their code spans removed as well."""
    return [(number, _cut(line.raw, line.comments + line.code)) for number, line in _read(text)]


def _read(text: str) -> list[tuple[int, _Line]]:
    lines = [_Line(raw) for raw in text.splitlines()]
    _Blocks(lines).run()
    return [(number, line) for number, line in enumerate(lines, 1) if line.shown]


def _expand(raw: str) -> tuple[str, list[int]]:
    """The line with its tabs as spaces to the next stop of 4, and where each column is in `raw`."""
    out: list[str] = []
    at: list[int] = []
    for index, char in enumerate(raw):
        width = _TAB - len(at) % _TAB if char == "\t" else 1
        out.append(" " * width if char == "\t" else char)
        at += [index] * width
    at.append(len(raw))
    return "".join(out), at


def _indent(s: str, pos: int) -> int:
    end = pos
    while end < len(s) and s[end] == " ":
        end += 1
    return end - pos


def _opens_fence(rest: str) -> tuple[str, int] | None:
    found = _FENCE.match(rest)
    if not found:
        return None
    fence = found.group(1)
    if fence[0] == "`" and "`" in found.group(2):
        return None
    return fence[0], len(fence)


def _closes_fence(rest: str, fence: tuple[str, int]) -> bool:
    found = _FENCE.match(rest)
    return (
        bool(found) and found.group(1)[0] == fence[0] and len(found.group(1)) >= fence[1] and not found.group(2).strip()
    )


def _can_interrupt(found: re.Match[str], rest: str) -> bool:
    """Whether a list item can interrupt a paragraph: a bullet, or an ordered item from 1, with content."""
    number = found.group(2)
    return (number is None or int(number) == 1) and bool(rest[found.end() :].strip())


def _interrupts(rest: str) -> bool:
    """Whether the line starts a block that ends an open paragraph."""
    if _QUOTE.match(rest) or _BREAK.match(rest) or _HEADING.match(rest) or _COMMENT.match(rest):
        return True
    if _opens_fence(rest):
        return True
    item = _ITEM.match(rest)
    return bool(item) and _can_interrupt(item, rest)


class _Blocks:
    """The first pass: which lines are code or comment blocks, and which are read inline together."""

    def __init__(self, lines: list[_Line]) -> None:
        self.lines = lines
        self.stack: list[int | None] = []  # None for a block quote, else a list item's content column
        self.leaf: str | None = None  # "para", "fence", "code", "comment" or "table"
        self.depth = 0  # how many containers hold the leaf
        self.fence: tuple[str, int] = ("`", 3)
        self.unit: _Unit | None = None
        self.units: list[_Unit] = []

    def run(self) -> None:
        for index, line in enumerate(self.lines):
            self._line(index, line)
        self._close()
        _Inline(self.lines, self.units).run()

    def _close(self) -> None:
        self.leaf, self.unit = None, None

    def _open(self, kind: str, index: int) -> _Unit:
        self.unit = _Unit(kind, [index])
        self.units.append(self.unit)
        return self.unit

    def _one_line(self, index: int) -> None:
        self._close()
        self._open("inline", index)
        self.unit = None

    def _line(self, index: int, line: _Line) -> None:
        s, at = _expand(line.raw)
        pos, matched = self._match(s)
        rest = s[pos:]
        blank = not rest.strip()
        line.start = at[pos]
        if matched == len(self.stack) and self._continues(index, line, s, at, pos, blank):
            return
        if matched < len(self.stack):
            if self.leaf == "para" and self.unit is not None and not blank and not _interrupts(rest):
                self.unit.lines.append(index)  # a lazy line continues the paragraph
                return
            del self.stack[matched:]
            if self.leaf is not None and self.depth > matched:
                self._close()
        if self.leaf == "para" and self.unit is not None:
            if _SETEXT.match(rest):
                self._one_line(index)
                return
            if "|" in rest and _DELIMITER.match(rest) and "|" in self.lines[self.unit.lines[-1]].raw:
                header = self.unit.lines.pop()
                if not self.unit.lines:
                    self.units.remove(self.unit)
                self._one_line(header)
                self._one_line(index)
                self.leaf, self.depth = "table", len(self.stack)
                return
        self._starts(index, line, s, at, pos)

    def _match(self, s: str) -> tuple[int, int]:
        """How far the open containers' markers reach on this line, and how many of them match."""
        pos = 0
        for matched, column in enumerate(self.stack):
            if column is None:
                if not _QUOTE.match(s, pos) or _indent(s, pos) > 3:
                    return pos, matched
                pos += _indent(s, pos) + 1
                pos += s[pos : pos + 1] == " "
            elif s[pos:].strip():
                if pos + _indent(s, pos) < column:
                    return pos, matched
                pos = column
        return pos, len(self.stack)

    def _continues(self, index: int, line: _Line, s: str, at: list[int], pos: int, blank: bool) -> bool:
        """Whether the open fence, comment block, indented code or table takes this line."""
        rest = s[pos:]
        if self.leaf == "fence":
            line.shown = False
            if _closes_fence(rest, self.fence):
                self._close()
            return True
        if self.leaf == "comment":
            assert self.unit is not None
            self.unit.lines.append(index)
            end = line.raw.find("-->", at[pos])
            if end < 0:
                line.shown = False
            else:
                self._end_comment(line, at[pos], end + 3)
            return True
        if self.leaf == "code":
            if blank or _indent(s, pos) >= 4:
                line.shown = False
                return True
            self._close()
        if self.leaf == "table":
            if blank or _interrupts(rest):
                self._close()
                return False
            self._one_line(index)
            self.leaf = "table"
            return True
        return False

    def _end_comment(self, line: _Line, start: int, end: int) -> None:
        assert self.unit is not None
        self.unit.closed, self.unit.end = True, end
        line.comments.append((start, end))
        self._close()

    def _starts(self, index: int, line: _Line, s: str, at: list[int], pos: int) -> None:
        """Open the containers and the leaf that the rest of the line starts."""
        while True:
            rest = s[pos:]
            indent = _indent(s, pos)
            if not rest.strip():
                if self.leaf == "para":
                    self._close()
                return
            if indent >= 4:
                if self.leaf == "para":
                    self._text(index, line, at, pos)
                    return
                self._close()
                self.leaf, self.depth = "code", len(self.stack)
                line.shown = False
                return
            if _QUOTE.match(rest):
                self._close()
                self.stack.append(None)
                pos += indent + 1
                pos += s[pos : pos + 1] == " "
                continue
            if _BREAK.match(rest) or _HEADING.match(rest):
                self._one_line(index)
                return
            item = _ITEM.match(rest)
            if item and (self.leaf != "para" or _can_interrupt(item, rest)):
                self._close()
                marker = pos + item.end()
                spaces = _indent(s, marker)
                column = marker + 1 if not s[marker:].strip() or spaces >= 5 else marker + spaces
                self.stack.append(column)
                pos = min(column, len(s))
                continue
            fence = _opens_fence(rest)
            if fence:
                self._close()
                self.leaf, self.depth, self.fence = "fence", len(self.stack), fence
                line.shown = False
                return
            if _COMMENT.match(rest):
                self._close()
                self._open("comment", index)
                self.leaf, self.depth = "comment", len(self.stack)
                start = at[pos + indent]
                end = line.raw.find("-->", start + 2)
                if end < 0:
                    line.shown = False
                else:
                    self._end_comment(line, at[pos], end + 3)
                return
            self._text(index, line, at, pos)
            return

    def _text(self, index: int, line: _Line, at: list[int], pos: int) -> None:
        line.start = at[pos]
        if self.leaf == "para" and self.unit is not None:
            self.unit.lines.append(index)
            return
        self._close()
        self._open("inline", index)
        self.leaf, self.depth = "para", len(self.stack)


class _Inline:
    """The second pass: code spans and comments, over each unit's lines together.

    A comment block cut off before its `-->` leaves a raw `<!--` in GitHub's output, which its
    HTML sanitizer reads as a comment running to the next raw `-->`: that of a later comment block,
    or of an inline comment. Everything up to it is hidden, whatever container it is in.
    """

    def __init__(self, lines: list[_Line], units: list[_Unit]) -> None:
        self.lines = lines
        self.units = units
        self.open = False  # a raw `<!--` is waiting for its `-->`

    def run(self) -> None:
        for unit in self.units:
            if unit.kind == "comment":
                self._comment(unit)
            else:
                self._inline(unit)

    def _comment(self, unit: _Unit) -> None:
        if not unit.closed:
            self.open = True
            return
        self.open = False
        line = self.lines[unit.lines[-1]]
        tail = line.raw[unit.end :]
        for start, end in _comments(tail):
            line.comments.append((unit.end + start, unit.end + end))
        cut = _unclosed(tail)
        if cut is not None:
            line.comments.append((unit.end + cut, len(line.raw)))
            self.open = True

    def _inline(self, unit: _Unit) -> None:
        parts = [(self.lines[index], self.lines[index].raw[self.lines[index].start :]) for index in unit.lines]
        text = "\n".join(part for _, part in parts)
        code, comments = _spans(text)
        if self.open:
            cut = comments[0][1] if comments else len(text)
            self.open = not comments
            comments = [(0, cut), *comments]
        offset = 0
        for line, part in parts:
            for start, end in comments:
                _clip(line.comments, line.start, offset, len(part), start, end)
            for start, end in code:
                _clip(line.code, line.start, offset, len(part), start, end)
            offset += len(part) + 1


def _clip(out: list[Interval], base: int, offset: int, size: int, start: int, end: int) -> None:
    """Add the part of [start, end) that falls in the line at `offset`, as an interval of its raw text."""
    low, high = max(start, offset), min(end, offset + size)
    if low < high:
        out.append((base + low - offset, base + high - offset))


def _spans(text: str) -> tuple[list[Interval], list[Interval]]:
    """The code spans and the HTML comments, whichever starts first winning."""
    code: list[Interval] = []
    comments: list[Interval] = []
    i = 0
    while i < len(text):
        char = text[i]
        if char == "\\" and i + 1 < len(text) and text[i + 1] in _PUNCTUATION:
            i += 2
        elif char == "`":
            run = i
            while run < len(text) and text[run] == "`":
                run += 1
            closer = re.compile(rf"(?<!`)`{{{run - i}}}(?!`)").search(text, run)
            if closer:
                code.append((i, closer.end()))
                i = closer.end()
            else:
                i = run
        elif text.startswith("<!--", i) and (end := _comment_end(text, i)) is not None:
            comments.append((i, end))
            i = end
        else:
            i += 1
    return code, comments


def _comment_end(text: str, start: int) -> int | None:
    """Where an HTML comment at `start` ends: `<!-->`, `<!--->`, or `<!--` up to the next `-->`."""
    for whole in ("<!-->", "<!--->"):
        if text.startswith(whole, start):
            return start + len(whole)
    end = text.find("-->", start + 4)
    return None if end < 0 else end + 3


def _comments(raw: str) -> list[Interval]:
    """The closed comments in raw HTML, where code spans are not code."""
    out = []
    i = raw.find("<!--")
    while i >= 0:
        end = _comment_end(raw, i)
        if end is None:
            break
        out.append((i, end))
        i = raw.find("<!--", end)
    return out


def _unclosed(raw: str) -> int | None:
    """Where an unclosed `<!--` starts in raw HTML, if one does."""
    i = raw.find("<!--")
    while i >= 0:
        end = _comment_end(raw, i)
        if end is None:
            return i
        i = raw.find("<!--", end)
    return None


def _cut(raw: str, hidden: list[Interval]) -> str:
    if not hidden:
        return raw
    keep = [True] * len(raw)
    for start, end in hidden:
        keep[start:end] = [False] * max(0, end - start)
    return "".join(char for char, kept in zip(raw, keep, strict=True) if kept)
