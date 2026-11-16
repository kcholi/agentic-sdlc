# Summary: sdlc next sends a triaged tier-0 branch back to triage

Issue #30. As of 2026-11-16.

## What was built

- **Batch 1, `fix(cli): route and ship a tier-0 ticket from its status file`.** `sdlc start --tier 0` now makes the feature folder with only `status.yaml`, at stage `build`, so `sdlc next`, `sdlc status`, the labels and the gate find a tier-0 ticket. `sdlc ship` at tier 0 doesn't require `summary.md`; it commits `status.yaml`, and a `summary.md` if one is there, as `docs: ship the tier-0 work`. The new `tests/test_tier_zero.py` covers R1 to R7, R9, R10 and R15. `test_ship_needs_the_summary` now runs at tiers 1, 2 and 3 (R8).
- **Batch 2, `feat(skills)!: carry a tier-0 ticket through build and ship`.** The triage skill gives tier 0 the same commit, push, draft-PR and label steps as other tiers. The build skill says that at tier 0 the issue stands in for the plan, as one batch with no red step by default. The ship skill skips `summary.md` at tier 0 but still runs the gates for the PR's Testing section. `docs/design.md` says tier 0 has a folder holding only `status.yaml`, and no tests by default.

## What changed from the plan

- In `skills/build/SKILL.md`, the tier-0 paragraph sits just after the table that section 1 introduces, not directly after the sentence about reading `plan.md`. Placed there, it would have split that sentence from its table.
- After the build, the 26 documents commits on the branch (triage, drafts, 19 grill fixes, acceptances) were squashed into one commit, `docs(30): intent, spec and plan, grilled and accepted`, carrying every `Accepted:` and `Grill:` footer, and the branch was force-pushed. The files are unchanged. The tooling that made that many commits is #37.

## Flags

- **Breaking change:** batch 2 touches `skills/**`, a breaking path. Tier-0 triage now makes a folder and a draft PR, and build and ship now run at tier 0.
- **Deferred grill branches:** none. All 19 findings in `grill-plan.md` were fixed.
- **Gate bypasses:** none.
- **Branches made before this change:** a tier-0 branch from before this change has no folder, so it still goes to triage. The spec's failure handling says how to bring one across. No migration is built.

## Evidence

On the final commit, `8cd6ff5`:

```text
$ uv run ruff check
All checks passed!

$ uv run pytest -q
....................                                                     [100%]
596 passed in 19.08s
```
