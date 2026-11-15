# Grill: split-grill-record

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

### G1 The R10 round-trip check `loads(dumps(doc)) == doc` fails for an S or P record, because `prefix` takes part in `Doc` equality
- status: resolved
- severity: major
- reviewer: readiness
- round: 1
- targets: plan.md batch 1, test `test_a_new_record_says_what_it_grills` and step 3; sdlc/grill.py `Doc` and `loads`
- why: The plan adds `prefix: str = "G"` as an ordinary dataclass field and step 3 makes `loads(text, prefix="G")` default to `G`. A doc from `grill.new`/`grill.load` at grill-spec or grill-plan has prefix S or P, so `loads(dumps(doc))` comes back with G, compares unequal, and the test fails for a reason unrelated to the Grills line. The builder must choose between passing the prefix in the test and excluding prefix from comparison.
- recommendation: Say which: e.g. the test asserts `grill.loads(grill.dumps(doc), doc.prefix) == doc`, or `Doc.prefix` is declared `field(default="G", compare=False)`.
- stance: fix
- resolution: R10 round-trip check passes the prefix; Decision: the prefix comes from the file name and is never stored
- applied: yes

### G2 The grill skill edit points at "section 1", but the `grill.md` sentence is in the intro paragraph
- status: resolved
- severity: nit
- reviewer: readiness
- round: 1
- targets: plan.md batch 2, skills/grill/SKILL.md bullet; skills/grill/SKILL.md lines 3 and 10
- why: "records every finding in grill.md" is only in the frontmatter description (line 3); section 1 does not mention grill.md. The body mentions are on line 10. The plan also leaves the new body wording to the builder.
- recommendation: Name line 10 as the place to change, with its two grill.md mentions, and give the replacement sentence; or say where in the body the S/P and legacy note goes.
- resolution: names skill line 3 and line 10 and gives line 10's new text
- applied: yes

### G3 Two other mentions of `G`/`grill.md` in files the batch already touches are not listed
- status: resolved
- severity: nit
- reviewer: readiness
- round: 1
- targets: plan.md batch 1; sdlc/cli.py line 644 help text; sdlc/grill.py line 1 module docstring
- why: Both files are in batch 1, but no step updates the help text "a branch id such as G3.1" or the docstring "grill.md: the record of a grill". After the change they describe the legacy format only.
- recommendation: Add a step: the help text reads "such as P3.1", and the docstring names the per-stage records (grill-spec.md, grill-plan.md, or a legacy grill.md).
- resolution: step 9 updates the cli help text and the grill.py docstring
- applied: yes

### G4 The R9 reader test leaves out details the builder has to guess
- status: resolved
- severity: nit
- reviewer: readiness
- round: 1
- targets: plan.md batch 1, test_the_reader_takes_every_prefix; sdlc/grill.py loads and _validate
- why: _validate refuses G3.1 unless G3 is in the text, and the plan does not say whether ### G3 is included. loads does not reset current on an unmatched ### X1 line, so field lines under X1 would overwrite the previous branch.
- recommendation: State that the text includes ### G3, and that ### X1 has no field lines (or that its fields must not attach to the previous branch, if that is wanted).
- resolution: R9 test includes ### G3 and checks X1's fields don't land on G3.1; step 3 resets current on an unmatched ### line
- applied: yes

### G5 R3 is tested for the grill command at grill-plan only, not at both stages
- status: resolved
- severity: nit
- reviewer: readiness
- round: 1
- targets: plan.md batch 1, test_a_legacy_record_is_used_at_both_stages; spec.md R3
- why: The test name and R3 say both stages, but the test sets T3 grill-plan only. The grill-spec side of the legacy path is covered only through accept.
- recommendation: Parametrise over grill-spec and grill-plan, or add a grill-spec case checking grill add writes grill.md and creates no new file.
- resolution: the legacy test has a grill-spec case and a grill-plan case
- applied: yes

### G6 Batch 1 gives no commit message
- status: resolved
- severity: nit
- reviewer: readiness
- round: 1
- targets: plan.md batch 1 steps; CLAUDE.md commits rule
- why: Batch 2 names its commit; batch 1 ends at "Run the gate" with no type or message, though it changes the files new tickets write.
- recommendation: Give batch 1 its commit, e.g. feat(grill): one record per grilled document, and say whether it carries the breaking marker.
- resolution: step 11 gives batch 1's commit message, with no breaking marker, and says why
- applied: yes

### G7 The spec says a malformed record's error names the file "as today", but today it does not, and the plan does not add it
- status: resolved
- severity: major
- reviewer: critic
- round: 1
- targets: spec.md Failure handling, "Malformed record"; plan.md batch 1 step 5; sdlc/grill.py loads and load
- why: loads raises messages like "line 12: not a row of the rounds table" and load passes them on unchanged, so no error names the file. With two records per folder (and possibly a stray legacy grill.md, which wins), an author whose sdlc grill or sdlc accept fails cannot tell which file is broken. Step 5 only names the file when it is missing.
- recommendation: In step 5, have load catch GrillError from loads and re-raise it with the file name in front (e.g. "grill-plan.md: line 12: ..."), and add a test that a broken grill-plan.md gives an error naming grill-plan.md. Otherwise drop "naming the file, as today" from the spec.
- stance: fix
- resolution: load puts the file name in front of a parse error; test added; spec no longer says 'as today'
- applied: yes

### G8 Two failure cases in the spec have no test: accept with no record, and grill.md alongside a new record
- status: resolved
- severity: major
- reviewer: critic
- round: 1
- targets: spec.md Failure handling ("No record yet", "Both grill.md and a new record exist"); plan.md batch 1 Tests
- why: Nothing tests that sdlc accept spec at T3 with no grill-spec.md refuses naming grill-spec.md. Nothing tests that a folder holding both grill.md and grill-plan.md reads and writes only grill.md and leaves grill-plan.md unchanged. record_path could check the new name first and every listed test would still pass.
- recommendation: Add test_accept_with_no_record_names_the_expected_file (T3 grill-spec, no record; error contains grill-spec.md and "the grill hasn't run") and test_legacy_record_wins_over_a_new_one (both files present; a round and an add; grill-plan.md unchanged, grill.md changed).
- stance: fix
- resolution: added test_accept_with_no_record_names_the_expected_file and test_legacy_record_wins_over_a_new_one
- applied: yes

### G9 Step 4 does not say where the Grills line goes, and the R10 test expects it on line 3
- status: resolved
- severity: nit
- reviewer: critic
- round: 1
- targets: plan.md batch 1 step 4; test_a_new_record_says_what_it_grills
- why: "writes doc.grills and a blank line after the title" can be built as [title, grills, "", ...], which puts the line on line 2, while the test expects [title, "", grills, "", ...].
- recommendation: Give the exact start in step 4: # Grill: <slug>, a blank line, Grills ..., a blank line, then ## Rounds.
- resolution: step 4 gives the exact first lines: title, blank, Grills line, blank, ## Rounds
- applied: yes

### G10 The "settled" case of test_accepting_checks_the_stages_own_record cannot see the record in the commit if the record is unchanged since put
- status: resolved
- severity: major
- reviewer: readiness
- round: 2
- targets: plan.md batch 1, Tests, tests/test_accept.py::test_accepting_checks_the_stages_own_record, third bullet; tests/test_accept.py put; sdlc/accept.py _commit
- why: put saves and commits a settled record, and _commit runs git add then git commit -- <paths>, so a file unchanged since then is not in the accept commit. The plan lists three cases but does not say whether they run in sequence in one folder or each from a fresh put, nor how the stage record is changed before the settled accept. Run from a fresh put, the assertion fails.
- recommendation: Give the order: put; add an open major to the stage record and see accept refused; resolve it (record changed, uncommitted) and put an open major in the other record; accept succeeds and the commit holds the stage record but not the other.
- stance: fix
- resolution: the R11/R12 accept test is three ordered steps in one folder, so the stage record has an uncommitted change at accept
- applied: yes

### G11 The "no record" accept test needs a folder at grill-spec with no record, but put always writes one at a grill stage
- status: resolved
- severity: nit
- reviewer: readiness
- round: 2
- targets: plan.md batch 1, Tests, tests/test_accept.py::test_accept_with_no_record_names_the_expected_file; tests/test_accept.py put
- why: At any grill-* stage put calls grill.save, which writes grill-spec.md, so "no record in the folder" needs the file deleted or another setup; the plan says neither.
- recommendation: Say: after put(feature, 3, "grill-spec", accepted=["intent"]), delete grill-spec.md (or build the status without put).
- resolution: the no-record test deletes grill-spec.md after put
- applied: yes

### G12 The accept-test fixture still builds G-prefixed records with no Grills line inside the new files
- status: resolved
- severity: nit
- reviewer: critic
- round: 2
- targets: plan.md batch 1, Files, tests/test_accept.py put; tests/test_accept.py line 22
- why: put keeps building grill.Doc(title="build mode"), whose prefix defaults to G and grills is empty, so grill-spec.md and grill-plan.md in the accept tests are in the legacy layout and any finding added is G1. "Accept is refused naming its id" then never checks that an S/P id reaches the refusal.
- recommendation: Have put build its doc with grill.new(folder, data) (or set the matching prefix and Grills line), so the accept tests run against records shaped like real ones.
- resolution: put builds its record with grill.new, so accept tests use S/P ids and the Grills line
- applied: yes

### G13 The legacy grill-plan case does not say the three spec rounds in grill.md must be finished
- status: resolved
- severity: nit
- reviewer: readiness
- round: 3
- targets: plan.md batch 1, test_a_legacy_record_is_used_at_both_stages second case; sdlc/grill.py start_round
- why: start_round checks _unfinished before MAX_ROUNDS. If round 3 rows are left pending, the run without --extra is refused for the wrong reason and the run with --extra is refused too. The first case says "one settled round", the second only "three spec rounds".
- recommendation: Say every reviewer row in the three spec rounds has status ran, and assert the refusal without --extra is the "three rounds" message.
- resolution: legacy grill-plan case: every spec round row ran; asserts the three-rounds message
- applied: yes

### G14 test_applying_with_nothing_changed_is_refused still uses G1 and is not in the list of updated tests
- status: resolved
- severity: nit
- reviewer: readiness
- round: 3
- targets: plan.md batch 1, tests, last bullet; tests/test_grill.py test_applying_with_nothing_changed_is_refused
- why: After the change the finding this test adds at grill-spec is S1, but the test still runs grill apply G1. It passes because the no-change check runs before resolve, but it names a branch that does not exist. The general rule covers it, but the list of four updated tests leaves it out.
- recommendation: Add this test to the list and change its id to S1, or say it is left as it is on purpose.
- resolution: test_applying_with_nothing_changed_is_refused is in the updated list, with S1
- applied: yes

### G15 No test covers a legacy grill.md at grill-plan for accept (R12) or for grill apply (R13)
- status: resolved
- severity: major
- reviewer: critic
- round: 3
- targets: plan.md batch 1 tests test_accepting_against_a_legacy_record, test_apply_commits_the_stages_record; spec.md Testing; plan steps 7 and 8
- why: The spec Testing section asks for the legacy case for R11 and R12, but the legacy accept test runs only at T3 grill-spec and the apply test only on a new grill-plan.md. A builder who writes the record name as f"grill-{scope}.md" instead of record_path(...).name would leave grill.md changed but uncommitted in a legacy folder at grill-plan (#11 case), as _commit skips the missing file, and no planned test would fail.
- recommendation: Add cases for a committed legacy grill.md at T3 grill-plan with an open G major: accept plan is refused naming it; once resolved, the accept commit holds grill.md and no grill-plan.md is created; grill apply G<n> commits grill.md and git status is clean after.
- stance: fix
- resolution: legacy accept test runs at grill-spec and grill-plan; new test_apply_commits_a_legacy_record
- applied: yes

### G16 R11/R12 do not say what a re-acceptance checks or commits, and the plan choice differs from their wording
- status: resolved
- severity: nit
- reviewer: critic
- round: 3
- targets: spec.md R11, R12; plan.md Decisions; sdlc/accept.py accept again path
- why: Re-accepting a changed spec at T3 during grill-plan skips the grill check and, under the plan, commits grill-plan.md. Read literally, R11 says accept spec commits grill-spec.md. Two testers could write opposite assertions.
- recommendation: Have R11/R12 say they apply to the first acceptance, and that a re-acceptance commits the current stage record (or none outside a grill stage), as the plan decision says.
- resolution: R11/R12 cover the first acceptance; re-acceptance commits the current stage's record
- applied: yes
