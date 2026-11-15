# Summary: pre-push refuses commits already on main after a rebase

Issue #29. As of 2026-11-16.

## What was built

- **Batch 1** (`fix(pre-push): leave out commits already on main or a remote branch`):
  - `cmd_pre_push` now picks a pushed branch's own commits with one rule for every push. It leaves out anything reachable from a remote-tracking ref, from local `main` or `master` (unless that is the ref being pushed), or from the old remote tip when the local repository has that commit. A rebase onto `main`, or a merge of `main`, no longer gets `main`'s commits refused. An unknown old remote tip no longer makes the hook check nothing.
  - When a refusal includes a commit whose footer names another ticket, the report ends with a hint to run `git fetch` and push again.
  - New: `commits.WRONG_TICKET` (the problem text, now shared) and `commits.is_commit`.
  - Ten new tests in `tests/test_commits.py`: eight recorded red before the code (R1 to R6), and two guards (R7, and a push of `main` itself).

## What changed from the plan

- **`FETCH_HINT` is one string, not two.** After grill finding P1, the plan wrote it as two joined literals to keep each line under 120 characters. `ruff format` joins them back, because the joined line fits inside the parentheses. Ruff also formats Python code blocks in Markdown, so the plan's own example failed the format check. The author chose to keep ruff's form. The plan's text was updated and accepted again (`docs(plan): accept the changed plan`), and the formatting is its own commit, `style(pre-push): keep FETCH_HINT as ruff formats it`, because `sdlc tidy` only folds working commits.
- **Two test helpers the plan doesn't name.** `caught_up` (the rebase or merge setup) and `push_34` (the push line for branch `34-x`) share setup across the tests. The tests themselves are as the plan specifies.

## Flags

- **Behaviour change by design:** a push whose old remote tip isn't in the local repository was passed with nothing checked. It now has its own commits judged, so a badly formed one is refused (intent's constraint, spec R5).
- **Accepted risk (grill P4):** every push now reads remote-tracking refs. A remote-tracking ref that points at a missing object makes `git rev-list` fail, and the hook then passes having checked nothing, as a first push already could.
- No schema or breaking changes. No gate bypasses. No deferred grill branches: the plan's grill ran three rounds and fixed all six findings (P1 to P6).

## Evidence

Run on `7e6b929`:

```
$ uv run ruff check
All checks passed!

$ uv run ruff format --check
79 files already formatted

$ uv run pytest -q
........................................................................ [100%]
576 passed in 17.07s
```
