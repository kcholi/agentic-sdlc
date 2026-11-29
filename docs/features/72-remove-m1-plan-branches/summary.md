# Summary: Remove the finished M1 plan and the merged remote branches

Issue #72. As of 2026-11-30.

## What was built

- **Batch 1:** deleted `docs/m1-plan.md` and took its entry out of the Skip list in `REVIEW.md`. The `docs/design.md` entry stays.
- **Remote branches:** deleted `12-new-issue-interview`, `14-ci-ticket-check` and `27-tighten-artifact-templates`, after the author confirmed each one (R4).

## What changed from the design

Nothing.

## Flags

- The design was accepted automatically (autopilot).
- The design review had 1 major and 2 nits. All three were fixed. None were declined.
- The code review found nothing.
- The branches were deleted after the author's confirmation. Each can be restored with `git push origin <sha>:refs/heads/<branch>`:
  - `12-new-issue-interview`: PR #25, closed unmerged, `036e686`.
  - `14-ci-ticket-check`: PR #66, merged, `15b48f2`.
  - `27-tighten-artifact-templates`: PR #39, closed unmerged, `ef9b6ce`. It held plan commits that were never merged.

## Evidence

`prek run --all-files`, pre-commit and pre-push stages:

```
sdlc pre-push............................................................Passed
uv run ruff check........................................................Passed
uv run ruff format --check...............................................Passed
uv run pytest -q.........................................................Passed
```
