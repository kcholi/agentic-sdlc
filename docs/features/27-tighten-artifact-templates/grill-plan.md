# Grill: tighten-artifact-templates

Grills plan.md.

## Rounds

| Round | Stage | Reviewer | Status | Note |
| --- | --- | --- | --- | --- |
| 1 | grill-plan | zoom-out | ran | |
| 1 | grill-plan | critic | pending | |
| 1 | grill-plan | readiness | ran | |

## Branches

### P1 Batch 1 adds a fourth R29 test that batch 2's tests already cover
- status: open
- severity: nit
- reviewer: zoom-out
- round: 1
- targets: plan.md batch 1, tests (`test_document_text_replaces_bytes_it_cannot_decode`) and step 3 (`document_text()`)
- why: The spec's Testing section asks for three R29 tests, and batch 2 already has all three: `test_a_document_that_is_not_utf8_is_still_checked`, `test_a_document_that_is_not_utf8_and_has_no_marker_is_accepted` and `test_advance_warns_on_a_draft_that_is_not_utf8`. They test `document_text()` through `accept()` and `cmd_advance()`, which are its only callers. The batch 1 unit test exists only because `document_text()` is added in batch 1, a batch before anything calls it.
- recommendation: Add `document_text()` in batch 2, where `accept()` and `cmd_advance()` first call it, and drop `test_document_text_replaces_bytes_it_cannot_decode`. Batch 1 then covers only `open_decisions()`.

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
- status: open
- severity: nit
- reviewer: readiness
- round: 1
- targets: plan.md batch 4 step 3, fourth sub-bullet; skills/build/SKILL.md step 3, line 54 "- For a batch marked `after`, write its tests now."
- why: The plan says to add the block "After the bullet list, before 'For a batch marked `after`'". In the skill, that text is the last bullet of the same list, not a paragraph after it, so the two parts of the instruction point to different places.
- recommendation: Say "after the bullet that starts 'For a batch marked `after`', before the paragraph 'If the work turns out bigger or riskier'".

### P5 The R4 and R9 heading tests don't say what they assert
- status: open
- severity: nit
- reviewer: readiness
- round: 1
- targets: plan.md batch 3 Tests, `test_the_spec_template_has_its_nine_sections_in_order` and `test_the_plan_template_has_its_seven_sections_in_order`
- why: Both are listed only as "proves R4" and "proves R9". The R1 test spells out its assertion, and only by analogy do these two compare `headings()` with the spec's Contracts lists.
- recommendation: State it: `headings("spec.md")` equals the nine Contracts headings in order, and `headings("plan.md")` equals the seven.

### P6 "The comment under the first line" of the plan template is under line 3, not line 1
- status: open
- severity: nit
- reviewer: readiness
- round: 1
- targets: plan.md batch 3 step 2, the templates/plan.md bullet; templates/plan.md lines 1-6
- why: Line 1 is `# Plan: <title>`. The comment the plan means is at lines 5-6, under the `Issue #<number>...` line. Only one comment is near the top, so the meaning can be worked out. The same code block also holds both the new comment and the Context section, and the builder has to split it.
- recommendation: Say "replace the comment at lines 5-6, under the `Issue #` line, with the first comment below, then insert the `## Context` section after it, before `## What was found`".
