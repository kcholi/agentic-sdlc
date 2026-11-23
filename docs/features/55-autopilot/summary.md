# Summary: Autopilot: run a ticket from triage to a ready PR

Issue #55. As of 2026-11-23.

## What was built

- **Batch 1:** `autopilot` and `scores` in `status.yaml`, `sdlc start --scores --autopilot`, `sdlc retier --scores`, `sdlc autopilot on|off`, and the mode in `sdlc next` and the session summary.
- **Batch 2:** `sdlc accept design --auto`, refused for risky or uncertain work, and `next` and `ship` sending a design back to the author when its scores become risky.
- **Batch 3:** the stage skills' autopilot rules and stops, the author-only `/sdlc:autopilot` skill, and the docs.
- **Review fixes:** the whole design is searched for protected paths; lowering a score needs `--lower`; a failed acceptance commit puts `status.yaml` back.

## What changed from the design

The design was edited and accepted again by the author after the review. From the commits:

- R4: lowering a score, or recording scores that are all below 3 where there are none, needs `--lower`. Otherwise autopilot could clear its own pause. Recording a 3 doesn't need it.
- R7, R10: the whole document is searched for protected paths, not the Files entries. The re-review found ways to hide a path from the reader. Two red-test cases moved from accepted to refused.
- R7: a Files entry in a comment or a fence counts. Two red-test cases changed. The last fix reads the files both with and without hidden text.
- A path with a `..` part, or an open-decision marker, anywhere in the design refuses an automatic acceptance. An interim refusal for open fences and empty comments was replaced by reading the files twice.
- R18, new: an acceptance whose commit fails puts `status.yaml` back; an interrupt after the commit keeps the acceptance.
- A too-long line in the red tests' helper was wrapped, with the same value.

## Flags

- **Breaking:** triage asks how to run, the stage skills follow the mode, and `retier` needs `--lower` to lower a score. Batch 3's commit and two fix commits are marked.
- **Status format:** two new keys. An older plugin drops them, which turns the mode off.
- **Rounds:** five code-review rounds ran, against the usual two, because each found gaps in the path check. The last commit (`fix(autopilot): read the files both with and without hidden text`) had no independent review: only the session that wrote it and the tests checked it.
- **Declined findings:**
  - `accept` and `autopilot` import each other, through a function-level import. It works, and a new module isn't in the design.
  - `sdlc ship` and `sdlc review` also save `status.yaml` before a commit that may fail. This was there before; it should be its own issue.
  - Triage's tier rules match protected paths by exact case and without following symlinks. Also from before.
  - Ordinary relative links with `../` pause autopilot. D4: uncertain work goes to the author, at the cost of one question.
  - A bare `..` with no slash after it isn't found by the `..` rule.
  - A `#` comment line in a code fence can end a batch, which can refuse a readable design. An indented one inside a Files entry can drop a later path from the symlink and folder checks; a literal protected path is still found.
  - The search recomputes the text for each pattern. Designs are small.
  - The review-recorded test cases with a hidden batch are partly refused for stray text first.
- **Bypasses:** none.

## Evidence

```text
sdlc pre-push............................................................Passed
uv run ruff check........................................................Passed
uv run ruff format --check...............................................Passed
uv run pytest -q.........................................................Passed
```

The full test run on the final code: 816 passed, 3 skipped.
