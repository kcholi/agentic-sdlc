# Make ship refuse uncommitted changes outside the ticket's folder

Issue #48, tier 2.

## Why and what

The issue: `sdlc issue view 48`. It says "gates"; since #50 these are the project's checks, which `build.run_checks` runs through the hook tool.

- **Observed:** `sdlc ship` passes, and marks the PR ready, when the checks pass only because of changes that aren't committed.
- **Expected:** it refuses and names them.
- **Root cause:** `cmd_ship` in `sdlc/cli.py` calls `run_checks`, which runs on the working tree, untracked files included. It then commits only `summary.md` and `status.yaml`, and pushes `HEAD`. Nothing compares the working tree with `HEAD`. `_check_review` doesn't help: it compares the committed diff.

**Non-goals:**

- Ignored files are not checked. The checks can still depend on one, such as a local `.env`.
- The new check ignores the ticket's folder. The accepted-document check there is unchanged. `ship` still commits only `summary.md` and `status.yaml` from it, and leaves any other file there as it is.
- The tree isn't checked again after the checks run. A hook that changes a tracked file already fails the run in prek and pre-commit. An untracked file that a check leaves behind wasn't there when the checks started.
- `sdlc review`'s rule and message, and `build.run_checks`, are unchanged; only the paths `review` lists are corrected (R9). `batch green` must go on accepting a dirty tree, since it commits it.

## Design

**`sdlc ship`.** At every tier, `cmd_ship` calls the existing `review.uncommitted(root, folder)`. The call sits after the check for working commits, and before `_check_review` and `run_checks`. When it returns any path, `ship` raises `UsageError`, which exits 1:

```
commit the changes outside the ticket's folder first, or move them out of the working tree if they aren't the ticket's: <path>, <path>. The checks run on the working tree, and only what is committed is pushed.
```

The order of the refusals matters in two places:

- **After the working-commit check:** `sdlc tidy` folds working commits together with uncommitted changes, so with both present, its message is the one to show first.
- **Before the review check:** committing the changes makes the recorded review stale, so a review asked for first would have to be done twice.

**`sdlc/review.py`.** `_changed` takes a rename's old path with it only when the index column says `R` or `C`. A rename that git sees in the worktree column (` R`, after `git add -N` on the new file) leaves the old path to be read as an entry, so `old.py` is listed as `.py`. It checks both columns instead. `uncommitted`'s signature is unchanged.

**The ship skill.** In `skills/ship/SKILL.md`:

- Section 3 says that the PR's description goes in a file that git ignores, such as `.sdlc/pr-body.md`, or outside the repo, because an untracked file makes `ship` refuse.
- Section 4's list of refusals gains: at every tier, there are uncommitted changes outside the ticket's folder. Commit the ones that belong to the ticket. Ask the author about any the session didn't make, and never delete or revert them: the author may want them ignored, moved out of the repo or stashed. At tiers 1 and 2, committed changes need section 1a's review again, then `sdlc review`.

**`docs/design.md`.** The `ship` entry says that it refuses while there are uncommitted changes outside the ticket's folder, at every tier.

**How it fails.** `review.uncommitted` raises `ReviewError` when `git status` fails, can't run or takes more than 30 seconds. `ship` then refuses with that message and changes nothing. A failure never reads as a clean tree. It needs no base branch, so tier 0 still works in a repo without one.

## Decisions

- **D1.** Every tier refuses, over tiers 1 and 2 only. Tier 0 has no review, but its checks have the same gap, and `batch green` leaves its tree clean. The author's decision.
- **D2.** The `--pr-body` file isn't exempt, over exempting it when untracked. `/sdlc:init` already ignores `.sdlc/`, the refusal names the file, and an exemption is a special case in a safety check. The author's decision.
- **D3.** Refuse, over stashing the changes and running the checks on `HEAD`. A stash can fail to apply again, and it hides from the session that its fix was never committed.
- **D4.** Reuse `review.uncommitted` with a message of `ship`'s own, over one helper shared with `cmd_review`. Only the condition is shared; the reasons differ, and `cmd_review` stays as it is.
- **D5.** The commit is marked breaking (`fix(ship)!:`), because `skills/**` is in `breaking_paths`. The version stays 0.4.0.

## Behaviour

- **R1.** At tiers 0, 1 and 2, `sdlc ship` exits 1 and names the path when a path outside the ticket's folder is untracked, modified but not staged, modified and staged, or deleted. Example: after `sdlc review`, `src.py` is edited and not committed; the message holds `src.py`.
- **R2.** The refusal changes nothing. The stage stays `review`, `HEAD` and `git status --porcelain` are as they were, the checks aren't run, and GitHub isn't contacted.
- **R3.** The new check doesn't refuse on, or name, changes inside the folder. An accepted document that changed is still refused, as today. An uncommitted `summary.md` goes into ship's commit. Another untracked file in the folder is left out of the commit and stays untracked.
- **R4.** Ignored files don't make `ship` refuse. Example: `.sdlc/pr-body.md`, with `.sdlc/` in `.gitignore`, given as `--pr-body`.
- **R5.** An untracked `--pr-body` file in the repo, outside the folder, makes `ship` refuse and is named.
- **R6.** With a working commit and an uncommitted change, the message is the one about the working commit. With an uncommitted change and no recorded review, it is the one about the uncommitted change.
- **R7.** When `git status` fails, `ship` exits 1 and changes nothing, at every tier.
- **R8.** The ship skill lists the refusal in section 4, and says in section 3 that the body file must be ignored or outside the repo. Section 4 says to ask the author about changes the session didn't make, and not to delete or revert them.
- **R9.** A rename in the worktree column is listed by its new path alone. Example: `old.py` moved to `new.py`, then `git add -N new.py`, lists `new.py` and no `.py`.

## Plan

### Batch 1: ship refuses a dirty tree

- **Mark:** red-first. The tests for R3's and R4's passing cases, and the first half of R6, pin behaviour that holds today. They pass before the code, so they aren't given to `sdlc batch red`.
- **Files:** `sdlc/cli.py`, `sdlc/review.py`, `skills/ship/SKILL.md`, `docs/design.md`, `tests/test_review.py`, `tests/test_build.py`, `tests/test_tier_zero.py`
- **Tests:**
  - `tests/test_review.py::test_ship_refuses_uncommitted_changes`, over tiers 1 and 2 and untracked, modified, staged and deleted, with the review recorded first (R1, R2). It uses the hook tool's log to show that the checks weren't run.
  - `tests/test_tier_zero.py::test_ship_at_tier_zero_refuses_uncommitted_changes`, over the same four (R1, R2)
  - `tests/test_review.py::test_ship_leaves_other_files_in_the_folder` (R3); passes before the code
  - `tests/test_build.py::test_ship_commits_the_summary_marks_the_pr_ready_and_finishes` (R3, R4): its body file moves from an untracked `pr-body.md` to `.sdlc/pr-body.md`, ignored through `.git/info/exclude`; passes before the code
  - `tests/test_build.py::test_ship_refuses_an_untracked_pr_body_in_the_repo` (R5)
  - `tests/test_review.py::test_ship_names_working_commits_before_uncommitted_changes` (R6); passes before the code
  - `tests/test_review.py::test_ship_names_uncommitted_changes_before_a_missing_review` (R6)
  - `tests/test_review.py::test_ship_refuses_when_git_status_fails`, over tiers 0, 1 and 2, with a `git` that fails `status` only (R7)
  - `tests/test_review.py::test_the_ship_skill_names_uncommitted_changes` (R8)
  - `tests/test_review.py::test_uncommitted_lists_a_worktree_rename_once` (R9)

## Review

Reviewer: 3 findings (0 blockers, 1 majors, 2 nits), 2026-11-23
