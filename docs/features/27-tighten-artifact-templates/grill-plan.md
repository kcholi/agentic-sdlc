# Grill: tighten-artifact-templates

Grills plan.md.

## Rounds

| Round | Stage | Reviewer | Status | Note |
| --- | --- | --- | --- | --- |
| 1 | grill-plan | zoom-out | ran | |
| 1 | grill-plan | critic | ran | |
| 1 | grill-plan | readiness | ran | |
| 2 | grill-plan | zoom-out | ran | |
| 2 | grill-plan | critic | ran | |
| 2 | grill-plan | readiness | ran | |
| 3 | grill-plan | zoom-out | ran | |
| 3 | grill-plan | critic | ran | |
| 3 | grill-plan | readiness | ran | |

## Branches

### P1 Batch 1 adds a fourth R29 test that batch 2's tests already cover
- status: resolved
- severity: nit
- reviewer: zoom-out
- round: 1
- targets: plan.md batch 1, tests (`test_document_text_replaces_bytes_it_cannot_decode`) and step 3 (`document_text()`)
- why: The spec's Testing section asks for three R29 tests, and batch 2 already has all three: `test_a_document_that_is_not_utf8_is_still_checked`, `test_a_document_that_is_not_utf8_and_has_no_marker_is_accepted` and `test_advance_warns_on_a_draft_that_is_not_utf8`. They test `document_text()` through `accept()` and `cmd_advance()`, which are its only callers. The batch 1 unit test exists only because `document_text()` is added in batch 1, a batch before anything calls it.
- recommendation: Add `document_text()` in batch 2, where `accept()` and `cmd_advance()` first call it, and drop `test_document_text_replaces_bytes_it_cannot_decode`. Batch 1 then covers only `open_decisions()`.
- resolution: document_text() moves to batch 2, where accept() and cmd_advance() first call it; batch 1's separate document_text test is dropped, since batch 2's three R29 tests cover it.
- applied: yes

### P2 Batch 3's twelve template tests could be one parametrized table
- status: rejected
- severity: nit
- reviewer: zoom-out
- round: 1
- targets: plan.md batch 3, tests R2, R3 and R5 to R8, R10 to R12
- why: Most of the new tests in batch 3 have the same body: find a section of a template with `section()` and check that it holds a list of phrases. Only the three heading-order tests (R1, R4, R9) and the R11 exact-`None.`-line check differ. Batch 1 already uses this table pattern for `test_open_decisions`, with a module-level `CASES` dict and `ids`.
- recommendation: Replace the phrase tests with one `test_a_template_section_holds_its_guidance`. Parametrize it over `(requirement, template, heading, phrases)`, with the requirement number as the id. Keep the three heading-order tests and the `None.` line check as their own tests.
- stance: decline
- resolution: nit: declined with the others

### P3 Five batch 3 phrase tests look for phrases that the plan's own template text splits across two lines
- status: resolved
- severity: blocker
- reviewer: readiness
- round: 1
- targets: plan.md batch 3, the tests for R5, R6, R8, R10 and R11 against the template text in step 2 (templates/spec.md, templates/plan.md)
- why: `section()` returns the raw text between headings, and the plan never says to join wrapped lines. Five of the phrases the tests look for are broken by a line break in the comment text that step 2 gives: "Never\nreuse" (R5), "command\noutput" (R6), "Must not\nchange" (R8), "Acceptance\ncriterion" (R10) and "replaces\n`None.`" (R11). These five tests stay red after step 2, so batch 3 can't reach green as written.
- recommendation: Re-wrap those comment lines so each phrase sits on one line, or have `section()` (or the tests) join whitespace with `" ".join(text.split())` before checking, and say which one.
- stance: fix
- resolution: section() now collapses each run of whitespace to one space before the phrase checks, so wrapped comments match; the R11 None. check reads the raw lines between ## Departures and ## How to revert.
- applied: yes

### P4 The anchor for the build skill's new "A departure" block is itself a bullet of the list
- status: resolved
- severity: nit
- reviewer: readiness
- round: 1
- targets: plan.md batch 4 step 3, fourth sub-bullet; skills/build/SKILL.md step 3, line 54 "- For a batch marked `after`, write its tests now."
- why: The plan says to add the block "After the bullet list, before 'For a batch marked `after`'". In the skill, that text is the last bullet of the same list, not a paragraph after it, so the two parts of the instruction point to different places.
- recommendation: Say "after the bullet that starts 'For a batch marked `after`', before the paragraph 'If the work turns out bigger or riskier'".
- resolution: The build skill's A departure block goes after the bullet 'For a batch marked after', before the paragraph 'If the work turns out bigger or riskier'.
- applied: yes

### P5 The R4 and R9 heading tests don't say what they assert
- status: resolved
- severity: nit
- reviewer: readiness
- round: 1
- targets: plan.md batch 3 Tests, `test_the_spec_template_has_its_nine_sections_in_order` and `test_the_plan_template_has_its_seven_sections_in_order`
- why: Both are listed only as "proves R4" and "proves R9". The R1 test spells out its assertion, and only by analogy do these two compare `headings()` with the spec's Contracts lists.
- recommendation: State it: `headings("spec.md")` equals the nine Contracts headings in order, and `headings("plan.md")` equals the seven.
- resolution: The R4 and R9 tests say they compare headings() with the nine and seven Contracts headings, in order.
- applied: yes

### P6 "The comment under the first line" of the plan template is under line 3, not line 1
- status: resolved
- severity: nit
- reviewer: readiness
- round: 1
- targets: plan.md batch 3 step 2, the templates/plan.md bullet; templates/plan.md lines 1-6
- why: Line 1 is `# Plan: <title>`. The comment the plan means is at lines 5-6, under the `Issue #<number>...` line. Only one comment is near the top, so the meaning can be worked out. The same code block also holds both the new comment and the Context section, and the builder has to split it.
- recommendation: Say "replace the comment at lines 5-6, under the `Issue #` line, with the first comment below, then insert the `## Context` section after it, before `## What was found`".
- resolution: The plan-template step names the comment under the Issue line (lines 5 and 6), and says where each part of the two blocks goes.
- applied: yes

### P7 After the grill, a marker refusal sends the grill skill to `sdlc grill next`, which has nothing open
- status: resolved
- severity: major
- reviewer: critic
- round: 1
- targets: plan.md batch 4 (no change to skills/grill/SKILL.md); skills/grill/SKILL.md lines 144-149; spec.md D3 and the R21 warning text
- why: A draft with a marker goes to its grill through `sdlc advance`, and the warning says "The grill can help settle them". No reviewer or grill step is told to look for the marker. When the grill settles, `sdlc accept plan` refuses, and grill/SKILL.md line 149 says "If the command refuses, it lists what is still open. Go back to `sdlc grill next`". But the grill has no open branch, so the agent loops or stalls. This refusal is new in this ticket, so the existing text is now wrong.
- recommendation: Have batch 4 add one sentence to skills/grill/SKILL.md section 6: a refusal for open decisions means settling each listed line with the author, not going back to `sdlc grill next`. Or record in Decisions why the grill skill stays unchanged.
- stance: fix
- resolution: Batch 4 also changes skills/grill/SKILL.md section 6: a refusal for open decisions is settled with the author and the document edited, not by going back to sdlc grill next. New test and PD6 record why the grill skill changes though the spec names only three skills.
- applied: yes

### P8 No test checks that a fence ignores a closing run shorter than its opening run
- status: resolved
- severity: nit
- reviewer: critic
- round: 1
- targets: plan.md batch 1 CASES; spec.md R15 ("at least as long as the opening run")
- why: Every fence case closes with a run that is equal to or longer than the opener (FENCES lines 1/4, tilde-fence). An implementation that closes on any run of three or more would pass every case. Yet a four-backtick fence around a three-backtick one is common in these documents; this plan does it at lines 418-447. Nor does any case test that a tilde run fails to close a backtick fence.
- recommendation: Add a case such as "````\n```\n[NEEDS DECISION]\n````\n[NEEDS DECISION] after" that expects only line 5, and one where `~~~` sits inside a backtick fence.
- resolution: Two fence cases added: a shorter run inside a four-backtick fence, and a tilde run inside a backtick fence.
- applied: yes

### P9 No test proves that `sdlc advance` stays silent on a draft with no marker
- status: resolved
- severity: nit
- reviewer: critic
- round: 1
- targets: plan.md batch 2 Tests (R21); tests/test_accept.py::test_the_advance_command_moves_a_draft_to_its_grill
- why: The existing advance test doesn't check stderr. An implementation that prints the warning header with an empty list would pass every listed test, and that breaks spec Out of scope "behaviour ... for a document without the marker" must not change.
- recommendation: In batch 2, assert that "holds open decisions" is not on stderr when `sdlc advance` runs on a clean draft.
- resolution: Batch 2's Mark, step 5 and PD4 now count four tests that pass before the code, including the new silent-advance test.
- applied: yes
- reopened: The fix added a fourth after-the-code test, but batch 2's Mark, step 5 and PD4 still say three.

### P10 Two refusal tests don't give the document text they assert on
- status: resolved
- severity: nit
- reviewer: critic
- round: 1
- targets: plan.md batch 2, test_the_accept_command_prints_the_refusal and test_the_plan_refusal_says_a_plan_cannot_defer
- why: The first test expects stderr to start with "...\n line 2: ", but the plan never says what `plan.md` holds. The second test doesn't say whether it calls `accept()` or `refusal()`, or with what text. Two builders would write different tests.
- recommendation: Name the text, for example the `"# doc\n[NEEDS DECISION] which one?\n"` used by test_an_open_decision_is_not_accepted, and say that both tests go through `accept.accept()` or the command.
- resolution: The plan-refusal and command-refusal tests name the document text, and say they go through accept.accept() and the command.
- applied: yes

### P11 The new Context, Departures and Requirements comments are three lines long, against the two-line limit
- status: rejected
- severity: nit
- reviewer: critic
- round: 1
- targets: plan.md batch 3 step 2 (lines 340-342, 375-377, 383-385); intent.md Constraints "a one- or two-line comment"; spec.md Approach "Templates"
- why: The intent and the spec both cap section guidance at one or two lines. Three of the new comments wrap to three lines at about 100 characters. The limit depends on wrap width, so two readers would judge it differently.
- recommendation: Trim the comments to two lines. Or state the width the limit assumes.
- stance: decline
- resolution: nit: declined with the others

### P12 The new plan template drops the tier 1 "keep one batch" guidance
- status: resolved
- severity: nit
- reviewer: critic
- round: 1
- targets: plan.md batch 3 step 2, the plan template's top comment (lines 369-371); templates/plan.md lines 5-6
- why: The old comment says a tier 1 plan keeps one batch. The replacement only says to drop the spec link and fill in Context. The spec's tier table still says tier 1 is "A plan of one batch".
- recommendation: Keep "and keep one batch" in the new top comment.
- resolution: The plan template's tier 1 comment keeps 'keep one batch'.
- applied: yes

### P13 `str.splitlines()` splits on more than line endings, so some line numbers won't match an editor's
- status: resolved
- severity: nit
- reviewer: critic
- round: 1
- targets: plan.md PD5; batch 1 `open_decisions()`
- why: `splitlines()` also splits on \x0b, \x0c, \x1c-\x1e, \x85, U+2028 and U+2029. A document with a form feed or a U+2028 gets line numbers in the refusal that don't match the editor. The decision gives no reason for preferring this to `split("\n")` with each line's trailing "\r" removed, which also handles CRLF.
- recommendation: Use `text.split("\n")` and strip a trailing "\r" from each line. Or say in PD5 why the extra separators are acceptable.
- resolution: open_decisions() splits on newline and removes a trailing carriage return; PD5 says why, and a form-feed case is added.
- applied: yes

### P14 The "list-fence" case in batch 1's CASES is 128 characters long, so `uv run ruff check` fails on E501
- status: resolved
- severity: nit
- reviewer: readiness
- round: 2
- targets: plan.md batch 1, Tests (the CASES block, "list-fence" entry) and step 4; pyproject.toml [tool.ruff] line-length = 120, select includes "E"
- why: Copied as written, the line ` "list-fence": ("- item\n\n ```\n [NEEDS DECISION]\n ```\n[NEEDS DECISION] after", [(6, "[NEEDS DECISION] after")]),` is 128 characters. Ruff's E501 has no auto-fix for it. Step 4 does say to fix what ruff reports, but by then step 1 has already committed the test in the red working commit. "tilde-in-backticks" comes to 119, one under the limit.
- recommendation: Show the "list-fence" entry wrapped in the plan, for example with the expected list on its own line, so the red commit already passes ruff and step 4 has nothing to fix.
- resolution: The list-fence case is wrapped over four lines, under ruff's 120-character limit.
- applied: yes

### P15 The "silent on a clean draft" test is listed under batch 2's red tests, but it passes today
- status: resolved
- severity: nit
- reviewer: readiness
- round: 2
- targets: plan.md batch 2, "Tests, red first" (test_the_advance_command_is_silent_on_a_clean_draft) and step 1
- why: Step 1 says to pass one `--test` "for each red test above". This test is one of the bullets in that list. `build.red()` refuses any test command that passes. The bullet itself does say "step 5 writes it", so there is only one sensible reading.
- recommendation: Move this test into the "Tests, after the code (step 5)" list, next to the other three.
- resolution: The silent-advance test moves into the after-the-code list, and step 5 counts it there.
- applied: yes

### P16 Batch 3's instruction for the plan template's Departures section names it twice
- status: resolved
- severity: nit
- reviewer: readiness
- round: 2
- targets: plan.md batch 3, step 2, the `templates/plan.md` bullet; templates/plan.md (lines 36-42: `## Decisions`, `## How to revert`)
- why: The sentence reads "Add the Departures section in the second block and the Departures section between `## Decisions` and `## How to revert`". It means one section, placed between Decisions and How to revert, and that position matches the R9 order. The duplicated phrase still has to be worked out.
- recommendation: Reword it as "Add the Departures section of the second block between `## Decisions` and `## How to revert`."
- resolution: The batch 3 instruction names the Departures section once, with its place.
- applied: yes

### P17 test_the_plan_refusal_says_a_plan_cannot_defer has two cases, and the plan doesn't say how to structure them
- status: resolved
- severity: nit
- reviewer: readiness
- round: 2
- targets: plan.md batch 2, Tests, test_the_plan_refusal_says_a_plan_cannot_defer; tests/test_accept.py put()
- why: The test checks tier 1 / `plan` and tier 2 / `intent`. The plan doesn't say whether to parametrize it or to call `put()` twice on the same `feature` folder. Both work: `put()` overwrites status.yaml and commits with `git add .`. Every other multi-case test in the plan says "Parametrize it over ...".
- recommendation: Say "Parametrize it over `(1, "plan", <plan ending>)` and `(2, "intent", <other ending>)`".
- resolution: The plan-refusal test is parametrized over its two cases.
- applied: yes

### P18 The review-stage R27 test accepts the plan, but the spec's Testing section says it accepts a changed spec
- status: resolved
- severity: nit
- reviewer: readiness
- round: 2
- targets: plan.md batch 2, test_a_later_acceptance_outside_build_ignores_working_commits; spec.md Testing, R27 bullet ("A second test makes a working commit at the `review` stage and accepts a changed spec")
- why: The plan's test uses `building(feature)` at tier 1 and accepts `plan`. Tier 1 has no spec, so it can't follow the spec's text as written. Either version proves R27's stage limit. The builder may still wonder which one is meant.
- recommendation: State the departure from the spec's Testing text in the bullet, or use `building(feature, tier=2)` with an accepted spec, as the spec-during-a-batch test does.
- resolution: The review-stage R27 test now accepts a changed spec at tier 2, as the spec's Testing section says.
- applied: yes

### P19 The partial revert in "How to revert" leaves the test suite failing
- status: resolved
- severity: major
- reviewer: critic
- round: 2
- targets: plan.md "How to revert", bullet 2; batch 3, `test_a_template_names_the_marker_only_in_code`
- why: Batch 3 adds `from sdlc import accept` to `tests/test_templates.py`, and its R28 test calls `accept.open_decisions()`. Batch 1 adds that function. If someone reverts only batch 2 and then batch 1, as bullet 2 says, the R28 test fails with an AttributeError and `uv run pytest -q` fails. The batch 4 build skill would also still say "`sdlc accept` refuses at the build stage while the batch has a working commit", and after the revert that is untrue.
- recommendation: Say that undoing only the code also means reverting batch 3's R28 test, or deleting it. Either list the skill sentences that go stale, or say that undoing only the code isn't supported and the whole ticket is reverted.
- stance: fix
- resolution: How to revert now says the ticket is reverted as a whole, and why a code-only revert would leave the R28 test and the build skill wrong.
- applied: yes

### P20 Copying "the first R27 test" into the order test gives a test that can never pass
- status: resolved
- severity: major
- reviewer: critic
- round: 2
- targets: plan.md batch 2, `tests/test_build.py::test_the_guard_runs_before_the_marker_check` (line 172), which refers to `test_a_later_acceptance_waits_for_the_green_commit` (line 170)
- why: The first R27 test ends by running `sdlc batch green`, then `ok("accept", "plan", cwd=repo)`. Line 172 says the new test "is the first R27 test, with `[NEEDS DECISION] x` appended". A builder who copies it whole keeps that last step. The marker is still in `plan.md`, so after the code exists the final `sdlc accept plan` is refused with "holds open decisions" and the test fails. It is a red test, so the build skill doesn't let the builder edit it, and the batch can't go green without a departure.
- recommendation: Say that this test stops after the refused `sdlc accept plan`: it checks the exit code, the R27 message and that "holds open decisions" is absent. Say that it doesn't run `sdlc batch green` or the second acceptance.
- stance: fix
- resolution: The order test says where it stops: one refused sdlc accept plan, checking exit code 1, the R27 message and no open-decision message; no batch green and no second acceptance.
- applied: yes

### P21 No test that a refused acceptance succeeds once the marker is removed, or that a first acceptance checks the stage before the marker
- status: resolved
- severity: nit
- reviewer: critic
- round: 2
- targets: plan.md batch 2 tests; spec.md Failure handling bullet 4, and R20 checks 3 and 4 on a first acceptance
- why: Failure handling says the stage, the hashes and the grill records stay as they were after a refusal, and that running the command again after the fix succeeds with no other step. No listed test removes the marker and accepts again, and none checks that the grill record is unchanged. The only order test for checks 3 and 4 covers a later acceptance. A first acceptance at the wrong stage, with the marker in the document, has no test. The plan gives the code exactly, so the risk is low. That is why this is a nit.
- recommendation: In `test_an_open_decision_is_not_accepted`, after the refusal, rewrite the document without the marker and assert that `accept()` moves the stage. Add one case of a first acceptance at the wrong stage with the marker, and expect the stage message.
- resolution: The open-decision test removes the marker after the refusal and accepts again; a new test shows a first acceptance at the wrong stage gives the stage message before the marker message. Counts in Mark, step 5 and PD4 updated.
- applied: yes

### P22 The R18/R19 refusal test's parameters leave out the stage it expects after the fix
- status: resolved
- severity: nit
- reviewer: readiness
- round: 3
- targets: plan.md batch 2, Tests, `tests/test_accept.py::test_an_open_decision_is_not_accepted`; checked against `tests/test_accept.py::test_accepting_moves_to_the_tiers_next_stage`
- why: The test is parametrized over `(tier, stage, artifact, accepted)`. Its last step must check the stage after acceptance "as `test_accepting_moves_to_the_tiers_next_stage` expects". That test keeps the expected stage in a fifth `after` column, which this tuple doesn't have, and `tests/test_accept.py` doesn't import `tiers`.
- recommendation: Add the `after` column to the four cases (`build`, `spec`, `plan`, `build`), so the parameters read `(tier, stage, artifact, accepted, after)`.
- resolution: test_an_open_decision_is_not_accepted gains an after column (build, spec, plan, build), and its last step checks the stage moves to it.
- applied: yes

### P23 A test that passes today is listed under "Tests, red first"
- status: resolved
- severity: nit
- reviewer: readiness
- round: 3
- targets: plan.md batch 2, Tests (red first) bullet `test_a_first_acceptance_checks_the_stage_before_the_marker`, and step 1 ("one `--test` for each red test above")
- why: The bullet sits in the red-first list but says the test passes today and step 5 writes it. Step 1 then tells the builder to pass a `--test` for "each red test above". If the builder reads that literally, `sdlc batch red` refuses, because `build.red()` rejects any test that passes.
- recommendation: Move the bullet into the "Tests, after the code (step 5)" list with the other four, so the red list holds only tests that fail today.
- resolution: test_a_first_acceptance_checks_the_stage_before_the_marker moves into the after-the-code list; step 5 counts five.
- applied: yes

### P24 open_decisions() can skip a marker that a viewer shows as plain text, which goes against the guarantee in spec D6 and the Risks section
- status: resolved
- severity: nit
- reviewer: critic
- round: 3
- targets: plan.md batch 1 step 3 (`_PREFIX`, the `if fence:` branch); spec.md D6 ("never skip one that a viewer shows as text") and the Risks bullet "A marker hidden after an unclosed fence is skipped"
- why: Take the text "- Step:\n ```sh\n run x\n[NEEDS DECISION] which flag?". Line 2 opens a fence after the prefix " ", and nothing closes it, so line 4 is skipped. A CommonMark viewer ends the list item at the unindented line 4, which closes the fence, so it shows the marker as plain text. The same happens after a fence indented 4 or more spaces outside a list, which a viewer renders as an indented code block. So the refused marker gets through acceptance. The Risks bullet's protection ("the rendered document shows that text as code") doesn't apply here, because the rendering looks normal. It is a nit only because it needs a fence that is unclosed or over-indented.
- recommendation: Either add a CASES entry that pins this known gap and say it in PD5 or the What-was-found section, or note it as a departure against D6 so the spec's guarantee is narrowed. Don't leave the claim as it stands.
- resolution: A list-unclosed-gap case pins the behaviour, and What was found records the gap. The accepted spec's D6 and Risks now name the exception: a fence opened in a list item and never closed skips a marker a viewer shows as text. The spec is to be accepted again.
- applied: yes

### P25 The PD6 grill-skill text lets a decision made at acceptance enter the accepted document without review, and gives no reason for this
- status: resolved
- severity: nit
- reviewer: critic
- round: 3
- targets: plan.md batch 4 step 5 (new grill skill sentence) and PD6; skills/grill/SKILL.md section 6 ("the document changed: the fixes need checking. Start another round")
- why: When `sdlc accept` refuses with open decisions after the grill has settled, the new text says to settle each line, edit the document and accept again: "not a grill branch, and needs no `sdlc grill apply`". Settling a `[NEEDS DECISION]` is a design choice. Here it goes into the accepted spec or plan with no reviewer round and no `Grill:` commit. Section 6 of the same skill sends any other post-finding change back for another round. PD6 only explains why the agent avoids looping on `sdlc grill next`. It doesn't say why skipping review of the new decision is acceptable, when the plausible alternative was to record it with `sdlc grill add` and walk it like any other branch. This concerns the settled P7 fix itself.
- recommendation: State the trade-off in PD6: either say that the author's word at acceptance is enough for these decisions, or have the skill record each settled line as a grill branch, or start another round when a settled decision changes Requirements, Contracts or Decisions.
- resolution: PD6 says why a decision settled at acceptance needs no new grill round: the author decides each line and sdlc accept records their word; recording each as a branch is the rejected alternative.
- applied: yes
