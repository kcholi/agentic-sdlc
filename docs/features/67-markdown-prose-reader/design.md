# Move the markdown prose reader into a public module, and read the CommonMark forms it misses

Issue #67, tier 2.

## Why and what

See #67. Today `sdlc/accept.py` holds the reader that finds a document's prose, as `source_lines` and the private `_prose_lines`. `sdlc/prcheck.py` calls `accept._prose_lines`, and `sdlc/autopilot.py` calls `accept.source_lines`. The reader goes line by line and knows only top-level fences, comment blocks that start a line, and code spans closed on the same line. So it reads several forms differently from GitHub, and each one gives a false pass. A `Closes #N`, a `[NEEDS DECISION]` or a `Reviewer:` line that GitHub shows as code, or hides as a comment, still counts. The reverse also happens: prose that the reader takes for code, or for a comment, is hidden from it.

The outcome: one public, protected module, `sdlc/markdown.py`, that the three callers read prose through. It reads these forms the way GitHub renders them.

Non-goals:

- `cli.py`'s calls to `accept._head`, `accept._commit`, `build._git` and `commits._git`. They are #76 (D3).
- Markdown the reader still doesn't model in full: a table's cells, HTML blocks other than comments, link reference definitions, entities. These read as prose, as they do today. Tables, headings and thematic breaks are modelled only so far as they end a paragraph (R10).
- What each caller looks for doesn't change: the marker, the `## Review` heading and `Reviewer:` line, the closing keyword pattern, the `**Files:**` entries. Only what counts as prose changes.

## Design

### Interface

```python
# sdlc/markdown.py: Markdown as GitHub shows it, read with the standard library only.


def source_lines(text: str) -> list[tuple[int, str]]:
    """Each line outside code blocks and HTML comment blocks, numbered from 1. The text is as
    written, including any `>` or list marker, with code spans kept and HTML comments removed."""


def prose_lines(text: str) -> list[tuple[int, str]]:
    """The same lines with their code spans removed as well."""
```

A line inside a code block or an HTML comment block is left out. A line with only part of it hidden keeps the rest, which may be empty.

`sdlc/accept.py` loses `source_lines`, `_prose_lines`, `_opens_fence`, `_closes_fence`, `_without_code` and their regexes. `open_decisions` and `has_review` keep their signatures and read through `markdown.prose_lines`. `MARKER`, `REVIEW_HEADING` and `REVIEWER_LINE` stay in `accept`. `prcheck.closes` reads `markdown.prose_lines`. `autopilot.files` takes its visible view from `markdown.source_lines`. Nothing in `accept` re-exports the old names, because nothing else calls them.

`.claude/sdlc.yaml` adds `sdlc/markdown.py` to `protected_paths` (D6).

### How the reader works

It makes two passes over the text, and the builder decides how to write them:

- **Blocks, line by line.** A stack of open containers: block quotes, and list items with their content column. Under them, one open leaf: a paragraph, a fenced code block (its character and length), an indented code block, an HTML comment block, or a one-line block. A one-line block is an ATX heading, a thematic break, a setext underline or a table row. Each line is matched against the open containers first. A non-blank line that matches fewer of them can still continue an open paragraph, lazily, but never a code block. Its rest is then read as CommonMark reads it at that column. A tab counts to the next stop of 4.
- **Inline, per paragraph.** Code spans and HTML comments are found over a paragraph's lines taken together. A one-line block is a unit of its own. The construct that starts first wins. What is hidden is then mapped back to each line (D2).

### How it fails

The reader never raises (R12). Unclosed constructs fall back as CommonMark says:

- An unclosed fence runs to the end of its container.
- A comment block cut off before its `-->` hides the rest of the text, up to a later raw `-->` (R14).
- An unmatched backtick run is literal text.
- An unclosed inline `<!--` is literal text.

Misreading prose as code can't be ruled out, and it would hide a marker from `sdlc accept`. Three things limit that:

- `autopilot.refusals` still searches the raw text for the marker, unchanged.
- An author's own acceptance is made after reading the document.
- Before the code is written, every reading example here is checked against GitHub's own renderer (Plan).

## Decisions

- **D1.** The reader is hand-written with the standard library, not a Markdown library such as markdown-it-py. The helper uses only the standard library so that the plugin's hooks run with no install step (README).
- **D2.** Code spans and comments are read per paragraph, not per line. CommonMark lets both cross a line break, but only within one paragraph, and a reader that sees one line at a time can't find them. Because of this, whatever ends a paragraph has to be modelled too (R10). Otherwise a span would run across a heading and hide text.
- **D3.** #67 keeps to the prose reader, and the other cross-module private calls in `cli.py` are #76. The author decided this when the design was drafted. The issue's "no module calls a private helper of another" is read as being about the reader's callers.
- **D4 (autopilot).** Each line's text stays as written, with its `>` and list markers, rather than being cut to the container's content. The callers match whole lines: `## ` at the start, and `**Files:**` with its indent. pr-check also finds `> Closes #14` today. Cutting the markers would change all three readers beyond this issue.
- **D5 (autopilot).** Markdown the reader doesn't model reads as prose, not as hidden text. That is how it reads today, and it keeps this change to the forms the issue names, plus the paragraph ends that D2 needs.
- **D6 (autopilot).** `sdlc/markdown.py` joins the protected paths. The alternative is to leave it out because the callers are protected. But the reader now decides what `sdlc accept` and autopilot see, so a ticket that touches only the reader could otherwise be tier 1 and accepted by autopilot. That ticket could weaken the gate's own checks.
- **D7.** A cut-off comment block hides up to a later comment's `-->` (R14), rather than ending with its container or modelling every kind of HTML block. The author decided this during the build, when GitHub's renderer showed that R6 as first written was wrong. GitHub's sanitizer hides past the container. Modelling every kind of HTML block would add rules that the non-goals leave out. Where the two readings differ, the reader hides more, which fails pr-check closed.

## Behaviour

Each example is a document. "Hidden" means the line, or the named part of it, isn't in `prose_lines`. "Counts" means it is.

- **R1.** `source_lines` and `prose_lines` behave as stated under Interface. Example: in ``Use `a.py` <!-- note --> here``, `source_lines` gives ``Use `a.py`  here`` and `prose_lines` gives `Use   here`.
- **R2.** Today's readings hold:
  - a fence closes only on its own character, at least as long as the one that opened it;
  - a backtick fence's info string holds no backtick;
  - a fence is indented at most 3 spaces;
  - a comment block that opens with `<!--` at the start of a line, indented at most 3 spaces, with no `-->` on that line, runs to the next line that holds `-->`; text after the `-->` counts;
  - a `<!--` inside a code span opens nothing.
- **R3.** An inline HTML comment is `<!-->`, `<!--->`, or `<!--` up to the next `-->`. One opened mid-line and closed on a later line of the same paragraph hides everything between the two.
  - `Text <!-- a\nCloses #14 -->\nmore`: `Closes #14` is hidden.
  - `x <!-- see --help\nCloses #14 -->`: hidden. The `--` inside is allowed.
  - `x <!--> Closes #14`: counts. The comment is `<!-->` alone.
  - If the paragraph ends first, the `<!--` is text. In `An arrow <!-- here\n\n[NEEDS DECISION]`, line 3 counts.
  - A `<!--` after other text on its line opens no comment block. It is inline. In `` `x` <!-- note\n[NEEDS DECISION] `` line 2 counts, where today it is hidden.
- **R4.** A backtick run opens a code span that the next run of the same length closes, within the same paragraph and across line breaks.
  - ``Run `sdlc\nCloses #14` now``: `Closes #14` is hidden.
  - A run with no closer of its length in the paragraph is literal, so in ``a `Closes #14`` the keyword counts.
  - Outside a span, a backslash-escaped backtick opens nothing. Inside a span, a backslash escapes nothing. In ``a `C:\` Closes #14 `x` `` the span closes after the backslash, and the keyword counts.
  - Of a span and a comment, the one that starts first wins. In ``a <!-- `x --> Closes #14` b`` the comment is first and the keyword counts. In ``Use `<!--` here\nCloses #14 -->`` the span is first and the keyword counts.
- **R5.** A line indented 4 or more columns past its container's content, which doesn't continue a paragraph, opens an indented code block. That line is hidden, and so is each following line that is blank or indented as far. `Intro\n\n    Closes #14`: hidden. `\tCloses #14`: hidden. `Intro\n    Closes #14`: counts, because it continues the paragraph.
- **R6.** In a block quote, each line's `>` markers (up to 3 spaces before, one optional space after) are matched first. Fences, indented code, comment blocks and paragraphs are read against what follows them.
  - `> ```\n> Closes #14\n> ````: hidden. `>     Closes #14` after a blank `>` line: hidden.
  - A code block inside a quote ends when the quote does. In `> ```\n> code\n\nCloses #14`, line 4 counts. A comment block that the quote cuts off doesn't end like this: see R14.
  - A line without `>` continues an open paragraph in the quote, so a span or comment can cross it. ``> Run `x\nCloses #14` now``: hidden. It never continues a code block. In `> ```\n> x\nCloses #14`, line 3 counts.
- **R7.** A list item starts with a bullet (`-`, `+`, `*`) or with 1 to 9 digits and `.` or `)`. Then come 1 to 4 spaces, or the end of the line. The content column is after those spaces. When 5 or more spaces follow the marker, it is one column past the marker, and the rest of the line is indented code. A following line that is blank, or indented at least to the content column, belongs to the item and is read against that column. A non-blank line that is indented less continues an open paragraph in the item, lazily, but never a code block. Items and quotes nest.
  - `- a\n\n  ```\n  Closes #14\n  ````: hidden.
  - `- a\n\n      Closes #14`: hidden. The line is 4 columns past the content column, 2.
  - `-      Closes #14`: hidden, as indented code in the item.
  - `1. a\n\n    Closes #14`: counts. The line is 1 column past the content column, 3, so it is a paragraph in the item.
  - ``- Uses `x\nCloses #14` here``: hidden. Line 2 is lazy, so the span crosses it.
  - ``- **Files:** `a.py`,\n`b.py` `` and ``- **Files:** `a.py`,\n  `b.py` ``: both lines are prose.
  - `- a\n\n  > ```\n  > Closes #14`: hidden.
  - Only a bullet item, or an ordered item that starts at 1, and only one with content, can interrupt a paragraph. ``Intro `x\n2. Closes #14` y``: hidden, as one paragraph.
  - `* * *` and `- - -` are thematic breaks, not items.
- **R8.** `accept.open_decisions` and `accept.has_review` read through `markdown.prose_lines`, and so does `prcheck.closes`. `autopilot.files` takes its visible view from `markdown.source_lines`. `accept` no longer defines `source_lines` or `_prose_lines`. Neither `prcheck.py` nor `autopilot.py` names a private attribute of `accept`.
- **R9.** For each caller, the forms in R3 to R7, R10, R11 and R14 change the result:
  - a `[NEEDS DECISION]` that is hidden no longer refuses `sdlc accept`, and one that counts still does;
  - a `## Review` section whose `Reviewer:` line is hidden doesn't count as a review;
  - a closing line that is hidden fails `sdlc pr-check`;
  - a batch whose only `**Files:**` entry is in an indented code block is refused by `sdlc accept design --auto`.
- **R10.** Each of these lines ends an open paragraph and is read inline on its own: an ATX heading, a thematic break (`***`, `---`, `___`), a setext underline (`===` or `---` under a paragraph), and a table row. A table row is the header and delimiter rows, and each line after them up to a blank line or another block. A span or comment can't cross such a line.
  - ``Uses `a\n## Decisions\n[NEEDS DECISION] pick` one``: line 3 counts.
  - ``Uses `a\n***\nCloses #14` b``: line 3 counts.
  - ``Uses `a\n===\nCloses #14` b``: line 3 counts.
  - ``| a `x |\n| - |\n| Closes #14` |``: line 3 counts.
- **R11.** A comment block ends on the first line, the opening line included, whose text from the `<!--` onward holds `-->`. Code spans are ignored inside it. The lines after it are read as usual. `<!-->\n\n[NEEDS DECISION]\n\n<!-- x -->`: line 3 counts. ``<!-- note `-->`\n\n[NEEDS DECISION]``: line 3 counts. Both are hidden today.
- **R12.** The reader returns a list for any text and never raises. Examples: an empty text; only `>` markers; a list and quote nested 50 deep; a lone `<!--`; only backticks; only tabs; a lone `\r`.
- **R13.** `.claude/sdlc.yaml` lists `sdlc/markdown.py` in `protected_paths`.
- **R14.** A comment block that its container, or the end of the text, cuts off before its `-->` leaves a raw `<!--` in GitHub's output, and GitHub's HTML sanitizer hides everything after it. So the reader hides every later line, in any container, up to the first later `-->` that GitHub passes through raw: one in a comment block, or one that closes an inline comment. Text after that `-->` counts. A `-->` in prose or in a code span is escaped, and ends nothing. A `-->` in another kind of raw HTML, such as `<div>-->`, isn't modelled, so there the reader hides more than GitHub does (D7).
  - `> <!--\n> note\n\nCloses #14`: hidden. So is `- <!--\n  note\n\nCloses #14`.
  - `> <!--\n\nCloses #14 -->\n\nmore`: all hidden.
  - `> <!--\n\nCloses #14\n\n<!-- y -->\nshown`: `Closes #14` hidden, `shown` counts.
  - `> <!--\n\nCloses #14 <!-- a --> shown`: `shown` counts. In `` > <!--\n\nCloses #14 `<!-- a -->` gone `` nothing counts.

## Plan

Before the code of batch 2, the builder renders the reading examples in R2 to R7, R10, R11 and R14 once with GitHub's renderer: `gh api markdown -f mode=gfm -f text=...`. The tests' expected values must match what GitHub shows. If GitHub reads an example differently from the R, that departure changes an R: the build stops, and the design goes back to the author. The tests themselves run offline.

### Batch 1: move the reader into `sdlc/markdown.py`, and protect it

- **Mark:** red-first
- **Files:** `sdlc/markdown.py`, `sdlc/accept.py`, `sdlc/autopilot.py`, `sdlc/prcheck.py`, `.claude/sdlc.yaml`, `tests/test_markdown.py`
- **Tests:**
  - `tests/test_markdown.py::test_the_callers_read_through_markdown` (R8)
  - `tests/test_markdown.py::test_todays_readings_hold` (R2), with only the examples that today's code already reads this way
  - `tests/test_markdown.py::test_the_reader_is_a_protected_path` (R13)
  - `tests/test_accept.py` and `tests/test_pr_check.py` as they stand, unchanged (R2)

### Batch 2: read the forms that are missed today

- **Mark:** red-first
- **Files:** `sdlc/markdown.py`, `tests/test_markdown.py`, `tests/test_accept.py`, `tests/test_pr_check.py`, `tests/test_autopilot.py`
- **Tests:**
  - `tests/test_markdown.py::test_source_lines_keep_code_spans_and_drop_comments` (R1)
  - `tests/test_markdown.py::test_a_comment_opened_mid_line_hides_to_its_close` (R3)
  - `tests/test_markdown.py::test_a_code_span_crosses_a_line_break` (R4)
  - `tests/test_markdown.py::test_backslashes_outside_and_inside_a_span` (R4)
  - `tests/test_markdown.py::test_the_span_or_comment_that_starts_first_wins` (R4)
  - `tests/test_markdown.py::test_indented_code_unless_it_continues_a_paragraph` (R5)
  - `tests/test_markdown.py::test_code_inside_a_block_quote` (R6)
  - `tests/test_markdown.py::test_a_quote_s_code_ends_with_the_quote` (R6)
  - `tests/test_markdown.py::test_a_lazy_line_continues_a_quote_s_paragraph_only` (R6)
  - `tests/test_markdown.py::test_code_inside_a_list_item` (R7)
  - `tests/test_markdown.py::test_a_lazy_line_continues_an_item_s_paragraph_only` (R7)
  - `tests/test_markdown.py::test_a_files_entry_s_next_line_stays_in_the_item` (R7)
  - `tests/test_markdown.py::test_a_cut_off_comment_hides_to_the_next_raw_close` (R14)
  - `tests/test_markdown.py::test_what_may_interrupt_a_paragraph` (R7)
  - `tests/test_markdown.py::test_a_thematic_break_is_not_a_list_item` (R7)
  - `tests/test_markdown.py::test_one_line_blocks_end_a_paragraph` (R10)
  - `tests/test_markdown.py::test_a_comment_block_can_end_on_its_first_line` (R11)
  - `tests/test_markdown.py::test_the_reader_never_raises` (R12)
  - `tests/test_accept.py::test_markers_and_review_lines_in_code_blocks_are_hidden` (R9)
  - `tests/test_pr_check.py::test_a_closing_line_in_each_hidden_form_does_not_count` (R9)
  - `tests/test_autopilot.py::test_auto_accept_refuses_what_only_hidden_text_satisfies`, with an indented-code case added (R9)

## Review

Reviewer: 10 findings (0 blockers, 6 majors, 4 nits), 2026-11-28
