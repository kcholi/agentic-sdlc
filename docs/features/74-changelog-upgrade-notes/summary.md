# Summary: Keep a changelog with upgrade notes for each release

Issue #74. As of 2026-12-05.

## What was built

- **Batch 1:** `CHANGELOG.md` with a section for each of 0.6.0 to 0.9.0, each with `### Changed` and an `### Upgrade` note. `tests/test_changelog.py` checks the notes. It fails when the newest section isn't the version in `plugin.json`, when sections are out of order, and when a release has no real upgrade note. A new **Changelog** paragraph in `docs/design.md` says who writes an entry and when. The README's **Update** section points at the changelog.
- **Code review fixes:**
  - Each upgrade note from 0.7.0 on, and the README, says to rewrite the CI ticket check with `sdlc ci-workflow > .github/workflows/sdlc-ticket.yml`, because it pins the plugin like the hook `rev` does.
  - `CLAUDE.md` states the `Unreleased` rule, so every session sees it.
  - The test's reader skips headings inside fenced code, following CommonMark's fence rules.
  - The 0.7.0 notes gain #80's autopilot re-score change.

## What changed from the design

- `CLAUDE.md`, which isn't in the design's files, carries the `Unreleased` rule, so every session sees it. Raised by the code review.
- `docs/design.md`'s paragraph is headed **Changelog**, as the design names it.
- R1, R3: `test_a_section_newer_than_the_version_fails` and `test_a_placeholder_upgrade_note_fails` test the test file's own checkers on made-up changelogs. They passed before `CHANGELOG.md` existed, so they were left out of the red run. The four tests that read the real file failed red.
- `tests/test_changelog.py`: `ruff format` joined one red assertion onto a single line, and a helper uses `itertools.pairwise` to satisfy ruff's B905. No assertion changed.
- Beyond the design: each release's upgrade note also covers rewriting the CI ticket check, and the test reads fenced code blocks. Both came from the code review.

## Flags

- **Accepted by autopilot:** the design was accepted with `by: autopilot`.
- **No breaking change:** no skill, hook, template or setting changed, and the plugin's version is unchanged.
- **Declined review findings:**
  - *The init skill and the CI workflow header give the old CI advice* (pre-existing). `skills/init/SKILL.md:114` and the header of `templates/ticket-check.yml` still say "delete the file and run `sdlc ci-workflow` again", and the command only prints. Both paths are breaking paths and outside this ticket's design. Worth a ticket of its own.
  - *A fence inside a list item* (pre-existing). A fence left open inside a list item runs to the end of the file in the test's reader, where GitHub ends it with the item. The limit is written in the reader's docstring rather than handled, because no note has such a fence.
- **The third code-review round** of the fix diff found one important bug, in the test's own fence reader: a fenced upgrade note could lose lines. It was fixed by marking fence delimiters explicitly, with tests for it. It was treated as a major in a test helper, not a blocker, so there was no fourth round.
- **The design's review** declined no blockers or majors.

## Evidence

```
$ prek run --all-files --hook-stage pre-commit; prek run --all-files --hook-stage pre-push
sdlc pre-push............................................................Passed
uv run ruff check........................................................Passed
uv run ruff format --check...............................................Passed
uv run pytest -q.........................................................Passed

$ uv run pytest -q
1269 passed, 3 skipped in 71.83s (0:01:11)
```
