# Grill: tier0-next-routing

Grills plan.md and spec.md together.

## Rounds

| Round | Stage | Reviewer | Status | Note |
| --- | --- | --- | --- | --- |
| 1 | grill-plan | critic | ran | |
| 1 | grill-plan | readiness | ran | |
| 2 | grill-plan | critic | ran | |
| 2 | grill-plan | readiness | ran | |
| 3 | grill-plan | critic | ran | |
| 3 | grill-plan | readiness | ran | |

## Branches

### P1 docs/design.md has two more lines that contradict R14, and the plan doesn't change them
- status: resolved
- severity: major
- reviewer: readiness
- round: 1
- targets: plan.md batch 2, Files, `docs/design.md`; checked docs/design.md lines 65-75 (the feature-folder tree)
- why: The plan changes only line 48 ("T0 needs an issue and a PR, with no folder."). The folder tree in "Feature folder and state" still says `status.yaml always (T1 and up)` (line 67) and `summary.md written at ship` (line 74). After this change, tier 0 has a `status.yaml` and ship writes no summary at tier 0. A builder told to edit only line 48 leaves the document contradicting R14, or has to decide alone whether to edit lines 67 and 74 and what they should say.
- recommendation: Add both lines to batch 2's design.md edit with their exact new text, for example `status.yaml always` and `summary.md written at ship (T1 and up)`.
- stance: fix
- resolution: Batch 2's design.md edit now also changes the folder tree: status.yaml is 'always', and summary.md is 'written at ship (T1 and up)'.
- applied: yes

### P2 How do the BREAKING CHANGE footer and the subject get into one --message for batch 2?
- status: resolved
- severity: nit
- reviewer: readiness
- round: 1
- targets: plan.md batch 2 step 2; checked sdlc/cli.py build_parser `batch --message` and sdlc/commits.py `add_refs`/`check`
- why: `sdlc batch green` takes the whole commit message in a single `--message` string and has no footer option. The footer therefore has to go into that string after a blank line. `feat(skills)!` already meets `breaking_paths` without the footer.
- recommendation: Give the literal argument, for example `--message $'feat(skills)!: carry a tier-0 ticket through build and ship\n\nBREAKING CHANGE: ...'`, or drop the footer because the `!` is enough.
- stance: fix
- resolution: Batch 2 step 2 gives the literal --message, with the BREAKING CHANGE footer after a blank line in the same string.
- applied: yes

### P3 The red tests R2 to R7 fail in the helper's setup, not at an assertion
- status: resolved
- severity: nit
- reviewer: readiness
- round: 1
- targets: plan.md batch 1 Tests (`tier_zero` helper) and step 1; checked skills/build/SKILL.md section 2 "Check why they fail"
- why: Before the code exists, `sdlc start --tier 0` makes no folder. The helper's commit of `docs/features/34-typo/status.yaml` then raises in `git add`, so every test that uses the helper errors at setup. The build skill tells the builder to fix a test that fails "for another reason", so a builder might stop here and ask.
- recommendation: Add one line to step 1: before the code, R2 to R7 are expected to error in `tier_zero` because the folder is missing, and that counts as the behaviour being missing.
- stance: fix
- resolution: Batch 1 step 1 says R2 to R7 are expected to error inside tier_zero before the code, since no folder is made, and that this is the missing behaviour.
- applied: yes

### P4 The spec gives tier 0 a folder, but the accepted intent asks for shipping "without a ticket folder"
- status: resolved
- severity: major
- reviewer: critic
- round: 1
- targets: spec.md Approach "The record" and R1, R6; intent.md Proposed outcome bullet 3
- why: The accepted intent's third outcome reads "A tier-0 PR can be shipped with `sdlc ship` without a ticket folder". The spec does the opposite: it makes the folder the record and keeps `_ticket_folder()` as a precondition for ship. The open question in the intent did allow "something `sdlc start` writes", but nothing in the spec says it is overriding that outcome line. So a reviewer checking the build against the intent will find it contradicted.
- recommendation: In the spec, say outright that the folder holding only `status.yaml` is the "marker" option from the intent's open question, and that it replaces the "without a ticket folder" wording. Or amend and re-accept the intent so the two agree.
- stance: fix
- resolution: intent.md: the ship outcome now reads 'without a summary or any other document', and the open question names the answer (a folder holding only status.yaml). spec.md: the record section says this folder is the intent's marker. The intent must be accepted again.
- applied: yes

### P5 The build skill still tells the agent to follow a plan that tier 0 doesn't have
- status: resolved
- severity: major
- reviewer: critic
- round: 1
- targets: plan.md batch 2, `skills/build/SKILL.md` edit; spec.md R12
- why: The plan only adds one paragraph to section 1. The rest of the skill still assumes a plan: the opening ("The plan is accepted"), step 3 ("Write the code the plan describes", "Don't build what the plan doesn't list", "Touch only the files the batch lists... add the file to the plan"), step 4 ("Add `--last` on the plan's final batch") and the frontmatter description ("from its accepted plan"). At tier 0 there are no listed files, so the agent will treat every file it touches as a departure, stop for the author, or create a `plan.md`.
- recommendation: Make the tier-0 paragraph say plainly that wherever a later step says "plan", tier 0 means the issue, and that the file-list and departure rules don't apply. Or edit steps 3 and 4 directly.
- stance: fix
- resolution: Batch 2's build-skill paragraph ('At tier 0') now says 'the plan' means the issue in later steps, the file-list and departure rules of step 3 don't apply, and work that changes behaviour or exceeds the issue goes back to triage.
- applied: yes

### P6 The R10 test can't tell whether the tier-0 clause in the gate works
- status: resolved
- severity: nit
- reviewer: critic
- round: 1
- targets: plan.md batch 1, `test_the_gate_leaves_tier_zero_open_at_build`; sdlc/gate.py `decide` lines 79-85
- why: At stage `build`, `status.STAGES.index(data["stage"]) >= BUILD` already opens the gate. If the `data["tier"] == 0` clause were removed, the test would still pass. So it doesn't guard the intent's constraint that the gate leaves tier-0 branches alone.
- recommendation: Also test a tier-0 status at a stage before `build`, for example by writing `stage: triage`. Or accept that R10 only covers `build` and say so.
- stance: fix
- resolution: R10 now covers a stage before build as well. Its test is parametrized over triage and build; the triage case guards the gate's tier-0 clause.
- applied: yes

### P7 The R3 and R5 tests call the real `gh` because they don't use the `gh` fixture
- status: resolved
- severity: nit
- reviewer: critic
- round: 1
- targets: plan.md batch 1, `test_next_on_a_tier_zero_branch_at_review_names_ship` and `test_the_last_batch_at_tier_zero_moves_it_to_review_without_a_plan`
- why: `cmd_next` always calls `_sync_labels`, and `batch green --last` does too. Only the R2 and R6 tests are said to use `gh`. The other two will run the developer's real `gh`, which has a 60-second timeout in `tracker.GitHub._run`. Their results then depend on the machine, and the existing `test_next_*` tests don't do this.
- recommendation: Say that every test which runs `next`, `batch green --last` or `ship` uses the `gh` fixture.
- stance: fix
- resolution: Batch 1's helpers note says every test running next, batch green --last or ship takes the gh fixture from tests/conftest.py.
- applied: yes

### P8 A `summary.md` in a tier-0 folder is left uncommitted by ship
- status: resolved
- severity: nit
- reviewer: critic
- round: 1
- targets: plan.md batch 1 step 3; spec.md R6
- why: At tier 0, ship commits only `[status.FILE]`. If a `summary.md` exists anyway (the author or the skill wrote one, or the ticket was lowered from T1 with `--lower` after one was written), it stays untracked after shipping, and the tree is dirty with the stage at `done`.
- recommendation: Say what happens in this case: either commit `summary.md` when it is present at tier 0, or state that it is ignored.
- stance: fix
- resolution: R6: at tier 0 ship also commits a summary.md that happens to be there. Step 3 passes ['summary.md', status.FILE] at every tier, relying on accept._commit skipping missing files. New test test_ship_at_tier_zero_commits_a_summary_that_is_there.
- applied: yes

### P9 The new tier-0 closing line of ship is in the plan but not in the spec, and nothing tests it
- status: resolved
- severity: nit
- reviewer: critic
- round: 1
- targets: plan.md batch 1 step 3 ("shipped: the gates pass, and the PR is ready for the author"); spec.md R6
- why: The output changes at tier 0, but no requirement or test pins it down. It can drift, or be left saying "the summary is committed", without anything failing.
- recommendation: Either add the line to R6 and assert it in `test_ship_at_tier_zero_needs_no_summary`, or drop the change.
- stance: fix
- resolution: R6 names ship's tier-0 closing line, and test_ship_at_tier_zero_needs_no_summary asserts it and that stdout doesn't mention a summary.
- applied: yes

### P10 Spec says retier now works on a tier-0 ticket, but nothing tests it
- status: resolved
- severity: nit
- reviewer: critic
- round: 1
- targets: spec.md Failure handling, "A tier-0 ticket that turns out bigger"; plan.md batch 1 Tests
- why: Tier-0 tickets can only reach `sdlc retier` once this change gives them a folder. From the code, T0 at `build` or `review` raised to T1 or T2 should move to `plan` or `intent`. But no test confirms the spec's claim, and the build skill sends authors to re-triage when work grows.
- recommendation: Add one test that runs `retier --tier 1` on a tier-0 ticket and checks that the stage becomes `plan` and `owed: plan` is printed. Or drop the claim from the spec.
- stance: fix
- resolution: New requirement R15: retier --tier 1 on a tier-0 ticket at build moves it to plan and prints 'owed: plan'. Batch 1 adds test_retier_raises_a_tier_zero_ticket_to_plan to the red tests.
- applied: yes

### P11 The ship skill's new section-4 line says tier 0 commits only status.yaml, but the code batch 1 builds also commits a summary.md if there is one
- status: resolved
- severity: nit
- reviewer: readiness
- round: 2
- targets: plan.md batch 2, Files, `skills/ship/SKILL.md` section 4; against batch 1 step 3 and spec R6; checked against sdlc/accept.py `_commit` and skills/ship/SKILL.md line 45
- why: Batch 1 step 3 keeps `["summary.md", status.FILE]` at every tier, and `accept._commit` commits any of those files that exists. So at tier 0, ship commits `summary.md` whenever one is present (R6, tested by `test_ship_at_tier_zero_commits_a_summary_that_is_there`). The skill text in batch 2 would say "only status.yaml". A builder can still write it, because section 2 tells the agent not to write a summary.
- recommendation: Give the exact sentence: "At tier 0 it commits `status.yaml`, and `summary.md` too if one is in the folder."
- stance: fix
- resolution: Batch 2's ship-skill edit adds to section 4: 'At tier 0 it commits status.yaml, and summary.md too if one is in the folder.'
- applied: yes

### P12 The R7 working-commit test points at the `working()` helper in another test module, without saying whether to import it or copy it
- status: resolved
- severity: nit
- reviewer: readiness
- round: 2
- targets: plan.md batch 1, Tests, `test_ship_at_tier_zero_refuses_working_commits`; tests/test_build.py `working(repo, name)` (line 208)
- why: `working()` is defined only in tests/test_build.py. The plan's helper list at the top of test_tier_zero.py covers `SDLC`, `sdlc`, `ok`, `tier_zero` and `to_review`, but not `working`. The commit it describes (`test: wip a.txt` with a `Working: wip` footer) has only one sensible form.
- recommendation: Add `working(repo, name)` to the helpers at the top of tests/test_tier_zero.py, copied from tests/test_build.py, or say to import it from `tests.test_build`.
- stance: fix
- resolution: The helpers list now includes working(repo, name), copied from tests/test_build.py with SDLC, sdlc and ok.
- applied: yes

### P13 The R1 test says to run `sdlc start --tier 0` "directly" but doesn't give its arguments
- status: resolved
- severity: nit
- reviewer: readiness
- round: 2
- targets: plan.md batch 1, Tests, `test_start_at_tier_zero_makes_a_folder_with_only_status`
- why: The test checks for `tier_reasons == ["a typo"]` and a folder named after ticket 34 and slug typo. That only works if the call uses the helper's arguments: `--ticket 34 --slug typo --tier 0 --reason "a typo"` on the bare `repo` fixture. The plan leaves this to be inferred.
- recommendation: Spell out the call: `sdlc("start", "--ticket", "34", "--slug", "typo", "--tier", "0", "--reason", "a typo", cwd=repo)` on the `repo` fixture, with no settings file.
- stance: fix
- resolution: The R1 test gives the exact sdlc start call on the bare repo fixture.
- applied: yes

### P14 At tier 0 the PR description's Testing section has nothing to come from
- status: resolved
- severity: major
- reviewer: critic
- round: 2
- targets: plan.md batch 2, skills/ship/SKILL.md edits (sections 2 and 3); spec.md "The skills" (ship), R13
- why: At tiers 1 to 3, the "Testing: the commands that were run and their output" heading in section 3 is filled from the Evidence step in section 2, where the agent runs the gates and pastes their output. Batch 2 tells the agent to skip all of section 2 at tier 0 and only changes where "What changed" and Risk come from. So for every tier-0 ship, Testing is either left empty or written without anything having been run. `sdlc ship` prints gate output only as stderr notes, after the description has already been written.
- recommendation: In the ship skill's tier-0 note, have the agent still run the project's gate commands and paste their output under Testing, even though `summary.md` is skipped. R13 should state where Testing comes from at tier 0.
- stance: fix
- resolution: At tier 0 the ship skill skips summary.md only; the gates are still run and their output fills Testing. R13 and the spec's ship paragraph say so; batch 2's ship-skill edit is reworded.
- applied: yes

### P15 No test that a failing gate or an unreachable GitHub at tier 0 leaves ship in the state the spec promises
- status: resolved
- severity: major
- reviewer: critic
- round: 2
- targets: spec.md "Failure handling" (first two bullets); plan.md batch 1 Tests and step 3
- why: Batch 1 changes `cmd_ship` (sdlc/cli.py lines 508-547) at the point where it checks for the summary, just before the gates run, but the tier-0 tests only cover the passing path. If the tier-0 branch of that code saved the `done` stage early or skipped `build.run_gates`, `test_ship_at_tier_zero_needs_no_summary` would still pass. The spec's promises that ship stops before changing the stage when a gate fails, and that the commit is still made when GitHub is down, are only tested at tier 1 (`test_ship_refuses_a_failing_gate` and `test_ship_goes_on_when_github_is_unreachable` in tests/test_build.py).
- recommendation: Add `test_ship_at_tier_zero_refuses_a_failing_gate` (gates `["echo broke >&2; exit 2"]` passed to `tier_zero`, then: exit 1, stage still `review`, no gh calls). Optionally add the tier-0 GitHub-unreachable case too.
- stance: fix
- resolution: R7 now covers a failing gate at tier 0 (stage stays review, no GitHub call). Batch 1 adds test_ship_at_tier_zero_refuses_a_failing_gate. The GitHub-unreachable case is left to the existing tier-1 test, since that path is shared.
- applied: yes

### P16 The helper list for tests/test_tier_zero.py leaves out `ROOT` and a commit counter, which the R5 test and `SDLC` need
- status: resolved
- severity: nit
- reviewer: readiness
- round: 3
- targets: plan.md batch 1, Tests, "Helpers" bullet and `test_the_last_batch_at_tier_zero_moves_it_to_review_without_a_plan`; checked tests/test_build.py `ROOT`, `SDLC`, `count`, and tests/conftest.py `git`
- why: In tests/test_build.py, `SDLC = ROOT / "bin" / "sdlc"` depends on `ROOT = Path(__file__).resolve().parent.parent`. The R5 test's "the commit count rose by one" is what `count(repo)` does there, but the plan copies only `SDLC`, `sdlc`, `ok` and `working`, and doesn't say to import `git` from `tests.conftest`. Only one reading makes sense, so this is not a design choice.
- recommendation: Add `ROOT` and `count(repo)` to the helpers copied from tests/test_build.py, and say that `git` is imported from `tests.conftest`, as test_build.py does.
- stance: fix
- resolution: The helpers list adds ROOT and count(repo), copied from tests/test_build.py, and says git is imported from tests.conftest.
- applied: yes

### P17 Tier-0 build defaults to `none` with no stated reason, against the red-first default in design.md and CLAUDE.md, and batch 2 doesn't reconcile them
- status: resolved
- severity: major
- reviewer: critic
- round: 3
- targets: spec.md R12 and Approach "The skills" (build); plan.md batch 2, `skills/build/SKILL.md` paragraph and `docs/design.md` edits; docs/design.md line 20 and lines 220-226 ("red-first: the default", "`after` and `none` each need a reason in the plan"); CLAUDE.md "Tests first"
- why: At tier 0 the new build-skill paragraph makes `none` the default with no reason recorded anywhere, because there is no plan to hold one. design.md still says red-first is the default at every tier and that `none` needs a written reason, and CLAUDE.md tells the agent that a batch's tests are written and seen to fail before its code. Batch 2 edits design.md only for the folder lines, so an agent on a tier-0 ticket gets two opposite instructions. A reviewer checking against design.md would also count a tier-0 batch with no tests as a breach. I chose major over nit because the accepted design document and the new skill disagree on a rule the build stage enforces.
- recommendation: Batch 2's design.md edit should add a line to "Red tests first", and to the decision row at line 20, saying that at T0 the one batch defaults to `none` and the reason is the tier itself. Or the spec should say where a tier-0 batch's mark and its reason are recorded, for example in the commit body or the PR's Testing section.
- stance: fix
- resolution: Batch 2's design.md edit also changes the 'Order of tests and code' row and adds a T0 line under 'Red tests first': the one batch is none unless the author asks for tests, and the tier is the reason. R14 covers it.
- applied: yes

### P18 Parts of the ship skill that batch 2 doesn't edit still assume a summary and a plan at tier 0
- status: resolved
- severity: nit
- reviewer: critic
- round: 3
- targets: plan.md batch 2, `skills/ship/SKILL.md` (only sections 2, 3 and 4 are edited); skills/ship/SKILL.md frontmatter description (line 3) and section 5 (line 52)
- why: Section 5 tells the agent to point the author at "anything under Flags", and Flags exist only in summary.md, which tier 0 skips. The frontmatter still says the skill writes the summary and fills the PR description "from the plan". At tier 0 the hand-over then names a section that doesn't exist.
- recommendation: Have batch 2 also qualify section 5 (at tier 0, point the author at Risk only) and the description line ("the summary, except at tier 0").
- stance: fix
- resolution: Batch 2's ship-skill edit also qualifies section 5 (Risk alone at tier 0) and the frontmatter description (no summary at tier 0; the issue in place of the plan).
- applied: yes

### P19 The way back for a tier-0 branch made before this change will collide with the old branch name or drop its commits
- status: resolved
- severity: nit
- reviewer: critic
- round: 3
- targets: spec.md "Failure handling", third bullet ("starts it again with `sdlc start` on a new branch"); sdlc/cli.py cmd_start, sdlc/worktree.py create_branch
- why: If triage proposes the same slug, `sdlc start --ticket N` runs `git switch -c N-<slug> main` on a branch that already exists and fails. With a new slug it branches from main, so any work already committed on the old tier-0 branch is left behind.
- recommendation: The spec should say to pick a new slug and pass `--base <old branch>` so the existing commits carry over, or say plainly that the old branch's work must be moved by hand.
- stance: fix
- resolution: Failure handling now gives the way back for an old tier-0 branch: sdlc start with a new slug and --base <old branch>, so the commits carry over; the old branch is deleted by hand.
- applied: yes
