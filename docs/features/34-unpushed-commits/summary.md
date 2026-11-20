# Summary: One rule for unpushed commits, and pre-push judges every push to a branch

Issue #34, which also covers #35. As of 2026-11-20.

## What was built

- **Batch 1 (`refactor(commits)`):**
  - `commits.unpushed` is now the one rule for "the commits the remote isn't known to have". The build stage's two working-commit checks and the pre-push hook all call it.
  - `commits.BASE_BRANCHES` is the one list of base branch names, which `worktree.py` uses too.
  - `base_refs` makes one `git for-each-ref` call, where it used to make two `rev-parse` calls.
  - Behaviour is unchanged.
- **Batch 2 (`fix(pre-push)`, #35):**
  - A push line is judged when either side is a branch, so `git push origin HEAD:main`, a detached HEAD, a bare sha and a tag pushed to a branch are now checked.
  - A literal `HEAD` resolves to the current branch, so `HEAD:x` is judged exactly like `<branch>:x`.
- **Review fixes:**
  - `HEAD` is resolved with `git symbolic-ref`, through the new `lookup.current_ref`, which the build stage uses too. The previous lookup lost the branch when a tag had the same name.
  - Build's dead `_pushed` check is removed.
  - The hook works out the local branch name once.
  - Two tests cover the tag-name case, one of them with `require_ticket` on.

## What changed from the design

- **Nothing remains.** Batch 2 recorded one departure: it resolved `HEAD` with `lookup.current_branch` in place of `git symbolic-ref`. The code review showed the two differ when a tag has the branch's name. The fix commit went back to `symbolic-ref`, as the design says, so the departure no longer applies.

## Flags

- **Breaking changes:** none to the plugin's interfaces. The pre-push hook is stricter: it now refuses `HEAD:x`, sha and detached pushes whose commits fail the checks. Before, it let them through unchecked.
- **Bypasses:** none.
- **The design review:** 8 findings (4 majors, 4 nits), all fixed. One major became the new issue #45, at the author's choice.
- **Declined from `/code-review high`:**
  - **Resolving every spelling of the local ref, such as `@`:** the design limits it to the literal `HEAD` (step 1, D2). Other spellings are still judged for form and working commits, just without the branch's ticket.
  - **Per-line git calls in the hook:** git sends one line per refspec, usually one per push.
- **`/security-review`:** nothing met its bar.
- **Declined from the re-review:**
  - **The 5-second timeout on `symbolic-ref`:** it reads one file, and the gate uses the same helper on every edit.
  - **Repeated `git log` calls in `working_run`:** older than this branch, and only a speed cost.
  - **The `_current` wrapper in `build.py`:** a style nit.
- **Left for a new issue:** the re-review found the same tag-name bug in `lookup.current_branch`. The edit gate, `commit-msg`, `commit-check`, `tidy` and the worktree code all call it. On a branch with a tag of the same name, they find no ticket. The bug is older than this branch and outside the design. It isn't filed yet: the author is asked to file it.

## Evidence

```
$ uv run ruff check
All checks passed!
$ uv run ruff format --check
83 files already formatted
$ uv run pytest -q
532 passed in 16.46s
```
