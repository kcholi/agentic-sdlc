# Summary: ship marks the PR ready after a failed push

Issue #56. As of 2026-11-24.

## What was built

Batch 1, and two commits of review fixes:

- When its push fails, `sdlc ship` removes its own unpushed commit, puts the ticket back at `review`, exits 1 and leaves the PR alone. Once the cause is fixed, `ship` passes when run again.
- If git reports a failure but the remote has the commit, `ship` says so and goes on.
- It never removes a commit that isn't its own: with another commit on top, or the checkout on another branch, it stays at `done` and names the steps to finish by hand.
- The ship skill says what to do, and which push failures stop autopilot.

## What changed from the design

- Design 2: the remote's tip is listed first and compared with, over `FETCH_HEAD`, which another fetch may rewrite. A remote without the branch is known not to have the commit. A fetch runs only when the tip isn't local.
- Design 3: `update-ref` names the ticket's branch, not `HEAD`. The undo is refused when the checkout is on another branch. A commit that is already removed counts as undone.
- Messages: the failure shows the hook's stdout with git's stderr, cut to its last part. One reason is added.
- Files: `sdlc/build.py` changes too: `_git` replaces bytes that aren't UTF-8.

No R changes.

## Flags

- Marked breaking: `sdlc ship` now exits 1 on a failed push, and `skills/ship` changed.
- The design was accepted by autopilot. Its review had 4 majors and 3 nits, all fixed. No blocker or major was declined.
- `9342fc4`, the fixes for the re-review, had no agent review of its own.
- Declined in the code review:
  - A commit hook that adds other files to ship's commit: after the undo they are left uncommitted, and the next `ship` refuses and names them. They were never reviewed, so that is the right stop. Recoverable.
  - Eight parameters, a restore step like the one for a failed commit, and repeated test setup: style.
- Declined in the re-review:
  - A push refspec or `push.default` that sends the branch to another ref: `ship` looks only at `refs/heads/<branch>`, as the design says. If such a push lands but reports a failure, the commit is undone and the next push is rejected.
  - `rev-parse` taking over 5 seconds reads as a switched checkout, so the undo is refused. No commit is lost, and the message names the steps.
  - The branch check and `update-ref` aren't atomic. `update-ref` itself is compare-and-swap on the ticket's branch.

## Evidence

Run on `9342fc4`, before the summary was added.

```
$ prek run --all-files --hook-stage pre-commit
(no output)
$ prek run --all-files --hook-stage pre-push
sdlc pre-push............................................................Passed
uv run ruff check........................................................Passed
uv run ruff format --check...............................................Passed
uv run pytest -q.........................................................Passed
$ uv run pytest -q | tail -1
845 passed, 3 skipped in 44.03s
```
