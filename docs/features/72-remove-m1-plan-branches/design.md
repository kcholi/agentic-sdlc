# Remove the finished M1 plan and the merged remote branches

Issue #72, tier 1.

## Why and what

Issue #72 asks for a repo that shows only what is current. `docs/m1-plan.md` describes a finished milestone, and three remote branches are left over.

- **Plan file.** Delete `docs/m1-plan.md`. The only link to it is the Skip list in `REVIEW.md:23`, so take it out of that line.
- **Branches.** What the PR history says about each branch:
  - `12-new-issue-interview` is PR #25, closed unmerged. Its one commit is "triage as tier 3".
  - `14-ci-ticket-check` is PR #66, merged.
  - `27-tighten-artifact-templates` is PR #39, closed unmerged, with plan commits that were never merged.
- **Left alone.** `67-markdown-prose-reader` is not in the issue, and its PR #68 is already merged. This ticket does not touch it.
- **Branch deletion is the author's call.** The issue requires the author to confirm each branch before it is deleted, and autopilot does not waive that. The branch deletions are therefore not a batch of code. They are a stop in the ship stage: show the author the list above and delete only the branches they confirm.
- **Non-goal.** `docs/design.md` is not changed.

## Decisions

- **D1 (autopilot).** Remove the `docs/m1-plan.md` entry from `REVIEW.md`'s Skip list and keep the `docs/design.md` entry, over deleting the whole Skip bullet. `docs/design.md` is still a reference document that the review skips. The line becomes "`docs/design.md` (a reference document, reviewed when it is written)".

## Behaviour

- **R1.** `docs/m1-plan.md` does not exist.
- **R2.** No tracked file outside this ticket's feature folder mentions `m1-plan`.
- **R3.** `REVIEW.md`'s Skip list still skips `docs/design.md`.
- **R4.** The branches are deleted from the remote only after the author has confirmed each one is merged or abandoned. A branch the author does not confirm is kept.

## Plan

### Batch 1: Delete the plan and its link

- **Mark:** none. The change is a file deletion and a one-line docs edit, so there is no behaviour to fail first. R1 to R3 are checked by `git grep` (excluding this ticket's folder) and `test ! -e` in the PR's checks.
- **Files:** `docs/m1-plan.md`, `REVIEW.md`
- **Tests:** none. R1 to R3 are checked by hand with `test ! -e docs/m1-plan.md` and `git grep m1-plan -- . ':!docs/features/72-*'`, which must print nothing.

### Ship step: delete the confirmed remote branches

This is not a batch and has no commit. It is R4. Once the author has confirmed each branch, run `git push origin --delete <branch>` for each one. Check with `git ls-remote --heads origin` that only the confirmed branches are gone (R4). Record the deleted branches and their SHAs in the summary so any of them can be restored:

- `12-new-issue-interview`: `036e686`
- `14-ci-ticket-check`: `15b48f2`
- `27-tighten-artifact-templates`: `ef9b6ce`

## Review

Reviewer: 3 findings (0 blockers, 1 major, 2 nits), 2026-11-29
