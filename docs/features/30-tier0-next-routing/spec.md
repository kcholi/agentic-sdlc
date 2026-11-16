# Spec: sdlc next sends a triaged tier-0 branch back to triage

Issue #30. As of 2026-11-16. Answers [intent.md](intent.md).

## Summary

A tier-0 ticket gets a feature folder that holds only `status.yaml`, and no documents. `sdlc next`, `sdlc status`, the labels and the edit gate already read that file, so they route tier-0 work to build and then to ship with no new lookup. `sdlc ship` learns that tier 0 needs no `summary.md`, and the triage, build and ship skills say what to do at tier 0.

## Approach

### The record: a folder with `status.yaml` only

This is the intent's "marker that `sdlc start` commits on the branch": the marker is a feature folder that holds only `status.yaml`. So a tier-0 ticket does have a folder; what it lacks is documents. `sdlc start --tier 0` makes `<features_dir>/<issue>-<slug>/` (for this repo `docs/features/`) and writes `status.yaml` in it, as it does for tiers 1 to 3. The tier-0 stages are already defined in `sdlc/tiers.py` as triage, build, review, done, so the new ticket starts at `build`. The folder holds no intent, spec, plan or summary; tier 0 still needs no documents (`_ARTIFACTS[0]` stays empty).

What already works once the file exists, with no change:

- `sdlc next` loads the file and maps the stage to a skill through `SKILL_FOR`: `build` to `sdlc:build`, `review` to `sdlc:ship`.
- `sdlc status` (`sdlc/session.py`) prints the issue, tier and stage.
- `sdlc labels sync` reads tier and stage from the file.
- The gate (`sdlc/gate.py`) already leaves every edit open when `status.yaml` says tier 0.
- `sdlc batch green --last` needs only the `build` stage, not a plan, and moves the ticket to `review`.

A branch whose name carries a ticket number but has no folder (made by hand, or triaged before this change) has no record of its tier. `sdlc next` keeps sending it to triage, as now.

Set aside: reading the issue's `tier:0` label (needs GitHub, and would put the stage outside `status.yaml`, which is the one place the project keeps it), and a marker in `.git/config` (lost on any other clone).

### Shipping at tier 0

`sdlc ship` does the same steps at every tier, except that at tier 0 it doesn't require `summary.md`. At tier 0 it commits `status.yaml`, with stage `done` and the message `docs: ship the tier-0 work`, plus `summary.md` if one happens to be there. The other checks stay: the stage must be `review`, an accepted document must not have changed (tier 0 has none, so this always passes), no working commit may remain, and the gates must pass. The push, the PR description, marking the PR ready and the labels are as now.

### The skills

- **triage:** tier 0 follows the same steps as tiers 1 to 3: commit `status.yaml` as `docs: triage as tier 0`, push, open the draft PR with `sdlc pr`, and `sdlc labels sync`. The separate `sdlc labels set` line for tier 0 goes.
- **build:** at tier 0 there is no plan. The work is what the issue says, built as one batch. Tests aren't required, since tier-0 work leaves the product's behaviour unchanged, so the batch skips the red step unless the author asks for tests. It ends with `sdlc batch green --batch 1 --last`, as at any tier.
- **ship:** at tier 0, skip `summary.md`, but still run the gate commands, as the summary's Evidence step does. The PR description is written as at other tiers, with "What changed" taken from the issue and the branch's commits instead of the summary, "Testing" holding the gate commands and their output, and Risk saying tier 0.

### The design document

`docs/design.md` says "T0 needs an issue and a PR, with no folder". It changes to say that T0 needs an issue, a PR and a folder holding only `status.yaml`, with no documents. The edit-gate section's remark that T0 branches are left alone stays true.

## Requirements

- **R1.** `sdlc start --tier 0` creates `<features_dir>/<issue>-<slug>/status.yaml` with `tier: 0`, `stage: build` and the given reasons, and prints the folder and `stage: build`. It creates no other file in the folder.
- **R2.** On a tier-0 branch at stage `build`, `sdlc next` prints `tier: 0`, `stage: build` and `skill: sdlc:build`.
- **R3.** On a tier-0 branch at stage `review`, `sdlc next` prints `stage: review` and `skill: sdlc:ship`.
- **R4.** On a tier-0 branch, `sdlc status` prints the ticket's line with its issue, `tier 0` and its stage, not "this branch has no ticket folder".
- **R5.** On a tier-0 ticket at stage `build`, `sdlc batch green --batch 1 --last` passes the gates, makes one commit and moves the stage to `review`, with no `plan.md` in the folder.
- **R6.** On a tier-0 ticket at stage `review` with no `summary.md`, `sdlc ship` runs the gates, sets the stage to `done`, and commits `status.yaml` with the message `docs: ship the tier-0 work`. If a `summary.md` is in the folder anyway, it goes into the same commit, so ship never leaves it uncommitted. Its closing line is `shipped: the gates pass, and the PR is ready for the author`, with no mention of a summary.
- **R7.** On a tier-0 ticket, `sdlc ship` still refuses when the stage isn't `review`, when a working commit remains, and when a gate fails; after a failing gate the stage is still `review` and GitHub hasn't been called.
- **R8.** On a tier 1, 2 or 3 ticket at `review` with no `summary.md`, `sdlc ship` still refuses and names `summary.md`.
- **R9.** On a branch whose name starts with a ticket number but which has no ticket folder, `sdlc next` still prints `stage: none (this branch has no ticket folder)` and `skill: sdlc:triage`.
- **R10.** On a tier-0 branch, the gate allows an edit to a source file outside the feature folder and the open paths, at stage `build` and at a stage before it such as `triage`.
- **R11.** The triage skill gives tier 0 the same commit, push, draft-PR and label steps as tiers 1 to 3, and no longer tells the author to run `sdlc labels set` for tier 0.
- **R12.** The build skill says that at tier 0 there is no plan: the issue is built as one batch, without a red step unless the author asks for tests, ending with `sdlc batch green --batch 1 --last`.
- **R13.** The ship skill says that at tier 0 `summary.md` is skipped, the PR description's "What changed" comes from the issue and the commits, and the gate commands are still run so that their output fills "Testing".
- **R14.** `docs/design.md` says a tier-0 ticket has a folder holding only `status.yaml`, and no documents, and that a tier-0 batch is `none` by default with the tier as its reason.
- **R15.** On a tier-0 ticket at stage `build`, `sdlc retier --tier 1 --reason <text>` sets the tier to 1 and the stage to `plan`, and prints `owed: plan`.

## Failure handling

- **No GitHub during ship:** as now, the commit is made, and ship says to mark the PR ready by hand.
- **A gate fails during ship at tier 0:** ship stops before changing the stage, as at other tiers.
- **A tier-0 branch made before this change** (no folder): it goes to triage (R9). Triage's re-triage path needs a folder, so the author starts it again with `sdlc start --ticket <N> --slug <a new slug> --tier 0 --base <the old branch>`: a new slug, because the old branch name is taken, and `--base` so the old branch's commits carry over. The old branch is then deleted by hand. Or the author carries on by hand as before. No migration is built.
- **A tier-0 ticket that turns out bigger:** `sdlc retier` already works on any ticket with a folder, so it can now raise a tier-0 ticket too, and the documents the new tier needs become due (R15).

## Testing

- R1 to R10 and R15 are tested with pytest in `tests/`, on a temporary git repo with a tier-0 folder, the same way the existing `start`, `next`, `status`, `ship` and gate tests set up theirs. GitHub is faked as in the existing ship tests.
- R11 to R13 are skill text, and R14 is the design document. No test checks prose; the review reads them.

## Out of scope

- Moving branches triaged as tier 0 before this change onto the new record.
- Any change to how tiers 1 to 3 are routed, built or shipped.
- The pre-push fix, which is #29.
