# Summary: Make ship refuse uncommitted changes outside the ticket's folder

Issue #48. As of 2026-11-23.

## What was built

- **Batch 1 (`fix(ship)!`):** at every tier, `sdlc ship` refuses while there are uncommitted changes outside the ticket's folder, names them, and changes nothing. The refusal comes after the one for working commits, and before the review check and the checks. `review.uncommitted` lists a rename in the worktree column by its new path alone. The ship skill and `docs/design.md` say so.
- **Review fixes (two `fix(ship)!` commits):**
  - A submodule's edits or moved commit count as uncommitted even when `diff.ignoreSubmodules` or `submodule.<name>.ignore` hides them. A submodule's untracked files don't count.
  - The reviewed patch id includes a committed submodule bump that those settings hide.
  - `ship` reads the `--pr-body` file before it writes anything, and refuses one it can't read.

## What changed from the design

- **`git status` ignores the user's submodule settings,** so `sdlc review` also refuses a changed submodule that they hide. The design left its rule unchanged. The first fix used `--ignore-submodules=none`; the commit after it uses `untracked`, because the superproject can neither commit nor ignore a submodule's untracked files.
- **The patch id's diff runs with `--ignore-submodules=none`,** so a hidden submodule bump makes the review stale.
- **`--pr-body` is read before anything is written.** A wrong path left the ticket done and its PR a draft, and the new refusal makes a moved body file likelier.
- **The ship skill also says** that `sdlc tidy` folds everything uncommitted, to ask about files the checks leave behind, and to commit a submodule's changes inside it first.

## Flags

- **Breaking:** `ship` refuses where it passed before, at every tier. The skill, a breaking path, changed. The version stays 0.4.0.
- **Bypasses:** none.
- **The design review:** 3 findings (1 major, 2 nits), all fixed.
- **`/security-review`:** no findings on batch 1's commit. It ran before the review fixes.
- **The last fix commit was not re-reviewed.** The re-review found no blocker, so the process stops at one round. Its three right findings were fixed with tests: the patch id, submodule untracked files, and the skill's wording.
- **Declined from `/code-review high`:**
  - Files marked `assume-unchanged` or `skip-worktree` aren't seen. The user told git to treat them as unchanged; like ignored files, they are outside the check.
  - The working-commit refusal doesn't name uncommitted paths. R6 fixes the order and message. The skill now warns before `sdlc tidy`.
  - An accepted document that matches its hash but was never committed passes. The design's non-goals leave the folder to the accepted-document check, and this predates the ticket.
  - The list of paths has no cap. R1 and the issue ask for the paths to be named.
  - The tree isn't checked again after the checks, so a file the pre-commit stage generates could satisfy the pre-push stage. The design sets this out as a non-goal. Its reason doesn't hold between the two stages, but the skill has the checks run by hand before `ship`, so such a file normally exists already and is refused.
  - Two style points: the two-column test in `_changed`, and the tier-0 test repeating `make_dirty`, which uses another fixture.
- **Declined from the re-review:**
  - `build._dirty`, `worktree` and `check_message` still follow the user's submodule settings. They are outside this ticket.
  - If `ship`'s own commit fails, the stage stays `done` in an uncommitted `status.yaml`. Predates the ticket; worth an issue.
  - A failed push only warns, and `ship` still marks the PR ready. Predates the ticket; worth an issue, as it is close to this one's gap.

## Evidence

```
$ prek run --all-files --hook-stage pre-commit
(no hooks at this stage)
$ prek run --all-files --hook-stage pre-push
sdlc pre-push............................................................Passed
uv run ruff check........................................................Passed
uv run ruff format --check...............................................Passed
uv run pytest -q.........................................................Passed
$ uv run pytest -q
663 passed, 3 skipped in 27.18s
```
