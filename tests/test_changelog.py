"""CHANGELOG.md keeps a section, with an upgrade note, for each release from 0.6.0 (#74)."""

import json
import re
from itertools import pairwise
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
CHANGELOG = ROOT / "CHANGELOG.md"
MANIFEST = ROOT / ".claude-plugin" / "plugin.json"

UNRELEASED = "Unreleased"
VERSION = re.compile(r"[0-9]+\.[0-9]+\.[0-9]+")
PLACEHOLDERS = {"...", "- ..."}
HEADING = re.compile(r"#{1,6} ")
FENCE = re.compile(r" {0,3}(`{3,}|~{3,})(.*)")
CLOSER = re.compile(r" {0,3}(`{3,}|~{3,})[ \t]*")
PROSE, DELIMITER, CODE = "prose", "delimiter", "code"


def fence_opener(line: str) -> str | None:
    """The run of backticks or tildes that opens a fenced code block on this line: at most three
    spaces in, and for backticks no backtick after the run, as CommonMark reads it."""
    found = FENCE.fullmatch(line.rstrip())
    if not found or (found.group(1)[0] == "`" and "`" in found.group(2)):
        return None
    return found.group(1)


def closes(line: str, fence: str) -> bool:
    """Whether the line closes the fence: at most three spaces in, the same character, at least as many."""
    found = CLOSER.fullmatch(line)
    return bool(found) and found.group(1)[0] == fence[0] and len(found.group(1)) >= len(fence)


def outside_fences(lines: list[str]) -> list[tuple[str, str]]:
    """Each line, and what it is: prose, a fence's opening or closing line, or code inside a fence,
    so a `#` in a fence isn't a heading. A fence inside a list item is read as if the item weren't
    there: one left open in an item runs to the end of the file, where GitHub ends it with the item."""
    marked = []
    fence = None
    for line in lines:
        if fence is None and (opener := fence_opener(line)):
            fence = opener
            marked.append((line, DELIMITER))
        elif fence is not None and closes(line, fence):
            fence = None
            marked.append((line, DELIMITER))
        else:
            marked.append((line, PROSE if fence is None else CODE))
    return marked


def sections(text: str) -> list[tuple[str, str]]:
    """Each `## ` heading's title and the text under it, up to the next `## ` heading."""
    found: list[tuple[str, list[str]]] = []
    for line, kind in outside_fences(text.splitlines()):
        if kind == PROSE and line.startswith("## "):
            found.append((line[3:].strip(), []))
        elif found:
            found[-1][1].append(line)
    return [(title, "\n".join(body)) for title, body in found]


def as_tuple(version: str) -> tuple[int, ...]:
    return tuple(int(part) for part in version.split("."))


def heading_problems(text: str) -> list[str]:
    """What is wrong with the `## ` headings: names, the place of Unreleased, and their order."""
    titles = [title for title, _ in sections(text)]
    problems = []
    for index, title in enumerate(titles):
        if title == UNRELEASED:
            if index != 0:
                problems.append(f"`## {UNRELEASED}` must be the first section, not number {index + 1}")
        elif not VERSION.fullmatch(title):
            problems.append(f"`## {title}` is neither `{UNRELEASED}` nor a N.N.N version")
    releases = [title for title in titles if VERSION.fullmatch(title)]
    for newer, older in pairwise(releases):
        if as_tuple(newer) <= as_tuple(older):
            problems.append(f"`## {older}` comes after `## {newer}`: releases go newest first, each once")
    return problems


def newest_release_problem(text: str, version: str) -> str | None:
    """Why the newest release section isn't the version in plugin.json, or None if it is."""
    releases = [title for title, _ in sections(text) if title != UNRELEASED]
    if not releases:
        return f"no release section; `## {version}` is missing"
    if releases[0] != version:
        return f"the newest release section is `## {releases[0]}`, but plugin.json is at {version}"
    return None


def upgrade_note(body: str) -> list[str]:
    """The non-blank lines under `### Upgrade`, up to the next heading."""
    lines = outside_fences(body.splitlines())
    for start, (line, kind) in enumerate(lines):
        if kind == PROSE and line.strip() == "### Upgrade":
            note = []
            for rest, rest_kind in lines[start + 1 :]:
                if rest_kind == PROSE and HEADING.match(rest):
                    break
                if rest_kind != DELIMITER and rest.strip():
                    note.append(rest.strip())
            return note
    return []


def upgrade_problems(text: str) -> list[str]:
    """Each release section with no real upgrade note."""
    return [
        f"`## {title}` has no `### Upgrade` note"
        for title, body in sections(text)
        if title != UNRELEASED and not [line for line in upgrade_note(body) if line not in PLACEHOLDERS]
    ]


def changelog() -> str:
    assert CHANGELOG.is_file(), f"{CHANGELOG.relative_to(ROOT)} is missing"
    return CHANGELOG.read_text(encoding="utf-8")


def plugin_version() -> str:
    return json.loads(MANIFEST.read_text(encoding="utf-8"))["version"]


SAMPLE = """# Changelog

## Unreleased

### Changed

- something

## 0.10.0

### Upgrade

- Run `sdlc hooks install`.

## 0.9.0

### Upgrade

- Run `sdlc hooks install`.
"""


def test_current_version_has_a_section():
    assert newest_release_problem(changelog(), plugin_version()) is None
    assert newest_release_problem(SAMPLE, "0.10.0") is None
    assert "`## 0.11.0` is missing" in newest_release_problem("# Changelog\n", "0.11.0")


def test_a_section_newer_than_the_version_fails():
    problem = newest_release_problem(SAMPLE, "0.9.0")
    assert problem == "the newest release section is `## 0.10.0`, but plugin.json is at 0.9.0"


def test_headings_are_unreleased_or_versions_in_order():
    assert heading_problems(changelog()) == []
    assert heading_problems(SAMPLE) == []  # 0.10.0 above 0.9.0, as numbers
    assert heading_problems("## 0.9.0\n## 0.10.0\n") == [
        "`## 0.10.0` comes after `## 0.9.0`: releases go newest first, each once"
    ]
    assert heading_problems("## 0.9.0\n## 0.9.0\n") == [
        "`## 0.9.0` comes after `## 0.9.0`: releases go newest first, each once"
    ]
    assert heading_problems("## 0.9.0\n## Unreleased\n") == ["`## Unreleased` must be the first section, not number 2"]
    assert heading_problems("## Next\n") == ["`## Next` is neither `Unreleased` nor a N.N.N version"]


def test_every_section_has_an_upgrade_note():
    assert upgrade_problems(changelog()) == []
    assert upgrade_problems(SAMPLE) == []  # Unreleased may leave it out
    assert upgrade_problems("## 0.9.0\n\n### Changed\n\n- x\n") == ["`## 0.9.0` has no `### Upgrade` note"]
    assert upgrade_problems("## 0.9.0\n\n### Upgrade\n\n### Changed\n\n- x\n") == [
        "`## 0.9.0` has no `### Upgrade` note"
    ]


@pytest.mark.parametrize("placeholder", ["...", "- ..."])
def test_a_placeholder_upgrade_note_fails(placeholder):
    assert upgrade_problems(f"## 0.9.0\n\n### Upgrade\n\n{placeholder}\n") == ["`## 0.9.0` has no `### Upgrade` note"]


def test_covers_each_release_from_0_6_0():
    releases = [title for title, _ in sections(changelog()) if title != UNRELEASED]
    assert releases, "no release section; 0.6.0 to 0.9.0 are missing"
    assert releases[-1] == "0.6.0"
    for version in ("0.6.0", "0.7.0", "0.8.0", "0.9.0"):
        assert version in releases, f"`## {version}` is missing"


def test_a_fence_or_an_issue_number_is_not_a_heading():
    text = "## 0.9.0\n\n### Upgrade\n\n```markdown\n## Review\n# a comment\n```\n#90 is the issue.\n"
    assert heading_problems(text) == []
    assert upgrade_problems(text) == []
    assert upgrade_note(sections(text)[0][1]) == ["## Review", "# a comment", "#90 is the issue."]


def test_fences_close_as_commonmark_reads_them():
    four = "## 0.9.0\n\n### Upgrade\n\n````markdown\n```yaml\n## Review\n```\n````\n\n## 0.8.0\n\n### Upgrade\n\n- x\n"
    assert [title for title, _ in sections(four)] == ["0.9.0", "0.8.0"]
    inline = "## Unreleased\n\n```sdlc ship``` now folds.\n\n## 0.9.0\n\n### Changed\n\n- x\n"
    assert [title for title, _ in sections(inline)] == ["Unreleased", "0.9.0"]
    assert upgrade_problems(inline) == ["`## 0.9.0` has no `### Upgrade` note"]


def test_an_empty_fence_is_not_an_upgrade_note():
    assert upgrade_problems("## 0.9.0\n\n### Upgrade\n\n```\n```\n") == ["`## 0.9.0` has no `### Upgrade` note"]


def test_a_fenced_note_keeps_its_lines():
    assert upgrade_problems("## 0.9.0\n\n### Upgrade\n\n```sh\ny\n```\n") == []
    note = upgrade_note("### Upgrade\n\n````md\n```yaml\n---\nx\n```\n````\n")
    assert note == ["```yaml", "---", "x", "```"]


def test_an_indented_code_block_is_not_a_fence():
    text = "## 0.9.0\n\nExample:\n\n    ```\n\n### Upgrade\n\n- a\n\n## 0.8.0\n\n### Changed\n\n- b\n"
    assert [title for title, _ in sections(text)] == ["0.9.0", "0.8.0"]
    assert upgrade_problems(text) == ["`## 0.8.0` has no `### Upgrade` note"]
