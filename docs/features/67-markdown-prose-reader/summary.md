# Summary: Move the markdown prose reader into a public module, and read the CommonMark forms it misses

Issue #67. As of 2026-11-29.

## What was built

- **Batch 1, the move.** The reader is now the public, protected `sdlc/markdown.py`, with `source_lines` and `prose_lines`. `accept`, `autopilot` and `prcheck` read prose through it. `prcheck` no longer calls `accept._prose_lines`. Behaviour didn't change.
- **Batch 2, GitHub's reading.** The reader goes through the blocks line by line: block quotes and list items, with lazy lines; fenced and indented code; comment blocks, including one that ends on its first line; and the one-line blocks that end a paragraph (headings, thematic breaks, setext underlines, table rows). It reads code spans and comments across each paragraph's lines. A comment block cut off before its `-->` hides the rest, up to the next raw `-->`, as GitHub's sanitizer does.
- **Review fixes.**
  - Only spaces and tabs count as whitespace.
  - Lines break only at CR, LF and CR LF, through a new `markdown.lines`, which autopilot's raw read uses too.
  - Autolinks and raw HTML come before code spans.
  - A table's delimiter row needs as many cells as its header, including inside a container.
  - A list item can begin with at most one blank line.
  - The reader takes linear time.

Before the code was written, every reading example in the tests (125 in the end) was rendered with GitHub's own renderer (`gh api markdown`), and the tests' expected values match it.

## What changed from the design

From the `Departure:` lines in the commits:

- **R6 and R14 (D7):** GitHub's sanitizer hides past the container after a comment block that the container cuts off. So R6 no longer ends that block with its container, and the new R14 says what it hides. The author chose this during the build.
- **Four tests passed before the code:** `test_one_line_blocks_end_a_paragraph`, `test_a_quote_s_code_ends_with_the_quote`, `test_a_files_entry_s_next_line_stays_in_the_item` and `test_the_reader_never_raises`. A line-by-line reader can't fail them. On the author's word they guard the new reader rather than prove new behaviour.
- **R7:** the Files-entry example is tested through `source_lines`, in a test of its own, because `prose_lines` drops the code spans it holds.
- **R4:** an autolink or a raw HTML tag, like a comment, wins over a code span that starts inside it. This keeps D5: Markdown the reader doesn't model still reads as prose.
- **Interface:** it gains `markdown.lines(text)`, so that autopilot's raw and visible reads of a design split the text at the same places.

## Flags

- **The author accepted the design**, three times in all. The design names the protected paths `sdlc/accept.py` and `sdlc/autopilot.py`, so autopilot refused it. The second acceptance was for a whitespace-only change that ruff's formatter needed. The third was for R6 and R14, after the build.
- **`sdlc/markdown.py` joins `protected_paths`** in `.claude/sdlc.yaml` (D6).
- **#76 holds the out-of-scope part:** the remaining cross-module private calls in `cli.py` (D3).
- **One review finding was only partly taken:** the second code review proposed rejecting ASCII control characters in an autolink. GitHub's renderer shows that such text still reads as prose there, so the reader keeps accepting them.
- **The design review declined nothing**, and there were no bypasses.
- **Known gaps, by design (D5, D7):** a table's cells, HTML blocks other than comments, GFM's bare-URL autolinks, and a `-->` in raw HTML other than a comment are not modelled.

## Evidence

On the final commit, `prek run --all-files --hook-stage pre-commit` runs no hooks in this repo, and exits 0. `prek run --all-files --hook-stage pre-push`:

```
sdlc pre-push............................................................Passed
uv run ruff check........................................................Passed
uv run ruff format --check...............................................Passed
uv run pytest -q.........................................................Passed
```

`uv run pytest -q`: `1119 passed, 3 skipped in 54.83s`.

Reviews of the diff:

- `/code-review high` found 9 findings, and all were fixed.
- The re-review of the fixes found 8. Seven were fixed, and one was partly taken, as above.
- `/security-review` found no findings.
