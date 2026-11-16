# Intent: sdlc next sends a triaged tier-0 branch back to triage

Issue #30. As of 2026-11-16.

## Problem

Tier 0 is the lowest tier: a typo or a dependency bump. It needs an issue and a PR but no documents, so `sdlc start --tier 0` makes the branch and no ticket folder or `status.yaml`. Every command that asks where a ticket stands reads that file. On a tier-0 branch they find nothing:

- `sdlc next` prints `stage: none (this branch has no ticket folder)` and `skill: sdlc:triage`, which sends the author back to triage although it already ran.
- `sdlc status` prints `this branch has no ticket folder.`
- `sdlc ship` refuses, because it needs a folder, a review stage and a `summary.md`.

This came up on #23 (PR #28). `/sdlc:next` had to be skipped, the work was built by hand, and the PR description was written by hand. The tier-0 path that `docs/design.md` describes (triage, build, review, done) can't be followed with the tools today.

## Proposed outcome

- After `sdlc start --tier 0`, `sdlc next` on that branch names the stage the work is at and the skill for it (build, then ship), not triage.
- `sdlc status` on that branch says it is a tier-0 ticket and gives its issue and stage.
- A tier-0 PR can be shipped with `sdlc ship` without a summary or any other document: the gates run, the branch is pushed and the PR is marked ready.
- A branch with a ticket number in its name but no record that triage chose tier 0 (for example a branch made by hand) is still sent to triage. Tier 0 has to be recorded, not assumed from a missing folder.
- Tests cover routing and shipping a tier-0 branch, and the untriaged branch still going to triage.

## Affected users and systems

- Authors running tier-0 work through `/sdlc:next` and `/sdlc:ship`.
- `sdlc start`, `sdlc next`, `sdlc status` and `sdlc ship` in `sdlc/cli.py`, and the code they share to find a ticket (`sdlc/lookup.py`, `sdlc/session.py`).
- The `next` and `ship` skills, if what they're told to do changes for tier 0.
- Wherever tier 0 keeps its record: the issue's `tier:0` label, or something `sdlc start` writes. The spec chooses.

## Constraints

- Tier 0 still has no documents: no intent, spec, plan or summary is required (`docs/design.md`, the tier table).
- Tiers 1 to 3 behave exactly as they do now.
- The edit gate still leaves tier-0 branches alone (`docs/design.md`, the gate section).
- `status.yaml` and grill records are written only by the `sdlc` command, as now.
- Out of scope: the pre-push fix, which stays in #29.

## Open questions

- Where tier 0 keeps its record: the issue's `tier:0` label (needs GitHub to answer, so offline it won't route), or a small marker that `sdlc start` commits on the branch (works offline, but it's a file in the repo). Answered by the spec: the marker, as a feature folder that holds only `status.yaml`.
- What a shipped tier-0 PR's description contains, given there is no plan or summary to fill it from. The spec answers.
