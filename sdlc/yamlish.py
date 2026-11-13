"""A reader and writer for the small part of YAML that the plugin's own files use.

The plugin writes `status.yaml` itself and `init` writes `sdlc.yaml` from a template, so both stay
in one simple form: maps and lists by indentation, flow lists and maps on one line, and plain or
quoted scalars. Anything else (block scalars, anchors, tabs) is refused with the line's number.
A refusal is safer than a guess: the gate hook treats it as an unreadable file.
"""

from __future__ import annotations

import re
from typing import Any

KEY = re.compile(r"^([A-Za-z0-9_.\-]+):(?:\s+(.*))?$")
INT = re.compile(r"^-?\d+$")
RESERVED_START = "|>&*!%@`"
NEEDS_QUOTES = re.compile(r"""[:#,\[\]{}"'\\]""")


class YamlishError(ValueError):
    """The text is outside the simple form."""


def loads(text: str) -> dict[str, Any]:
    lines = _lines(text)
    if not lines:
        return {}
    if lines[0][1] != 0:
        raise YamlishError(f"line {lines[0][0]}: the first key is indented")
    value, index = _block(lines, 0, 0)
    if index != len(lines):
        raise YamlishError(f"line {lines[index][0]}: indentation matches no enclosing block")
    if not isinstance(value, dict):
        raise YamlishError("line 1: the file must be a map of keys")
    return value


def _lines(text: str) -> list[tuple[int, int, str]]:
    out = []
    for number, raw in enumerate(text.splitlines(), start=1):
        stripped = raw.lstrip(" ")
        if stripped.startswith("\t"):
            raise YamlishError(f"line {number}: a tab in the indentation")
        content = _strip_comment(stripped, number).rstrip()
        if content:
            out.append((number, len(raw) - len(stripped), content))
    return out


def _strip_comment(text: str, number: int) -> str:
    quote = None
    for i, char in enumerate(text):
        if quote:
            if char == "\\" and quote == '"':
                continue
            if char == quote and not (quote == '"' and i > 0 and text[i - 1] == "\\"):
                quote = None
        elif char in "\"'" and (i == 0 or text[i - 1] in " [{,:"):
            quote = char
        elif char == "#" and (i == 0 or text[i - 1] == " "):
            return text[:i]
    return text


def _block(lines: list[tuple[int, int, str]], index: int, indent: int) -> tuple[Any, int]:
    if lines[index][2].startswith("- ") or lines[index][2] == "-":
        return _list(lines, index, indent)
    return _map(lines, index, indent)


def _map(lines: list[tuple[int, int, str]], index: int, indent: int) -> tuple[dict, int]:
    out: dict[str, Any] = {}
    while index < len(lines):
        number, this_indent, content = lines[index]
        if this_indent < indent:
            break
        if this_indent > indent:
            raise YamlishError(f"line {number}: indented more than its block")
        match = KEY.match(content)
        if not match:
            raise YamlishError(f"line {number}: expected `key: value`")
        key, rest = match.group(1), match.group(2)
        if key in out:
            raise YamlishError(f"line {number}: the key `{key}` appears twice")
        index += 1
        if rest is None or rest == "":
            if index < len(lines) and lines[index][1] > indent:
                out[key], index = _block(lines, index, lines[index][1])
            else:
                out[key] = None
        else:
            out[key] = _value(rest, number)
    return out, index


def _list(lines: list[tuple[int, int, str]], index: int, indent: int) -> tuple[list, int]:
    out = []
    while index < len(lines):
        number, this_indent, content = lines[index]
        if this_indent < indent:
            break
        if this_indent > indent:
            raise YamlishError(f"line {number}: indented more than its block")
        if not content.startswith("- "):
            raise YamlishError(f"line {number}: expected a `- ` list item")
        out.append(_value(content[2:].strip(), number))
        index += 1
    return out, index


def _value(text: str, number: int) -> Any:
    if text[0] in "[{":
        value, end = _flow(text, 0, number)
        if text[end:].strip():
            raise YamlishError(f"line {number}: text after the closing bracket")
        return value
    return _scalar(text, number)


def _scalar(text: str, number: int) -> Any:
    if text[0] in RESERVED_START:
        raise YamlishError(f"line {number}: `{text[0]}` starts a form that isn't supported")
    if text[0] == '"':
        if len(text) < 2 or text[-1] != '"':
            raise YamlishError(f"line {number}: a double quote is not closed")
        return _unescape(text[1:-1], number)
    if text[0] == "'":
        if len(text) < 2 or text[-1] != "'":
            raise YamlishError(f"line {number}: a single quote is not closed")
        return text[1:-1].replace("''", "'")
    if text in ("null", "~"):
        return None
    if text == "true":
        return True
    if text == "false":
        return False
    if INT.match(text):
        return int(text)
    return text


def _unescape(body: str, number: int) -> str:
    out = []
    i = 0
    while i < len(body):
        char = body[i]
        if char == "\\":
            if i + 1 >= len(body) or body[i + 1] not in '"\\':
                raise YamlishError(f"line {number}: an escape other than \\\" or \\\\")
            out.append(body[i + 1])
            i += 2
        elif char == '"':
            raise YamlishError(f"line {number}: a double quote inside a quoted value")
        else:
            out.append(char)
            i += 1
    return "".join(out)


def _flow(text: str, i: int, number: int) -> tuple[Any, int]:
    """Parse a flow list or map that opens at text[i]. Return it and the index after it."""
    opener = text[i]
    closer = "]" if opener == "[" else "}"
    out: Any = [] if opener == "[" else {}
    i = _skip(text, i + 1)
    if i < len(text) and text[i] == closer:
        return out, i + 1
    while True:
        if i >= len(text):
            raise YamlishError(f"line {number}: `{opener}` is not closed")
        if opener == "{":
            end = text.find(":", i)
            key = text[i:end].strip() if end != -1 else ""
            if not KEY.match(key + ":"):
                raise YamlishError(f"line {number}: expected `key: value` inside braces")
            if key in out:
                raise YamlishError(f"line {number}: the key `{key}` appears twice")
            i = _skip(text, end + 1)
            if i >= len(text):
                raise YamlishError(f"line {number}: `{opener}` is not closed")
            out[key], i = _flow_item(text, i, number)
        else:
            item, i = _flow_item(text, i, number)
            out.append(item)
        i = _skip(text, i)
        if i >= len(text):
            raise YamlishError(f"line {number}: `{opener}` is not closed")
        if text[i] == closer:
            return out, i + 1
        if text[i] != ",":
            raise YamlishError(f"line {number}: expected `,` or `{closer}`")
        i = _skip(text, i + 1)


def _flow_item(text: str, i: int, number: int) -> tuple[Any, int]:
    if text[i] in "[{":
        return _flow(text, i, number)
    if text[i] in "\"'":
        quote = text[i]
        j = i + 1
        while j < len(text):
            if text[j] == "\\" and quote == '"':
                j += 2
                continue
            if text[j] == quote:
                if quote == "'" and j + 1 < len(text) and text[j + 1] == "'":
                    j += 2
                    continue
                return _scalar(text[i : j + 1], number), j + 1
            j += 1
        raise YamlishError(f"line {number}: a quote is not closed")
    j = i
    while j < len(text) and text[j] not in ",]}":
        j += 1
    bare = text[i:j].strip()
    if not bare:
        raise YamlishError(f"line {number}: an empty item")
    return _scalar(bare, number), j


def _skip(text: str, i: int) -> int:
    while i < len(text) and text[i] == " ":
        i += 1
    return i


def dumps(data: dict[str, Any]) -> str:
    if not isinstance(data, dict):
        raise YamlishError("only a map can be written")
    return "".join(line + "\n" for line in _dump_map(data, 0))


def _dump_map(data: dict[str, Any], indent: int) -> list[str]:
    pad = " " * indent
    lines = []
    for key, value in data.items():
        if not isinstance(key, str) or not KEY.match(key + ":"):
            raise YamlishError(f"`{key}` can't be written as a key")
        if isinstance(value, dict) and any(isinstance(v, dict) for v in value.values()):
            lines.append(f"{pad}{key}:")
            lines.extend(_dump_map(value, indent + 2))
        elif isinstance(value, list) and any(isinstance(v, (dict, list)) for v in value):
            lines.append(f"{pad}{key}:")
            lines.extend(f"{pad}  - {_dump_flow(item)}" for item in value)
        else:
            lines.append(f"{pad}{key}: {_dump_flow(value)}")
    return lines


def _dump_flow(value: Any) -> str:
    if isinstance(value, dict):
        for key in value:
            if not isinstance(key, str) or not KEY.match(key + ":"):
                raise YamlishError(f"`{key}` can't be written as a key")
        return "{" + ", ".join(f"{k}: {_dump_flow(v)}" for k, v in value.items()) + "}"
    if isinstance(value, list):
        return "[" + ", ".join(_dump_flow(v) for v in value) + "]"
    if value is None:
        return "null"
    if value is True:
        return "true"
    if value is False:
        return "false"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, str):
        return _dump_str(value)
    raise YamlishError(f"a {type(value).__name__} can't be written")


def _dump_str(value: str) -> str:
    if "\n" in value or "\r" in value:
        raise YamlishError("a value with a line break can't be written")
    plain = (
        value != ""
        and value == value.strip()
        and value[0] not in RESERVED_START + "-"
        and not NEEDS_QUOTES.search(value)
        and value not in ("null", "~", "true", "false")
        and not INT.match(value)
    )
    if plain:
        return value
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'
