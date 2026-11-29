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

import bisect
import re
import string
from collections.abc import Callable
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
_LINE_BREAK = re.compile(r"\r\n|\r|\n")  # GitHub's line breaks, not every one that `str.splitlines` knows
_WHITESPACE = " \t"  # CommonMark's, not every space that `str.strip` knows
_CELL = re.compile(r"(?<!\\)\|")
_BACKTICKS = re.compile(r"`+")
_SPACE = "[ \t\n\x0b\x0c\r]"  # whitespace inside raw HTML, as cmark-gfm reads it: ASCII only
_ATTRIBUTE = (
    rf"{_SPACE}+[A-Za-z_:][A-Za-z0-9_.:-]*"
    rf"""(?:{_SPACE}*={_SPACE}*(?:[^ \t\n\x0b\x0c\r"'=<>`]+|'[^']*'|"[^"]*"))?"""
)
# An HTML tag or an autolink, which comes before a code span that starts inside it.
_TAG_OR_LINK = re.compile(
    rf"<[A-Za-z][A-Za-z0-9-]*(?:{_ATTRIBUTE})*{_SPACE}*/?>"
    rf"|</[A-Za-z][A-Za-z0-9-]*{_SPACE}*>"
    r"|<[A-Za-z][A-Za-z0-9.+-]{1,31}:[^ \t\n\x0b\x0c\r<>]*>"
    r"|<[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?"
    r"(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)*>"
)
# The other raw HTML forms, each to the text that ends it. A declaration is upper case, then whitespace.
_RAW_ENDS = (("<?", "?>"), ("<![CDATA[", "]]>"))
_DECLARATION = re.compile(rf"<![A-Z]+{_SPACE}")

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


def lines(text: str) -> list[str]:
    """The text's lines, broken only where GitHub breaks them: at CR, LF and CR LF."""
    out = _LINE_BREAK.split(text)
    if out[-1] == "":
        out.pop()
    return out


def _read(text: str) -> list[tuple[int, _Line]]:
    read = [_Line(raw) for raw in lines(text)]
    _Blocks(read).run()
    return [(number, line) for number, line in enumerate(read, 1) if line.shown]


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
    return bool(found) and found.group(1)[0] == fence[0] and len(found.group(1)) >= fence[1] and _blank(found.group(2))


def _can_interrupt(found: re.Match[str], rest: str) -> bool:
    """Whether a list item can interrupt a paragraph: a bullet, or an ordered item from 1, with content."""
    number = found.group(2)
    return (number is None or int(number) == 1) and not _blank(rest[found.end() :])


def _blank(text: str) -> bool:
    return not text.strip(_WHITESPACE)


def _cells(row: str) -> int:
    """How many cells a table row has, its outer pipes left out."""
    row = row.strip(_WHITESPACE)
    row = row[1:] if row.startswith("|") else row
    row = row[:-1] if row.endswith("|") and not row.endswith("\\|") else row
    return len(_CELL.split(row))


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
        self.empty: set[int] = set()  # the list items, by depth, that have held only a blank line so far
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
        blank = _blank(rest)
        line.start = at[pos]
        if matched == len(self.stack) and self._continues(index, line, s, at, pos, blank):
            return
        if matched < len(self.stack):
            if self.leaf == "para" and self.unit is not None and not blank and not _interrupts(rest):
                self.unit.lines.append(index)  # a lazy line continues the paragraph
                return
            del self.stack[matched:]
            self.empty = {depth for depth in self.empty if depth < matched}
            if self.leaf is not None and self.depth > matched:
                self._close()
        if self.leaf == "para" and self.unit is not None:
            if _SETEXT.match(rest):
                self._one_line(index)
                return
            header = self.lines[self.unit.lines[-1]]
            above = header.raw[header.start :]
            if "|" in rest and "|" in above and _DELIMITER.match(rest) and _cells(rest) == _cells(above):
                first = self.unit.lines.pop()
                if not self.unit.lines:
                    self.units.remove(self.unit)
                self._one_line(first)
                self._one_line(index)
                self.leaf, self.depth = "table", len(self.stack)
                return
        self._starts(index, line, s, at, pos)

    def _match(self, s: str) -> tuple[int, int]:
        """How far the open containers' markers reach on this line, and how many of them match."""
        pos = 0
        for matched, column in enumerate(self.stack):
            if column is None:
                if not _QUOTE.match(s, pos):
                    return pos, matched
                pos += _indent(s, pos) + 1
                pos += s[pos : pos + 1] == " "
            elif _blank(s[pos:]):
                if matched in self.empty:  # an item begins with at most one blank line
                    return pos, matched
            else:
                if pos + _indent(s, pos) < column:
                    return pos, matched
                self.empty.discard(matched)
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
            if _blank(rest):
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
                empty = _blank(s[marker:])
                column = marker + 1 if empty or spaces >= 5 else marker + spaces
                self.empty.discard(len(self.stack))
                if empty:
                    self.empty.add(len(self.stack))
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
        closed, cut = _raw_comments(line.raw[unit.end :])
        line.comments += [(unit.end + start, unit.end + end) for start, end in closed]
        if cut is not None:
            line.comments.append((unit.end + cut, len(line.raw)))
            self.open = True

    def _inline(self, unit: _Unit) -> None:
        parts = [(self.lines[index], self.lines[index].raw[self.lines[index].start :]) for index in unit.lines]
        text = "\n".join(part for _, part in parts)
        code, comments = _spans(text)
        if self.open:
            # Everything up to the first comment's `-->` is hidden; the spans in it with it.
            cut = comments[0][1] if comments else len(text)
            self.open = not comments
            comments = [(0, cut), *(span for span in comments if span[0] >= cut)]
            code = [span for span in code if span[0] >= cut]
        _place(comments, parts, lambda line: line.comments)
        _place(code, parts, lambda line: line.code)


def _place(spans: list[Interval], parts: list[tuple[_Line, str]], into: Callable[[_Line], list[Interval]]) -> None:
    """Add each part of the spans, which are in order and don't overlap, to the line it falls in."""
    first, offset = 0, 0
    for line, part in parts:
        end = offset + len(part)
        while first < len(spans) and spans[first][1] <= offset:
            first += 1
        k = first
        while k < len(spans) and spans[k][0] < end:
            low, high = max(spans[k][0], offset), min(spans[k][1], end)
            if low < high:
                into(line).append((line.start + low - offset, line.start + high - offset))
            k += 1
        offset = end + 1


class _Next:
    """`str.find` for a scan that only moves forward: a search reuses the last answer while it holds,
    so text with many unclosed openers is still read in linear time."""

    def __init__(self, text: str) -> None:
        self.text = text
        self.last: dict[str, tuple[int, int]] = {}

    def find(self, sub: str, start: int) -> int:
        known = self.last.get(sub)
        if known is not None and known[0] <= start and (known[1] < 0 or start <= known[1]):
            return known[1]
        found = self.text.find(sub, start)
        self.last[sub] = (start, found)
        return found


def _spans(text: str) -> tuple[list[Interval], list[Interval]]:
    """The code spans and the HTML comments. Of those, raw HTML and autolinks, whichever starts first wins."""
    code: list[Interval] = []
    comments: list[Interval] = []
    runs: dict[int, list[int]] = {}  # where each backtick run starts, by its length
    for run in _BACKTICKS.finditer(text):
        runs.setdefault(run.end() - run.start(), []).append(run.start())
    find = _Next(text).find
    i = 0
    while i < len(text):
        char = text[i]
        if char == "\\" and i + 1 < len(text) and text[i + 1] in _PUNCTUATION:
            i += 2
        elif char == "`":
            end = i
            while end < len(text) and text[end] == "`":
                end += 1
            starts = runs.get(end - i, [])
            k = bisect.bisect_left(starts, end)
            if k < len(starts):
                closed = starts[k] + (end - i)  # the closing run is as long as the opening one
                code.append((i, closed))
                i = closed
            else:
                i = end
        elif char == "<":
            if text.startswith("<!--", i) and (end := _comment_end(text, i, find)) is not None:
                comments.append((i, end))
                i = end
            else:
                i = _raw_end(text, i, find)
        else:
            i += 1
    return code, comments


def _raw_end(text: str, start: int, find: Callable[[str, int], int]) -> int:
    """Where the raw HTML or autolink at `start` ends, or the next character when there is none."""
    found = _TAG_OR_LINK.match(text, start)
    if found:
        return found.end()
    for opener, closer in _RAW_ENDS:
        if text.startswith(opener, start):
            end = find(closer, start + len(opener))
            return start + 1 if end < 0 else end + len(closer)
    if _DECLARATION.match(text, start):
        end = find(">", start)
        return start + 1 if end < 0 else end + 1
    return start + 1


def _comment_end(text: str, start: int, find: Callable[[str, int], int]) -> int | None:
    """Where an HTML comment at `start` ends: `<!-->`, `<!--->`, or `<!--` up to the next `-->`."""
    for whole in ("<!-->", "<!--->"):
        if text.startswith(whole, start):
            return start + len(whole)
    end = find("-->", start + 4)
    return None if end < 0 else end + 3


def _raw_comments(raw: str) -> tuple[list[Interval], int | None]:
    """The closed comments in raw HTML, where code spans are not code, and where an unclosed one starts."""
    out = []
    i = raw.find("<!--")
    while i >= 0:
        end = _comment_end(raw, i, raw.find)
        if end is None:
            return out, i
        out.append((i, end))
        i = raw.find("<!--", end)
    return out, None


def _cut(raw: str, hidden: list[Interval]) -> str:
    if not hidden:
        return raw
    keep = [True] * len(raw)
    for start, end in hidden:
        keep[start:end] = [False] * max(0, end - start)
    return "".join(char for char, kept in zip(raw, keep, strict=True) if kept)
