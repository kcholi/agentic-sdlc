# Summary: Require a ticket: no source edits or pushes on a branch without an issue

Issue #11. As of 2026-11-14.

## What was built

- **Batch 1, settings.** `require_ticket` (off by default) and `exempt_branches` (empty by default) in `sdlc/config.py`, validated, and in `templates/sdlc.yaml` with a comment each.
- **Batch 2, the predicate.** `lookup.lacks_ticket(cfg, branch)`, the one test for "this branch has no ticket", used by the gate, pre-push, session start and bypass. A detached head, an unknown branch and a setting that is off are never judged.
- **Batch 3, the edit gate.** On a branch with no ticket, an edit outside `open_paths` is refused unless the session has a bypass marker. The message names the branch, `/sdlc:triage`, `/sdlc:bypass` and `.claude/sdlc.yaml`. A ticketed branch is gated as before.
- **Batch 4, bypass without a ticket.** `sdlc bypass` on a branch with no ticket writes the marker only, since there is no `status.yaml` to record in. A bad session id still changes nothing.
- **Batch 5, pre-push.** A push to `refs/heads/<name>` is refused when `<name>` has no ticket; only the remote name is judged. Tags, other refs and deletions are not.
- **Batch 6, session start.** One line on a branch with no ticket, naming the branch, the refused source edits and `/sdlc:triage`.
- **Batch 7, `sdlc start`.** With the setting on, `start` confirms the issue is open (GitHub only; another tracker gets a note). An unreadable reply from `gh` is a `TrackerError`. The fake `gh` moved to `tests/conftest.py`.
- **Batch 8, skills.** `init` asks about the two settings, writes them as its last edit and recommends `sdlc-init` as exempt. `triage` explains the refusals.

## What changed from the plan

- **Batch 1:** the tests for `require_ticket: maybe` and `exempt_branches: [2024]` already passed, because the existing unknown-key error names the key. They now match the new messages (`true or false`, `must be text`), and the plan says so.
- **Batch 4:** the bad-session-id test is two tests, a ticketed case and a ticketless case.
- **Batches 5 and 7:** two over-long test lines were wrapped. No assertion changed.
- **Plan text:** a mistaken edit during the grill had run two bullets of the revert section together. It is repaired.
- Several new tests passed before their batch's code, as guards for behaviour that must not change. Red was recorded only for the tests that failed.

## Flags

- **Breaking, by path:** batches 1, 4 and 8 touch `templates/`, `skills/bypass` and `skills/init` and `skills/triage`, so those commits are marked `!` with a `BREAKING CHANGE:` footer. An older plugin rejects the two new keys in `.claude/sdlc.yaml`.
- **Bypasses:** none.
- **Deferred grill branches:** none. No schema change.
- **Known tooling bug:** the grill's round counter is global, so the plan grill needed `--extra`. The author has opened an issue to separate the spec and plan grill documents.

## Evidence

On the final commit:

```
$ uv run ruff check
All checks passed!

$ uv run pytest -q
540 passed in 12.93s
```
