# Grill: tighten-artifact-templates

Grills plan.md.

## Rounds

| Round | Stage | Reviewer | Status | Note |
| --- | --- | --- | --- | --- |
| 1 | grill-plan | zoom-out | ran | |
| 1 | grill-plan | critic | ran | |
| 1 | grill-plan | readiness | ran | |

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
- status: open
- severity: nit
- reviewer: zoom-out
- round: 1
- targets: plan.md batch 3, tests R2, R3 and R5 to R8, R10 to R12
- why: Most of the new tests in batch 3 have the same body: find a section of a template with `section()` and check that it holds a list of phrases. Only the three heading-order tests (R1, R4, R9) and the R11 exact-`None.`-line check differ. Batch 1 already uses this table pattern for `test_open_decisions`, with a module-level `CASES` dict and `ids`.
- recommendation: Replace the phrase tests with one `test_a_template_section_holds_its_guidance`. Parametrize it over `(requirement, template, heading, phrases)`, with the requirement number as the id. Keep the three heading-order tests and the `None.` line check as their own tests.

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
- status: open
- severity: nit
- reviewer: critic
- round: 1
- targets: plan.md batch 3 step 2 (lines 340-342, 375-377, 383-385); intent.md Constraints "a one- or two-line comment"; spec.md Approach "Templates"
- why: The intent and the spec both cap section guidance at one or two lines. Three of the new comments wrap to three lines at about 100 characters. The limit depends on wrap width, so two readers would judge it differently.
- recommendation: Trim the comments to two lines. Or state the width the limit assumes.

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
