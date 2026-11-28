"""The reader of a document's prose, as GitHub shows it (#67)."""

from pathlib import Path

import pytest

from sdlc import accept, config

ROOT = Path(__file__).resolve().parent.parent


def prose(text: str) -> list[str]:
    from sdlc import markdown

    return [line for _, line in markdown.prose_lines(text)]


def counts(text: str, word: str) -> bool:
    return any(word in line for line in prose(text))


def test_the_callers_read_through_markdown():
    from sdlc import markdown

    assert callable(markdown.source_lines) and callable(markdown.prose_lines)
    assert not hasattr(accept, "source_lines")
    assert not hasattr(accept, "_prose_lines")
    for name in ("prcheck.py", "autopilot.py"):
        source = (ROOT / "sdlc" / name).read_text()
        assert "accept._" not in source, name
        assert "markdown." in source, name


@pytest.mark.parametrize(
    ("text", "shown"),
    [
        # A fence closes only on its own character, at least as long.
        ("````\n```\nCloses #14\n```\n````\nafter", False),
        ("~~~\n```\nCloses #14\n~~~", False),
        ("```\nx\n```py\nCloses #14\n```", False),
        ("```\nx\n~~~\nCloses #14", False),
        # A backtick fence's info string holds no backtick.
        ("```js `x`\nCloses #14", True),
        # A fence is indented at most 3 spaces.
        ("   ```\nCloses #14\n```", False),
        # A comment block runs to the line that holds `-->`; text after it counts.
        ("<!-- a\nCloses #14\n-->\nafter", False),
        ("<!-- a\nb --> Closes #14", True),
        ("   <!--\nCloses #14", False),
        # A `<!--` in a code span opens nothing.
        ("Use `<!--` for notes.\nCloses #14", True),
        ("Text `Closes #14` here", False),
        ("Text <!-- Closes #14 --> here", False),
    ],
)
def test_todays_readings_hold(text, shown):
    assert counts(text, "Closes #14") is shown


def test_the_reader_is_a_protected_path():
    assert "sdlc/markdown.py" in config.load(ROOT)["protected_paths"]
