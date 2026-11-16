# Plan: sdlc next sends a triaged tier-0 branch back to triage

Issue #30. As of 2026-11-16. Builds [spec.md](spec.md).

## What was found

- `cmd_start` in `sdlc/cli.py` already builds the tier-0 `status.yaml` data (`status.new(...)`) before it returns early at `if args.tier == 0:`. Removing that early return is enough for R1: the lines after it make the folder, set the stage with `tiers.next_stage(0, "triage")`, which is `build`, save the file and print `folder:` and `stage:`.
- `cmd_next`, `session.summary` (behind `sdlc status`), `_sync_labels`, `build.green` and `gate.decide` all work from `status.yaml` alone and have no tier-0 exception. So R2 to R5 and R10 need no code once the file exists.
- `cmd_ship` requires `summary.md` at every tier, commits `["summary.md", status.FILE]` with `docs: summary of the work`, and prints `shipped: the gates pass, the summary is committed, ...`. These three are the only tier-0 changes in ship.
- `tests/test_worktree.py::test_start_at_tier_zero_makes_a_branch_and_no_folder` asserts the old behaviour and contradicts R1. It is replaced.
- `sdlc start` only asks GitHub about the issue when `require_ticket` is true, which defaults to false, so tests can run `sdlc start --tier 0` offline.
- `skills/**` is in `breaking_paths`, so batch 2's commit must be marked breaking.

## Batches

### Batch 1: tier 0 gets a status file, and ship takes it without a summary

- **Mark:** red-first
- **Files:**
  - `sdlc/cli.py`: in `cmd_start`, delete the `if args.tier == 0:` block (the `folder: none` print and its `return 0`). In `cmd_ship`, handle tier 0 as below.
  - `tests/test_tier_zero.py`: new, all the tests listed below except R8's.
  - `tests/test_worktree.py`: delete `test_start_at_tier_zero_makes_a_branch_and_no_folder`. R1's test in the new file replaces it.
  - `tests/test_build.py`: `at_review` gains a `tier: int = 1` parameter, passed through to `building(feature, gates=..., tier=tier)`; `test_ship_needs_the_summary` is parametrized over `tier` in `[1, 2, 3]`.
- **Tests:** all in `tests/test_tier_zero.py` unless named otherwise.
  - Helpers, at the top of the file: `ROOT`, `SDLC`, `sdlc(*args, cwd)`, `ok(*args, cwd)`, `count(repo)` and `working(repo, name)`, each copied from `tests/test_build.py`; `git` is imported from `tests.conftest`, as `tests/test_build.py` does. `tier_zero(repo, gates=["true"]) -> Path` writes `.claude/sdlc.yaml` with those gates, commits it as `chore: settings`, runs `ok("start", "--ticket", "34", "--slug", "typo", "--tier", "0", "--reason", "a typo", cwd=repo)`, commits the folder's `status.yaml` as `docs: triage as tier 0\n\nRefs: #34`, and returns `repo / "docs" / "features" / "34-typo"`. `to_review(folder)` loads the status, sets the stage to `review`, saves it, and commits it as `docs: built\n\nRefs: #34`. Every test that runs `sdlc next`, `sdlc batch green --last` or `sdlc ship` takes the `gh` fixture from `tests/conftest.py`, so none of them calls the real `gh`.
  - `test_start_at_tier_zero_makes_a_folder_with_only_status` proves R1: on the bare `repo` fixture, with no settings file and not through the helper (so nothing is committed), run `sdlc("start", "--ticket", "34", "--slug", "typo", "--tier", "0", "--reason", "a typo", cwd=repo)`; the folder's only entry is `status.yaml`; `tier` is 0, `stage` is `build`, `tier_reasons` is `["a typo"]`; stdout holds the folder's path and `stage: build`.
  - `test_next_on_a_tier_zero_branch_names_build` proves R2: uses the `gh` fixture; stdout holds `tier: 0`, `stage: build` and `skill: sdlc:build`.
  - `test_next_on_a_tier_zero_branch_at_review_names_ship` proves R3: `to_review`, then stdout holds `stage: review` and `skill: sdlc:ship`.
  - `test_status_on_a_tier_zero_branch_gives_tier_and_stage` proves R4: `sdlc status` stdout holds `issue #34`, `tier 0` and `stage build`, and not `no ticket folder`.
  - `test_the_last_batch_at_tier_zero_moves_it_to_review_without_a_plan` proves R5: write `fixed.txt`; `ok("batch", "green", "--batch", "1", "--message", "docs: fix a typo", "--last")`; the stage is `review`; the commit count rose by one; there is no `plan.md` in the folder.
  - `test_ship_at_tier_zero_needs_no_summary` proves R6: uses `gh`; `to_review`; write `pr-body.md` outside the folder; `ok("ship", "--pr-body", "pr-body.md", "--no-push")`; the stage is `done`; the last commit's first line is `docs: ship the tier-0 work`; it changes only `docs/features/34-typo/status.yaml`; `["pr", "ready", "34-typo"]` is among the `gh` calls; stdout holds `shipped: the gates pass, and the PR is ready for the author` and not `summary`.
  - `test_ship_at_tier_zero_commits_a_summary_that_is_there` proves R6: uses `gh`; `to_review`; write `summary.md` in the folder; `ok("ship", "--no-push")`; the last commit changes exactly `docs/features/34-typo/status.yaml` and `docs/features/34-typo/summary.md`; `git status --porcelain` is empty.
  - `test_ship_at_tier_zero_refuses_before_review` proves R7: at `build`, `sdlc ship --no-push` exits 1 and stderr holds `review`.
  - `test_ship_at_tier_zero_refuses_working_commits` proves R7: `to_review`; a working commit as made by `working()` in `tests/test_build.py` (`test: wip a.txt` with a `Working: wip` footer); `sdlc ship --no-push` exits 1 and stderr holds `working commit`.
  - `test_ship_at_tier_zero_refuses_a_failing_gate` proves R7: uses `gh`; `tier_zero(repo, gates=["echo broke >&2; exit 2"])`; `to_review`; `sdlc ship --no-push` exits 1; stderr holds `broke`; the stage is still `review`; `gh()` is `[]`.
  - `test_retier_raises_a_tier_zero_ticket_to_plan` proves R15: after `tier_zero`, `ok("retier", "--tier", "1", "--reason", "it grew")`; stdout holds `stage: plan` and `owed: plan`; the status has tier 1 and stage `plan`.
  - `test_next_on_a_numbered_branch_with_no_folder_points_at_triage` proves R9: `git switch -c 34-typo` with no folder; stdout holds `stage: none` and `skill: sdlc:triage`. It passes before the code, so it is written in the green step.
  - `test_the_gate_leaves_tier_zero_open` proves R10: parametrized over `stage` in `["triage", "build"]`; after `tier_zero`, load the status, set that stage, save it; `gate.decide(repo, repo / "src" / "app.py", session_id="s1").blocked` is false. The `triage` case is what guards the gate's `data["tier"] == 0` clause, since `build` is open at every tier. Passes before the code; written in the green step.
  - `tests/test_build.py::test_ship_needs_the_summary[1|2|3]` proves R8. Passes before the code; changed in the green step.
- **Steps:**
  1. Red: write `tests/test_tier_zero.py` with the helpers and the R1 to R7 and R15 tests. Delete the old tier-zero start test from `tests/test_worktree.py`. Before the code, the tests from R2 to R7 and R15 are expected to error inside `tier_zero`, because `sdlc start --tier 0` makes no folder and the helper's `git add` of `status.yaml` fails. That is the missing behaviour, not a broken test. Record them with `sdlc batch red --batch 1`, one `--test "uv run pytest -q tests/test_tier_zero.py::<name>"` per test, and `--path tests/test_tier_zero.py --path tests/test_worktree.py`.
  2. In `cmd_start`, delete the tier-0 early return.
  3. In `cmd_ship`, set `tier_zero = data["tier"] == 0`. Check for `summary.md` only when not `tier_zero`. Commit `["summary.md", status.FILE]` at every tier; `accept._commit` already leaves out a name whose file doesn't exist, so at tier 0 a missing `summary.md` is skipped and a present one is committed. The message is `"docs: ship the tier-0 work\n"` at tier 0 and `"docs: summary of the work\n"` otherwise. The closing line is `shipped: the gates pass, and the PR is ready for the author` at tier 0, unchanged otherwise.
  4. Add the R9 and R10 tests to `tests/test_tier_zero.py`, and the `tier` parameter in `tests/test_build.py`.
  5. Green: `sdlc batch green --batch 1 --message "fix(cli): route and ship a tier-0 ticket from its status file"`.

### Batch 2: the skills and the design say what tier 0 does

- **Mark:** none. It changes prose only: three skills and the design document. `tests/test_templates.py` already checks that each skill names only commands that exist and points only at templates that exist; it runs in the gate.
- **Files:**
  - `skills/triage/SKILL.md`, section 6: steps 1 and 2 say "Tier 1 and above"; drop that qualifier so they apply at every tier. In step 3, delete the sentence starting "For tier 0, which has no folder". The paragraph after `sdlc start` drops "for tier 1 and above" before "the folder and `status.yaml`".
  - `skills/build/SKILL.md`, section 1: after reading `plan.md`, add a paragraph headed "At tier 0". It says: there is no plan or spec; the issue says what to build (`sdlc issue view <number>`); wherever a later step says "the plan", read "the issue"; it is one batch, marked `none` unless the author asks for tests, so step 2 is skipped; the rules in step 3 about files the batch lists and departures from the plan don't apply, but if the work turns out to change the product's behaviour or goes beyond what the issue says, stop and tell the author to re-triage with `/sdlc:triage`; finish with step 4 using `--batch 1 --last`.
  - `skills/ship/SKILL.md`: in section 2, a first line: at tier 0 there is no `summary.md`, so don't write one, but still do the Evidence step: run the project's gate commands and keep their output for the PR description. In section 3, "What changed" comes from the summary, or at tier 0 from the issue and `git log` of the branch; "Testing" holds the gate commands and their output at every tier; Risk names tier 0. In section 4, add: "At tier 0 it commits `status.yaml`, and `summary.md` too if one is in the folder." In section 5, the line "what to look at first: the Risk section, and anything under Flags;" gains ", or at tier 0 the Risk section alone, since there is no summary and so no Flags". In the frontmatter `description`, "write the summary, fill in the pull request's description from the plan and the gate output" becomes "write the summary (except at tier 0), fill in the pull request's description from the plan, or at tier 0 the issue, and the gate output".
  - `docs/design.md`: the sentence "T0 needs an issue and a PR, with no folder." becomes "T0 needs an issue and a PR, and a folder that holds only `status.yaml`: no documents." In the feature-folder tree under "Feature folder and state", `status.yaml   always (T1 and up)` becomes `status.yaml   always`, and `summary.md    written at ship` becomes `summary.md    written at ship (T1 and up)`. In the decisions table, the "Order of tests and code" row's "Mandatory for T1 bug fixes, the default elsewhere" becomes "Mandatory for T1 bug fixes, the default from T1 up; T0 has no plan and no tests by default". Under "Red tests first", after "`after` and `none` each need a reason in the plan.", add: "T0 has no plan: its one batch is `none` unless the author asks for tests, and the tier is the reason, since T0 work leaves the product's behaviour unchanged."
- **Tests:** none new. R11 to R14 are prose, read in review. The existing `tests/test_templates.py` runs in the gate.
- **Steps:**
  1. Make the four edits above.
  2. Run, with the footer inside the one `--message` string after a blank line:

     ```sh
     sdlc batch green --batch 2 --last --message $'feat(skills)!: carry a tier-0 ticket through build and ship\n\nBREAKING CHANGE: triage now makes a folder and a draft PR for tier 0, and build and ship run at tier 0.'
     ```

## The gate

From `.claude/sdlc.yaml`, for each batch:

- `uv run ruff check`
- `uv run pytest -q`

## Decisions

- **One new test file, `tests/test_tier_zero.py`**, so the tier-0 path reads in one place. The alternative is to spread the tests over `test_worktree.py`, `test_build.py`, `test_gate.py` and `test_hooks.py`, next to their neighbours.
- **The tests for behaviour that already works (R8, R9, R10) are written in the green step**, because `sdlc batch red` refuses a test that passes. The alternative is to leave them out, but they guard against regressions that this change makes likely.
- **The skills commit is `feat(skills)!`**, because `breaking_paths` requires the mark. The tier-0 flow does change what triage leaves behind.
