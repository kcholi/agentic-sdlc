# ship leaves the ticket at done when its commit fails

Issue #57, tier 1.

## Why and what

The issue: `sdlc issue view 57`.

- **Observed:** when `sdlc ship`'s own commit fails, `status.yaml` is left at `stage: done`, uncommitted. `ship` then refuses to run again, because the stage isn't `review`. Reproduced on this branch's base with a failing `pre-commit` hook and with a held `index.lock`. With the hook, `status.yaml` and `summary.md` are also left staged.
- **Expected:** `ship` exits non-zero with git's message, the ticket is still at `review`, and `ship` passes once the cause is fixed.
- **Root cause:** `cmd_ship` in `sdlc/cli.py` saves `stage: done`, then calls `accept._commit`, which raises `AcceptError` when `git add` or `git commit` fails. Nothing puts the file back or unstages it. `accept.accept` and `build.green` already undo their write in the same position.

**Non-goals:**

- What happens after the commit: a failed push or a failed call to GitHub is still only warned about.
- `sdlc review`, which writes before its commit too. Run again after a failure, it commits the file, so it isn't stuck.
- `accept.accept`, `build.green` and `accept._commit` don't change.

## Decisions

- **D1 (autopilot).** Undo the write in `cmd_ship`, over a helper shared with `accept.accept`. The shared helper would change the acceptance code, which is protected, for a few lines.
- **D2 (autopilot).** Undo on any interruption too, over only on `AcceptError`, because Ctrl-C during a slow commit hook leaves the same stuck ticket. If `HEAD` moved, the commit was made and the file is left as committed. This is `accept.accept`'s rule.
- **D3 (autopilot).** Unstage `summary.md` and `status.yaml`, over restoring the exact index. `ship` stages both again when it is run again, and `accept.accept` does the same. A version of either file that the author had staged is unstaged; its content in the working tree is kept.

## Behaviour

- **R1.** When `git commit` fails, such as on a hook that rejects it, `ship` exits 1 with git's message. `status.yaml` is byte for byte as it was, `HEAD` hasn't moved, and neither `status.yaml` nor `summary.md` is staged. `summary.md`'s content is kept.
- **R2.** When `git add` fails, such as on a held `index.lock`, `ship` exits 1 with git's message and `status.yaml` is as it was.
- **R3.** After R1 or R2, once the cause is fixed, `ship` passes and the ticket is at `done`.
- **R4.** After R1, nothing is pushed and the PR isn't marked ready.
- **R5.** At tier 0, with no `summary.md`, R1 and R3 hold as well.
- **R6.** When `ship` is interrupted before its commit is made, `status.yaml` is as it was. When it is interrupted after, `status.yaml` stays at `done`, as committed.

## Plan

### Batch 1: ship undoes its write when its commit fails

- **Mark:** red-first. R6's second half holds today, so its test isn't given to `sdlc batch red`.
- **Files:** `sdlc/cli.py`, `tests/test_build.py`, `tests/test_tier_zero.py`
- **Tests:**
  - `tests/test_build.py::test_ship_puts_the_status_back_when_its_commit_fails` (R1, R3, R4). It runs `ship` without `--no-push`, against a bare `origin`, and checks that the remote's branch hasn't moved and that `gh` wasn't called
  - `tests/test_build.py::test_ship_puts_the_status_back_when_the_index_is_locked` (R2, R3)
  - `tests/test_build.py::test_ship_interrupted_before_its_commit_puts_the_status_back` (R6)
  - `tests/test_build.py::test_ship_interrupted_after_its_commit_stays_done` (R6)
  - `tests/test_tier_zero.py::test_ship_at_tier_zero_puts_the_status_back_when_its_commit_fails` (R5)

## Review

Reviewer: 1 findings (0 blockers, 0 majors, 1 nits), 2026-11-23
