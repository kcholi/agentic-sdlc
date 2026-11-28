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


# Each example below was checked against GitHub's renderer (`gh api markdown`) before the code.


def test_source_lines_keep_code_spans_and_drop_comments():
    from sdlc import markdown

    text = "Use `a.py` <!-- note --> here\n\n```\ncode\n```\nend"
    assert markdown.source_lines(text) == [(1, "Use `a.py`  here"), (2, ""), (6, "end")]
    assert markdown.prose_lines(text) == [(1, "Use   here"), (2, ""), (6, "end")]


@pytest.mark.parametrize(
    ("text", "shown"),
    [
        ("Text <!-- a\nCloses #14 -->\nmore", False),
        ("x <!-- see --help\nCloses #14 -->", False),
        ("x <!--> Closes #14", True),
        ("x <!---> Closes #14", True),
        ("An arrow <!-- here\n\nCloses #14", True),
        ("`x` <!-- note\nCloses #14", True),
    ],
)
def test_a_comment_opened_mid_line_hides_to_its_close(text, shown):
    assert counts(text, "Closes #14") is shown


def test_a_comment_opened_mid_line_hides_the_lines_it_spans():
    text = "Text <!-- a\nCloses #14\n[NEEDS DECISION] -->\nmore"
    assert prose(text) == ["Text ", "", "", "more"]


@pytest.mark.parametrize(
    ("text", "shown"),
    [
        ("Run `sdlc\nCloses #14` now", False),
        ("Run ``sdlc\n`Closes #14` ``", False),
        ("a `Closes #14", True),
        ("a ``Closes #14` b", True),
        ("a `x`` Closes #14 `", False),
    ],
)
def test_a_code_span_crosses_a_line_break(text, shown):
    assert counts(text, "Closes #14") is shown


@pytest.mark.parametrize(
    ("text", "shown"),
    [
        ("a `C:\\` Closes #14 `x`", True),
        ("a \\`Closes #14` b", True),
        ("a \\\\`Closes #14` b", False),
    ],
)
def test_backslashes_outside_and_inside_a_span(text, shown):
    assert counts(text, "Closes #14") is shown


@pytest.mark.parametrize(
    ("text", "shown"),
    [
        ("a <!-- `x --> Closes #14` b", True),
        ("Use `<!--` here\nCloses #14 -->", True),
    ],
)
def test_the_span_or_comment_that_starts_first_wins(text, shown):
    assert counts(text, "Closes #14") is shown


@pytest.mark.parametrize(
    ("text", "shown"),
    [
        ("Intro\n\n    Closes #14", False),
        ("\tCloses #14", False),
        ("  \tCloses #14", False),
        ("Intro\n    Closes #14", True),
        ("    code\n\n    Closes #14\nafter", False),
        ("    code\nCloses #14", True),
        ("# Title\n    Closes #14", False),
    ],
)
def test_indented_code_unless_it_continues_a_paragraph(text, shown):
    assert counts(text, "Closes #14") is shown


@pytest.mark.parametrize(
    ("text", "shown"),
    [
        ("> ```\n> Closes #14\n> ```", False),
        ("> a\n>\n>     Closes #14", False),
        (">```\n>Closes #14", False),
        ("   > > ~~~\n   > > Closes #14", False),
        ("> <!--\n> Closes #14\n> -->", False),
        ("> Closes #14", True),
    ],
)
def test_code_inside_a_block_quote(text, shown):
    assert counts(text, "Closes #14") is shown


@pytest.mark.parametrize(
    ("text", "shown"),
    [
        ("> ```\n> code\n\nCloses #14", True),
        ("> a\n>\n>     code\nCloses #14", True),
    ],
)
def test_a_quote_s_code_ends_with_the_quote(text, shown):
    assert counts(text, "Closes #14") is shown


@pytest.mark.parametrize(
    ("text", "shown"),
    [
        ("> <!--\n> note\n\nCloses #14", False),
        ("- <!--\n  note\n\nCloses #14", False),
        ("> <!--\n\nCloses #14 -->\n\nmore Closes #14", False),
        ("> <!--\n\nx `-->` Closes #14", False),
        ("> <!--\n\n```\n-->\n```\n\nCloses #14", False),
        ("> <!--\n\n<!-- y -->\nCloses #14", True),
        ("> <!--\n\n<!-- y\nz --> Closes #14", True),
        ("> <!--\n\nx <!-- a --> Closes #14", True),
        ("> <!--\n\n> <!-- y --> Closes #14", True),
        ("> <!-- a -->\n\nCloses #14", True),
    ],
)
def test_a_cut_off_comment_hides_to_the_next_raw_close(text, shown):
    assert counts(text, "Closes #14") is shown


@pytest.mark.parametrize(
    ("text", "shown"),
    [
        ("> Run `x\nCloses #14` now", False),
        ("> Run <!-- x\nCloses #14 -->", False),
        ("> ```\n> x\nCloses #14", True),
        ("> a\n\nRun `x\n> Closes #14`", True),
    ],
)
def test_a_lazy_line_continues_a_quote_s_paragraph_only(text, shown):
    assert counts(text, "Closes #14") is shown


@pytest.mark.parametrize(
    ("text", "shown"),
    [
        ("- a\n\n  ```\n  Closes #14\n  ```", False),
        ("- a\n\n      Closes #14", False),
        ("-      Closes #14", False),
        ("1. a\n\n    Closes #14", True),
        ("10) a\n\n        Closes #14", False),
        ("- a\n\n  > ```\n  > Closes #14", False),
        ("> - a\n>\n>       Closes #14", False),
        ("- a\n\n  ```\nCloses #14", True),
        ("- a\n\n  b\n\nCloses #14", True),
        ("-\n  Closes #14", True),
        ("- a\n  - b\n\n        Closes #14", False),
    ],
)
def test_code_inside_a_list_item(text, shown):
    assert counts(text, "Closes #14") is shown


@pytest.mark.parametrize(
    ("text", "shown"),
    [
        ("- Uses `x\nCloses #14` here", False),
        ("- ```\n  x\nCloses #14", True),
        ("- a\n\n      x\nCloses #14", True),
    ],
)
def test_a_lazy_line_continues_an_item_s_paragraph_only(text, shown):
    assert counts(text, "Closes #14") is shown


@pytest.mark.parametrize("text", ["- **Files:** `a.py`,\n`b.py`", "- **Files:** `a.py`,\n  `b.py`"])
def test_a_files_entry_s_next_line_stays_in_the_item(text):
    from sdlc import markdown

    assert [number for number, _ in markdown.source_lines(text)] == [1, 2]
    assert "`b.py`" in markdown.source_lines(text)[1][1]


@pytest.mark.parametrize(
    ("text", "shown"),
    [
        ("Intro `x\n2. Closes #14` y", False),
        ("Intro `x\n-\nCloses #14` y", True),
        ("Intro `x\n- Closes #14` y", True),
        ("Intro `x\n1. Closes #14` y", True),
        ("Intro `x\n> Closes #14` y", True),
        ("Intro `x\n```\nCloses #14` y", False),
        ("Intro `x\n<!--\nCloses #14` y", False),
    ],
)
def test_what_may_interrupt_a_paragraph(text, shown):
    assert counts(text, "Closes #14") is shown


@pytest.mark.parametrize(
    ("text", "shown"),
    [
        ("Intro `x\n* * *\nCloses #14` y", True),
        ("- - -\n\n    Closes #14", False),
        ("* * *\n  Closes #14", True),
    ],
)
def test_a_thematic_break_is_not_a_list_item(text, shown):
    assert counts(text, "Closes #14") is shown


@pytest.mark.parametrize(
    ("text", "shown"),
    [
        ("Uses `a\n## Decisions\nCloses #14` one", True),
        ("Uses `a\n***\nCloses #14` b", True),
        ("Uses `a\n===\nCloses #14` b", True),
        ("Uses `a\n---\nCloses #14` b", True),
        ("| a `x |\n| - |\n| Closes #14` |", True),
        ("# `Closes #14", True),
        ("## `x`Closes #14`", True),
    ],
)
def test_one_line_blocks_end_a_paragraph(text, shown):
    assert counts(text, "Closes #14") is shown


@pytest.mark.parametrize(
    ("text", "shown"),
    [
        ("<!-->\n\nCloses #14\n\n<!-- x -->", True),
        ("<!--->\n\nCloses #14\n\n<!-- x -->", True),
        ("<!-- note `-->`\n\nCloses #14", True),
        ("<!-- a --> b\nCloses #14", True),
        ("<!--\nCloses #14", False),
    ],
)
def test_a_comment_block_can_end_on_its_first_line(text, shown):
    assert counts(text, "Closes #14") is shown


@pytest.mark.parametrize(
    "text",
    [
        "",
        "\n",
        ">",
        "> > >\n>\n> >",
        "- > " * 50 + "x",
        "> - " * 50 + "```",
        "<!--",
        "`",
        "``````",
        "`" * 1000,
        "\t\t\t",
        "\r",
        "\r\n\r\n",
        "1.",
        "-",
        "|",
        "    ",
        "~~~",
        "<!-->",
    ],
)
def test_the_reader_never_raises(text):
    from sdlc import markdown

    assert isinstance(markdown.source_lines(text), list)
    assert isinstance(markdown.prose_lines(text), list)


# Found by the code review of #67, each checked against GitHub's renderer.


@pytest.mark.parametrize(
    ("text", "shown"),
    [
        ("```\nx\n``` \nCloses #14\n```", False),
        ("Run `x\n \nCloses #14` now", False),
        ("- Closes #14", True),
    ],
)
def test_only_spaces_and_tabs_are_whitespace(text, shown):
    assert counts(text, "Closes #14") is shown


@pytest.mark.parametrize(
    ("text", "shown"),
    [
        ("`a ## h Closes #14`", False),
        ("`a\x0c## h\x0cCloses #14`", False),
        ("Run `x\r\nCloses #14` now", False),
        ("Run `x\rCloses #14` now", False),
    ],
)
def test_lines_break_only_at_cr_and_lf(text, shown):
    assert counts(text, "Closes #14") is shown


def test_line_numbers_count_only_cr_and_lf():
    from sdlc import markdown

    assert [number for number, _ in markdown.prose_lines("a\x0cb\nc\r\nd\re\n")] == [1, 2, 3, 4]


@pytest.mark.parametrize(
    ("text", "shown"),
    [
        ("See <https://x.y/`a> Closes #14 `z` here", True),
        ("x <https://x\u00a0`y> Closes #14 `z`", True),
        ('x <a title="`"> Closes #14 `y`', True),
        ('x <a\nb="`"> Closes #14 `', True),
        ('x <a b\x0cc="`"> Closes #14 `', True),
        ('x <a b\u00a0c="`"> Closes #14 `', False),
        ("Mail <a`b@x.y> Closes #14 `z`", True),
        ("x </a `> Closes #14 `", False),
        ("x <? ` ?> Closes #14 `y`", True),
        ("x <!DOCTYPE ` > Closes #14 `y`", True),
        ("x <!A ` > Closes #14 `y`", True),
        ("x <!A> ` Closes #14 `y`", False),
        ("x <!a ` > Closes #14 `y`", False),
        ("x <![CDATA[ ` ]]> Closes #14 `y`", True),
        ("`<https://x.y/` Closes #14 `>`", True),
    ],
)
def test_an_autolink_or_html_tag_comes_before_a_code_span(text, shown):
    assert counts(text, "Closes #14") is shown


@pytest.mark.parametrize(
    ("text", "shown"),
    [
        ("a | b\n|-|\nRun `x\nCloses #14` now", False),
        ("a | b\n|-|-|\nRun `x\nCloses #14` now", True),
        ("| a | b |\n| - | - |\n| `x | y |\n| Closes #14` | z |", True),
        ("> | a | b |\n> |---|---|\n> | `x | y |\n> | Closes #14` | z |", True),
        ("- | a | b |\n  |---|---|\n  | `x | y |\n  | Closes #14` | z |", True),
    ],
)
def test_a_table_needs_as_many_cells_as_its_header(text, shown):
    assert counts(text, "Closes #14") is shown


@pytest.mark.parametrize(
    ("text", "shown"),
    [
        ("-\n\n    Closes #14", False),
        ("-\n\n  Closes #14", True),
        ("-\n  a\n\n      Closes #14", False),
        ("-\n  a\n\n  Closes #14", True),
        ("- a\n  -\n\n      Closes #14", False),
    ],
)
def test_an_empty_item_ends_at_a_blank_line(text, shown):
    assert counts(text, "Closes #14") is shown


@pytest.mark.parametrize(
    "make",
    [
        lambda n: "".join("`" * k + "x" for k in range(1, n // 100)),
        lambda n: "a " + "<!-- " * n,
        lambda n: "a " + "<? " * n,
        lambda n: "a " + "<!A " * n,
        lambda n: "a " + "<![CDATA[ " * n,
        lambda n: "`a`\n" * n,
        lambda n: "> `a\n" * n,
    ],
)
def test_the_reader_takes_linear_time(make):
    """Four times the text takes well under sixteen times as long, as it would if the reader were quadratic."""
    import time

    from sdlc import markdown

    def took(n: int) -> float:
        text = make(n)
        best = float("inf")
        for _ in range(2):
            start = time.perf_counter()
            markdown.prose_lines(text)
            best = min(best, time.perf_counter() - start)
        return best

    small, large = took(20_000), took(80_000)
    assert large < 8 * small + 0.05
