# Summary: Record the code review, and make ship refuse until it is done

Issue #41. As of 2026-11-21.

## What was built

- **Batch 1 (`feat(ship)!`):**
  - `sdlc review` records the patch id of the branch's diff against its base in `reviewed_patch`, leaving out the ticket's folder. The base is `origin/main`, else `main`, then the same for `master`, else `origin/HEAD`.
  - `sdlc ship` at tiers 1 and 2 refuses when nothing is recorded, or when the diff has changed since. It names the review to run for the tier.
  - An empty diff outside the folder needs no review, and tier 0 needs none.
  - Any git failure refuses: a failed diff never reads as an empty one.
- **Batch 2 (`feat(ship)!`):** the ship skill ends its review section with `sdlc review` and lists `ship`'s new refusals. `docs/design.md` says what the record covers and marks #41 done.
- **Review fixes (`fix(review)!` and `fix(review)`):**
  - `sdlc review` commits the record as `docs: record the code review`. If that commit fails, the next run makes it again. On an unchanged diff it makes no commit.
  - It refuses uncommitted changes outside the folder, naming them exactly.
  - `git patch-id --verbatim` replaces `--stable`, which ignored whitespace: a change of indentation alone kept the id.
  - The diff's context, algorithm, prefixes and other settings are pinned by flag or `-c`, so a user's config doesn't move the id.
  - The "no shared history" refusal suggests `git fetch --unshallow`. An old git without `--verbatim` is named.

## What changed from the design

- **Changed at the author's word, after `/code-review high`:** the design was edited and accepted again, twice. R1, R3, R6 and D2 changed, and R15 was added. The record is committed rather than left for `ship`'s commit, a dirty tree is refused, whitespace counts, and diff settings are pinned.
- **Departures recorded in batch 1:**
  - `review.patch_id` takes an optional base ref, so the command finds the base once and prints it. The design now states this signature, so the departure no longer applies.
  - R10's test passed before the code, since `ship` checked nothing at tier 0. It is a guard, not a red test.
  - R9's red test stashes around its switch to `main`, which git refused while the record was uncommitted. Its claim is unchanged. Now that the record is committed, the stash only carries the untracked `summary.md`.

## Flags

- **Breaking changes:**
  - `sdlc ship` at tiers 1 and 2 refuses until `sdlc review` has recorded the current diff. Tickets already at `review` must run it first, and the refusal says so.
  - The ship skill has a new step.
  - `sdlc review` needs git 2.39 or later.
- **Bypasses:** none.
- **The design review:** 8 findings (4 majors, 4 nits), all fixed.
- **Declined from `/code-review high`:**
  - **No context lines in the id (`-U0`):** without context, a line inserted elsewhere would keep the id. With context, a clean rebase near the branch's lines asks for the review again, which fails safe.
  - **Storing the base with the record:** a base that moves between `review` and `ship` makes `ship` refuse, which fails safe, and it is rare.
  - **`origin/HEAD` before a leftover `master`:** the design's order (R5, R14). The record and the check use the same base either way.
  - **The tier-to-review table in both the CLI message and the skill:** a nit.
  - **A third way to find a base branch:** the start point and the review base serve different purposes.
- **`/security-review`:** nothing met its bar.
- **Declined from the re-review of the fixes:**
  - **`ship` doesn't check for uncommitted changes:** older than this branch, and a non-goal of the design. Worth an issue of its own.
  - **Using `git diff-tree` in place of pinning settings:** `core.quotePath` applies to it too. The two settings that were missed are now pinned and tested.
  - **No `Departure:` line on the first fix commit:** the change was the author's choice, and the design was updated and accepted again with it.

## Evidence

```
$ uv run ruff check
All checks passed!
$ uv run ruff format --check
87 files already formatted
$ uv run pytest -q
562 passed in 22.26s
```
