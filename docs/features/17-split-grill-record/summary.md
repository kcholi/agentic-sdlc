# Summary: One grill record per document: split grill.md by stage

Issue #17. As of 2026-11-16.

## What was built

- **Batch 1, `feat(grill): one record per grilled document`.**
  - Each grill stage now keeps its own record: `grill-spec.md` at the `grill-spec` stage and `grill-plan.md` at `grill-plan`. Each record counts its own rounds and numbers its findings with its own letter: `S1`, `S2`… for the spec, `P1`, `P2`… for the plan.
  - A folder that already holds the old single `grill.md` keeps using it, unchanged.
  - The code that decides which file a stage uses is `grill.record_path`, called by `sdlc grill` and `sdlc accept`.
  - A new record has a line under its title naming the document it grills.
  - An error from an unreadable record now starts with the file's name.
- **Batch 2, `docs!: one grill record per grilled document`.** The grill and ship skills, `templates/agents-block.md`, `CLAUDE.md`, `REVIEW.md` and `docs/design.md` now describe the per-stage records and the `S`/`P` ids, and say that an old `grill.md` is still used where it exists.

## What changed from the plan

- **Two tests strengthened during the red step.** `test_a_plan_grill_counts_its_own_rounds` and `test_status_takes_each_stages_own_round` passed against the old code, because the old code ignored `grill-spec.md` entirely. Each now also checks that the plan round went into `grill-plan.md`, so it fails on the old code. The author agreed to the change, and the plan was changed and accepted again (`docs(plan): accept the changed plan`).
- **Four old-record tests are guards, not red tests.** They check behaviour the old code already has, so they passed before the change. The plan's single parametrised test became two functions, `test_a_legacy_record_is_used_at_both_stages_spec` and `test_a_legacy_record_is_used_at_both_stages_plan`. These two, `test_apply_commits_a_legacy_record` and `test_legacy_record_wins_over_a_new_one` were committed with the red tests but not run as red. The plan says so.
- **One red test line reformatted.** The `OTHER` mapping in `tests/test_accept.py` was wrapped over several lines to pass `ruff check` (line length). Its values are unchanged.

## Flags

- **Breaking change:**
  - New tickets write `grill-spec.md` and `grill-plan.md`, with `S`/`P` finding ids and `Grill: S1` / `Grill: P1` commit footers, in place of `grill.md` with `G` ids.
  - A folder with an old `grill.md` keeps using it for both stages, including its shared round count.
  - The skills and the template are under `breaking_paths`, and batch 2's commit carries `!` and a `BREAKING CHANGE:` footer.
- **Bypasses:** none.
- **Deferred grill branches:** none. The plan grill ran three rounds and raised 16 findings (G1–G16: 5 majors, 11 nits). All 16 were fixed. This ticket's own record is the old `grill.md`, because the split didn't exist yet when it ran.
- **Not changed:** `grill.fix_commit` still finds a fix's commit by searching the whole repo's history for its `Grill: <id>` footer. So ids from different tickets can still collide there. This was out of scope in the spec.

## Evidence

Run on `8e0d5be`:

```text
$ uv run ruff check
All checks passed!

$ uv run pytest -q
566 passed in 15.85s
```
