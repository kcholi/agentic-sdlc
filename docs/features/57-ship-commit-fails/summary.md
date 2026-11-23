# Summary: ship leaves the ticket at done when its commit fails

Issue #57. As of 2026-11-24.

## What was built

Batch 1:

- `sdlc ship` puts `status.yaml` back and unstages its two files when its commit fails or is interrupted. Once the cause is fixed, `ship` passes when run again.
- Two fixes from the code review: the undo is skipped only when `HEAD` moved **and** `status.yaml` has no uncommitted change.

## What changed from the design

- D2 took a moved `HEAD` to mean that ship's commit was made. A hook or another session can move it while the commit fails, so ship also checks that `status.yaml` has no uncommitted change. No R changes. (The `Departure:` line in `51c3176` describes only the file check; `e69a601` then kept the `HEAD` check beside it.)

## Flags

- The design was accepted by autopilot. Its review had one nit, which was fixed.
- `e69a601`, the fix for the re-review's finding, had no agent review of its own. It has a test that was seen to fail first.
- Declined review findings:
  - When the commit is made but git exits non-zero, or ship is interrupted after it, the ticket stays at `done` unpushed, and the PR must be pushed and marked ready by hand. R6 states this for interruptions, and it was so before.
  - A foreign commit that itself sweeps in the `done` file is taken for ship's own. The `done` is then committed, so putting the file back would contradict `HEAD`.
  - If the commit was made and `status.yaml` is then changed by a hook before an interrupt, or `git status` fails, the working file goes back to `review`. Rare, and it shows as an uncommitted change.
  - A failed `git reset` in the undo is silent, so `done` can stay in the index and a later plain `git commit` would record it. `accept.accept` does the same, and running `ship` again stages the files afresh.
  - A second interrupt, or a failed write, during the undo isn't covered. `accept.accept` has the same limit.
  - A shared helper with `accept.accept`: set aside by D1.
  - A shared failing-hook test fixture: style only.
- Pre-existing, not fixed here and with no issue yet: `accept.accept` still relies on `HEAD` moving alone, and `build.green` doesn't restore `status.yaml` on an interrupt. `sdlc review` leaves its file staged when its commit fails.

## Evidence

Run on `ff9500c`, before this summary was added.

```
$ prek run --all-files --hook-stage pre-commit
(no output)
$ prek run --all-files --hook-stage pre-push
sdlc pre-push............................................................Passed
uv run ruff check........................................................Passed
uv run ruff format --check...............................................Passed
uv run pytest -q.........................................................Passed
$ uv run pytest -q | tail -1
823 passed, 3 skipped in 39.14s
```
