# Intent: Require a ticket: no source edits or pushes on a branch without an issue

Issue #11. As of 2026-11-14.

## Problem

The sdlc process starts from a GitHub issue, but nothing enforces that. The gate only acts on a branch whose name starts with an issue number (the project's `ticket_pattern`). A branch named `fix-typo`, or the default branch, is left alone, so the process is skipped by simply not opening an issue. The first project to run a feature through the chain (a web app with a shared schema package) wants starting work without an issue by accident to be impossible.

## Proposed outcome

A project can turn on a `require_ticket` setting. It is off by default. With it on:

- Claude's edit of a file outside the open paths (`open_paths`, e.g. `docs/**`), on `main` or on any branch whose name has no ticket, is refused, and the refusal points at `/sdlc:triage`.
- A branch listed as exempt, and a tier 0 branch (which is numbered but has no feature folder), are not refused.
- A `git push` of a branch with no ticket is refused.
- `sdlc start` refuses a ticket number that is not an open issue.
- The session-start message says when the current branch has no ticket.
- `/sdlc:init` asks about the setting, and `/sdlc:triage` explains what a refusal means.

With the setting off, nothing changes, in behaviour or in output.

## Affected users and systems

- Authors and Claude sessions in any project that turns the setting on: they meet refusals on `main` and on unnumbered branches.
- The plugin's own code: settings (`sdlc/config.py`, `templates/sdlc.yaml`), the edit gate (`sdlc/gate.py`, `hooks/gate.py`), the pre-push check (`sdlc/cli.py`, `sdlc/commits.py`), `sdlc start`, the session-start line (`sdlc/session.py`), and the `init` and `triage` skills.
- Projects' existing `.claude/sdlc.yaml` files: a new key and a new list key that older files do not have.

## Constraints

- Off by default; an existing project's behaviour must not change on upgrade.
- The exempt-branch list is empty by default. A project names its own exemptions, and `/sdlc:init` asks about them.
- Only `open_paths` stay editable on a ticketless branch. No separate allow-list is added.
- The gate keeps failing open: a broken settings file warns and never blocks.
- Settings stay in the simple `key: value` form the settings file already uses.
- Out of scope: the CI check from the issue (the PR's branch names an open issue that has a tier label, and the PR says `Closes #N`). It can ship alone and uses a workflow, not the plugin, so it becomes its own issue.
- The new setting is a surface projects depend on. Tier 3 applies, with an ADR if the spec finds a decision worth recording.

## Open questions

- What "no ticket" means for a detached HEAD, or outside a git repository: for the spec to decide, with fail-open as the default.
- Whether `sdlc start` should check the issue is open on the same call that reads it today, or separately: for the spec, once the tracker code has been read.
