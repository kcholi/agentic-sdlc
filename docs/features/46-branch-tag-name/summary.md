# Summary: current_branch loses the ticket when a tag has the branch's name

Issue #46. As of 2026-11-24.

## What was built

- **`current_branch`** reads the checkout's own `HEAD` and strips `refs/heads/`, so a tag named after the branch no longer hides its ticket from the gate, `commit-msg`, `commit-check`, `tidy` and the worktree choice.
- **`ship`** pushes `refs/heads/<branch>`. With the plain name, git would refuse the push as ambiguous.
- **`start`** resolves its base to the branch when a tag shares the name.

## What changed from the design

- R9 (as written): `current_branch` verifies `HEAD`'s own branch ref, and `HEAD` only when detached, instead of the name `HEAD`. A tag named `HEAD` satisfies that name on a branch with no commits.
- A base of `HEAD` is never read as a branch named `HEAD`.
- When `ship` can't undo its commit, its message gives the whole push command.

## Flags

- Protected path: `sdlc/lookup.py`. The author accepted the design.
- A `--base` that names both a branch and a tag now means the branch. Git refused it before.
- No schema change, no breaking change, no bypass. The design's review declined nothing.

Declined findings of the code review (`/security-review` found nothing):

First round:

- *A failed `symbolic-ref` (a timeout) reads as detached.* The design states this. Every gate and hook treats `HEAD` and None alike.
- *`ship` doesn't check that the branch is real.* A detached `HEAD` already failed the push before this change. Only a git call that fails mid-ship is affected.
- *`current_branch` makes two git calls.* Both are local. Only a hanging git reaches the hook's timeout.
- *`test_tracker.py` has its own CLI runner.* The other test modules do the same.

Re-review of the fixes (no blockers):

- *`rev-parse --verify` also accepts a tag literally named `refs/heads/<x>` or `refs/remotes/<x>`.* `branch_exists` already had this weakness. Such a tag has to be made on purpose.
- *A checkout on a branch named `HEAD` can't `start` without `--base`.* Git's own commands refuse to make that branch, and `start` was refused there before this ticket.
- *A local branch named `FETCH_HEAD` or `ORIG_HEAD` wins for `--base`.* `--base` is documented as a branch.
- *A tag or branch named `HEAD` blocks `start` when detached.* As before this ticket, and it is refused, not wrong.
- *The ship skill says to push "by its name".* Ship's own message now gives the exact command. The skill is a breaking path that the design doesn't list, so this is left for a follow-up.
- *Tests match git's English "ambiguous".* `tests/` doesn't set a locale anywhere. Not reproduced.
- *The `HEAD` guard is tested only in the checkout with `--base HEAD`.* Both paths call the same helper.
- *Several hand-rolled ref checks exist.* Older than this ticket.

## Evidence

```
$ prek run --all-files --hook-stage pre-commit   (no hooks at this stage printed output)
$ prek run --all-files --hook-stage pre-push
sdlc pre-push............................................................Passed
uv run ruff check........................................................Passed
uv run ruff format --check...............................................Passed
uv run pytest -q.........................................................Passed
$ uv run pytest -q
864 passed, 3 skipped in 45.14s
```
