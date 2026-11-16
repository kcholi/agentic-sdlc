# Summary: pre-push refuses commits already on main after a rebase

Issue #29. As of 2026-11-16.

## What was built

- **Batch 1** (`fix(pre-push): leave out commits already on main or a remote branch`):
  - `cmd_pre_push` now picks a pushed branch's own commits with one rule for every push. It leaves out anything reachable from a remote-tracking ref, from local `main` or `master` (unless that is the ref being pushed, or the remote branch being pushed to), or from the old remote tip when the local repository has that commit. A rebase onto `main`, or a merge of `main`, no longer gets `main`'s commits refused. An unknown old remote tip no longer makes the hook check nothing.
  - When a refusal includes a commit whose footer names another ticket, the report ends with a hint: run `git fetch` and push again if the commit isn't yours, or fix its footer if it is.
  - New: `commits.WRONG_TICKET` (the problem text, now shared).
  - Ten new tests in `tests/test_commits.py`: eight recorded red before the code (R1 to R6), and two guards (R7, and a push of `main` itself).

## What changed from the plan

- **`FETCH_HINT` is one string, not two.** After grill finding P1, the plan wrote it as two joined literals to keep each line under 120 characters. `ruff format` joins them back, because the joined line fits inside the parentheses. Ruff also formats Python code blocks in Markdown, so the plan's own example failed the format check. The author chose to keep ruff's form. The plan's text was updated and accepted again (`docs(plan): accept the changed plan`), and the formatting is its own commit, `style(pre-push): keep FETCH_HINT as ruff formats it`, because `sdlc tidy` only folds working commits.
- **Two test helpers the plan doesn't name.** `caught_up` (the rebase or merge setup) and `push_34` (the push line for branch `34-x`) share setup across the tests. The tests themselves are as the plan specifies.

## What changed after the code review

`/code-review` left nine comments on PR #31. Four were fixed in one commit, `fix(pre-push): judge local main's commits on a push to main`. These depart from the accepted spec and plan, whose text is unchanged:

- **A base branch that is the remote target is not a known ref** (comment 2). `commits.base_refs` now takes every ref the push touches, and the hook passes the remote ref as well as the local one. `git push origin 34-x:main` now judges commits that only local `main` has. The spec's known ref 2 says only "except the ref being pushed".
- **The fetch hint is reworded and not indented** (comments 4 and 6). It now reads: "If a commit that names another ticket isn't yours, run `git fetch` and push again. If it is yours, fix its footer."
- **`commits.is_commit` is gone** (comment 7). The old remote tip is passed to `git rev-list` after `--ignore-missing`, which drops it when the local repository doesn't have it. R5's behaviour is the same, with one git call fewer per pushed ref.
- Two new tests: a push of `34-x` to `main`, and the hint's form. (The second was later folded into the existing hint test.)

A second `/code-review`, of that commit, gave nine findings. Four were fixed in `fix(pre-push): judge a push to main as a push of main`:

- **A push to `main` or `master` is judged with no ticket** (findings 1 to 3), whatever the local branch is called, as `git push origin main` already is. Without this, `34-x:main` refused local `main`'s commits for other tickets, and on a remote with no tracking ref it judged all of `main`'s history against #34. A wrong `Refs:` footer on the branch's own commit passes on this push form.
- The hint's form is now checked in the existing hint test, not a second one (finding 7), and two tests cover a push to `main` (finding 8).
- This summary no longer lists `is_commit` as new (finding 9).

Deferred: `git push origin HEAD:main` skips the commit checks, because the local ref isn't under `refs/heads/` (finding 4, older than this ticket, now its own issue), and `base_refs`'s two `rev-parse` calls (finding 6, with #34). Declined: finding 5, a malformed old tip, since git writes that field.

A third `/code-review`, of that second commit, gave ten findings. `test(pre-push): pin how a push to a base branch is judged` answers three, with no change to the hook:

- The new-`main` test now also asserts the return code (finding 5).
- A new test, run for `main` and for `master`, pins the accepted trade-off: a ticket branch pushed straight to a base branch passes with an own commit that names another ticket (finding 6).
- This summary's test counts are corrected (finding 7).

The spec and the plan were then updated to match the code (finding 8), for the author to accept again. Deferred to #35: which ticket a push is judged against when the local and remote names differ (findings 2, 3, 4 and 10). Deferred to #34: one shared list of base branch names (finding 9). Declined: finding 1, which is the accepted trade-off above.

A fourth `/code-review`, of the test commit, gave eight findings, all on the tests and this summary. `test(pre-push): show a push to a base branch is still judged` answers five:

- The base-branch test now pushes over a base branch the remote already has, and also shows that a badly formed own commit is still refused, for `main` and for `master` (findings 1, 3 and 7). It is renamed `test_pre_push_of_a_branch_to_a_base_judges_form_but_no_ticket`.
- The new-`main` test drops a substring check that could no longer fail (finding 8).
- The evidence below is pasted from an unfiltered run (finding 5). The earlier block's `581 passed` line came from a run whose output a shell filter had shortened.

Declined: the same test under `require_ticket: true` (finding 2, noted on #35), a local `master` in the fixture (finding 4), and the order of two commits (finding 6).

In all, the ticket adds fourteen tests to `tests/test_commits.py`, one of them run twice.

Of the first review's comments, declined: 1, 3, 5 and 9, each of which the spec or plan had already decided. Deferred: comment 8, a shared helper for the "unpushed commits" rule in `sdlc/build.py` and the hook.

## Flags

- **Behaviour change by design:** a push whose old remote tip isn't in the local repository was passed with nothing checked. It now has its own commits judged, so a badly formed one is refused (intent's constraint, spec R5).
- **Accepted risk (grill P4):** every push now reads remote-tracking refs. A remote-tracking ref that points at a missing object makes `git rev-list` fail, and the hook then passes having checked nothing, as a first push already could.
- No schema or breaking changes. No gate bypasses. No deferred grill branches: the plan's grill ran three rounds and fixed all six findings (P1 to P6).

## Evidence

Run after the fourth review's fixes, on the tree of `test(pre-push): show a push to a base branch is still judged`. The output is pasted as printed:

```
$ uv run ruff check
All checks passed!

$ uv run ruff format --check
80 files already formatted

$ uv run pytest -q
........................................................................ [ 12%]
........................................................................ [ 24%]
........................................................................ [ 37%]
........................................................................ [ 49%]
........................................................................ [ 61%]
........................................................................ [ 74%]
........................................................................ [ 86%]
........................................................................ [ 99%]
.....                                                                    [100%]
581 passed in 18.29s
```
