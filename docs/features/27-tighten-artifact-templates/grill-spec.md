# Grill: tighten-artifact-templates

Grills spec.md.

## Rounds

| Round | Stage | Reviewer | Status | Note |
| --- | --- | --- | --- | --- |
| 1 | grill-spec | zoom-out | ran | |
| 1 | grill-spec | naive-reader | ran | |
| 1 | grill-spec | critic | ran | |
| 2 | grill-spec | zoom-out | ran | |
| 2 | grill-spec | naive-reader | ran | |
| 2 | grill-spec | critic | ran | |
| 3 | grill-spec | zoom-out | ran | |
| 3 | grill-spec | naive-reader | ran | |
| 3 | grill-spec | critic | ran | |

## Branches

### S1 The marker check copies more of CommonMark than it needs
- status: rejected
- severity: nit
- reviewer: zoom-out
- round: 1
- targets: spec.md D6, R14, R15, Failure handling bullets 2 and 3, Risks bullet 2
- why: A marker check only has to skip two things: a mention wrapped in backticks, and this spec's own examples inside ``` fences. The spec also copies CommonMark's tilde fences, its rule that a fence closes on a run "at least as long", and its matching of backtick runs by length. Each of these brings its own example, failure case, risk line and unit test, and no document in the repo needs any of them. Today no code in `sdlc/` parses Markdown, so all of this would be new.
- recommendation: Use one rule. A line that starts with ``` (after leading whitespace) opens or closes a fence, and lines inside the fence are skipped. On the other lines, delete each `...` span with a single regex before looking for the marker. Then D6 shrinks to one sentence, and the tilde, run-length and unclosed-fence cases go.
- stance: decline
- resolution: nit: declined with the others

### S2 The `sdlc advance` warning duplicates checks that already see the marker
- status: rejected
- severity: nit
- reviewer: zoom-out
- round: 1
- targets: spec.md D3, R21, Contracts "`sdlc advance` warning", Testing for R21
- why: `sdlc advance` is run by the author or brainstorm session that just wrote the draft. R23 already makes brainstorm's self-check look for the marker before hand-off. The grill reviewers then read the document, and the marker appears in its text. So the draft never reaches the grill "unannounced", which is D3's reason for rejecting "no check at all". The warning still adds a second message contract, a requirement and its tests.
- recommendation: Drop R21 and the advance message. Have only `sdlc accept` call `open_decisions()`, and in D3 record the choice as: advance doesn't check, and the self-check and the grill surface the marker.
- stance: decline
- resolution: nit: declined with the others

### S3 Which "grill" does the marker check wait for, and what is "the grill is settled"?
- status: resolved
- severity: major
- reviewer: naive-reader
- round: 1
- targets: spec.md "Approach" (The marker check), R20, "Out of scope" (Must not change)
- why: The text says "the check that the grill is settled", "the grill records" and "the grill's end" as if they were known. It never says what the grill is, what "settled" means, or that tiers 1 and 2 have no grill. R20 puts the marker check "before the check that the grill is settled", and a newcomer can't build or test that order. R19 says "at every tier", but the text doesn't say which tiers have a grill.
- recommendation: Define "grill" and "settled" in one or two lines in Terms. Say which tiers have a grill. Name the existing check that R20 orders against.
- stance: fix
- resolution: Terms now define the grill, which tiers have one, the grill record, and 'settled' as grill.blocking() returning nothing; R20 names grill.blocking().
- applied: yes

### S4 What are the "existing checks" and the "existing mismatch check" that the design depends on?
- status: resolved
- severity: major
- reviewer: naive-reader
- round: 1
- targets: spec.md "Approach" (Departures), R20, "Out of scope" (Must not change)
- why: "the existing mismatch check (`sdlc next` prints `first:`, the gate hook warns, `sdlc ship` refuses)" and "its existing checks on the tier, the file, the stage and an unchanged document" are named but not described. The text never says what is compared with what, or what "unchanged document" means. Without that, the Departures design and the check order in R20 can't be followed or tested.
- recommendation: State in a sentence what `status.mismatches()` compares (the plan's hash at acceptance against its hash now). List the accept checks in order, so R20 has a position to refer to.
- stance: fix
- resolution: Terms now say what the content hash is and what status.mismatches() compares, and name its three users; R20 lists accept's five checks in order, with the marker check as the new fourth.
- applied: yes

### S5 What does "accepted" mean, and how does `sdlc accept plan` re-accept a plan?
- status: resolved
- severity: major
- reviewer: naive-reader
- round: 1
- targets: spec.md "Approach" (Departures), R24, "Failure handling" (last bullet)
- why: "`sdlc accept plan` records their consent" and "accept the spec again the same way" assume the reader knows that acceptance stores a content hash and makes a commit with an `Accepted:` footer. The text mentions these only in "Must not change". Nothing says that a re-acceptance during the build is allowed at that stage, or that "the batch's green commit" is a project step. "Green commit" and "batch" are not defined.
- recommendation: Add Terms entries for accept/accepted, batch and green commit. Say that `accept` can run again on an accepted document.
- stance: fix
- resolution: Terms now define accept and later acceptance (allowed at any stage once the document changed), batch, working commit and green commit.
- applied: yes

### S6 Which tier needs which sections? The "tier" scheme is assumed.
- status: resolved
- severity: major
- reviewer: naive-reader
- round: 1
- targets: spec.md R10, R19, "Summary", "Approach" (The record of the decision)
- why: "Context section shall be marked tier 1 only", "This ticket is tier 3, which asks for an ADR" and "at every tier" rely on a tier scheme the spec doesn't describe. The text doesn't say what each tier means, or which documents each tier writes. It doesn't say how a tier 1 plan's Context differs from other tiers' plans, or whether the other six plan sections are optional at tier 1.
- recommendation: Add a short table or pointer of tiers 0 to 3 with the documents and stages of each. Say what the template does at tiers 2 and 3 for Context.
- stance: fix
- resolution: Approach gains a Tiers table (documents and grill per tier, pointing at docs/design.md); R10 says Context is deleted at tiers 2 and 3, and at tier 1 every other section stays except How to revert.
- applied: yes

### S7 What counts as the "STE rules" being applied to a "requirement", "instruction" or "description"?
- status: resolved
- severity: major
- reviewer: naive-reader
- round: 1
- targets: spec.md Contracts "The STE rules", "Which rules apply"
- why: Rule 2 sets 20 words for "an instruction" and 25 for "a description", and rule 6 refers to "a requirement". The spec doesn't say which sentences in a plan or a Contracts section are instructions and which are descriptions. The table says the plan has "All of it" with STE rules, but a plan holds both. Rule 5 also names "the glossary", and the repo has none.
- recommendation: Say how to tell an instruction from a description, or give one example of each. Replace "the glossary" with the real source of names.
- stance: fix
- resolution: Contracts define an instruction and a description, with one example of each; rule 5 takes names from the code, the accepted documents, or the glossary where a project has one.
- applied: yes

### S8 When is the marker a draft state versus a written mention, and what is "deferred"?
- status: resolved
- severity: major
- reviewer: naive-reader
- round: 1
- targets: spec.md Contracts (refusal message), R3, R23; intent "Proposed outcome"
- why: The refusal says "write it as deferred to a later document, without the marker", but no example shows the form of such an entry. R3 says "names that document", and the reader doesn't know whether a plain sentence is enough or the later document needs a name from a fixed list. R23's rule "for a question the document itself must answer before acceptance" is not tied to the Open questions section.
- recommendation: Give one example of a deferred question and one of a marker line. Say where each goes in the document.
- stance: fix
- resolution: Contracts gain 'The marker and a deferred question': where the marker goes, how a settled decision reads, what a deferred question looks like and where it goes, with three example lines; R23 asks the brainstorm skill to give them.
- applied: yes

### S9 How does an "inline code span" end when the span covers more than one backtick run, and what is the "line" unit across a fence?
- status: resolved
- severity: major
- reviewer: naive-reader
- round: 1
- targets: spec.md R14, D6, "Failure handling" (fence bullets)
- why: R14 gives the rule "closes with the next run of the same length on the same line", and the example in running text is hard to read because the example itself uses backticks. D6 says "Leading whitespace before a fence is ignored at any depth" without saying what "depth" is. The fence-closing rule doesn't say whether the closing line may hold other text, and the opening line's info string isn't mentioned. A tester can't tell which fence lines count as inside.
- recommendation: Show the examples for R14 and D6 in a fenced block. State whether the opening and closing lines are inside the fence, and what depth means.
- stance: fix
- resolution: R14 and R15 now give the exact span and fence rules (info string, a closing line holds only the run, opening and closing lines are inside, any leading whitespace, unclosed fence runs to the end), each with numbered examples in a fenced block; D6 is reduced to the decision and the one difference from CommonMark.
- applied: yes

### S10 What does "the Departures section holds the single line `None.`" mean at tiers where the plan has no build?
- status: resolved
- severity: major
- reviewer: naive-reader
- round: 1
- targets: spec.md Contracts (plan headings), R11, "Failure handling" (last bullet)
- why: "At acceptance the Departures section holds the single line `None.`" and the Approach text on the plan's hash say a new line changes the hash. The text doesn't say whether `None.` is removed or kept when the first entry is added, or how an entry is added to a document that must not change. "the builder shall remove the Departures line" doesn't say whether `None.` returns.
- recommendation: State the exact edit: replace `None.` with the first entry, and restore `None.` when the last entry is removed.
- stance: fix
- resolution: R11's comment, R24 and Failure handling now say the first entry replaces None., and None. comes back when the last entry is removed.
- applied: yes

### S11 What is `breaking_paths`, and who are brick-set-generator, `familycfo`, `splitproof`?
- status: resolved
- severity: nit
- reviewer: naive-reader
- round: 1
- targets: spec.md "Risks" (breaking commits); intent "Affected users and systems"
- why: "The commits that change templates and skills are breaking (`breaking_paths`)" assumes the reader knows this setting in `.claude/sdlc.yaml`. "Projects see the change in the release notes" assumes a release-notes process that isn't described.
- recommendation: Say in a clause that `breaking_paths` is a setting in `.claude/sdlc.yaml` that marks commits touching those paths as breaking.
- resolution: Risks now say what breaking_paths is (a setting in .claude/sdlc.yaml), what the mark is, and drop the undescribed release notes.
- applied: yes

### S12 What is "the playbook", and what are the "reference templates"?
- status: resolved
- severity: nit
- reviewer: naive-reader
- round: 1
- targets: spec.md "Out of scope" (Not built); intent "Problem" and "Affected users and systems"
- why: "The reference templates' metadata tables, gate sections, Part A / Part B split, iDesign sections ..." names things the spec never introduces. A newcomer can't tell what they are or where they are. "The gate" is also a plan heading and a hook name in CLAUDE.md, so it has two senses.
- recommendation: Add one line saying what the reference templates are and where they are. Keep "The gate" for one sense, or say that the heading and the hook differ.
- resolution: Out of scope says what the reference templates are and where; the plan headings contract says The gate section lists the gate commands and is not the gate hook.
- applied: yes

### S13 Where is the "`feature` fixture", and what is the "summary template"?
- status: resolved
- severity: nit
- reviewer: naive-reader
- round: 1
- targets: spec.md "Testing", R12, R25
- why: "the existing `feature` fixture" and "The summary template's comment on 'What changed from the plan'" are named without saying where they live. The summary template isn't listed with the other three templates, and "summary" is also used for the Summary section of the spec.
- recommendation: Name the fixture's file and the summary template's path. Use a different word for the end-of-ticket summary and for the spec's section.
- resolution: Testing names tests/conftest.py for the feature fixture; R12 gives templates/summary.md and says it is the end-of-ticket summary the ship skill writes, apart from the spec's Summary section.
- applied: yes

### S14 What does "settle" a decision mean for the line that holds the marker and a decision number?
- status: rejected
- severity: nit
- reviewer: naive-reader
- round: 1
- targets: spec.md Contracts (refusal message), D1 to D7
- why: The sample refusal shows "- **D2.** [NEEDS DECISION] Which file name?" and the spec says decisions "name the alternative it rejected". A marked decision has no rejected alternative yet, so the form is unclear. The spec doesn't say if the marker replaces the text or sits before it.
- recommendation: Give one example of a decision with the marker, and one of the same decision when settled.
- resolution: duplicate of S8

### S15 If the plan is accepted again before the batch's green commit, `sdlc batch green` is blocked, and the messages the spec leaves unchanged tell the builder to do exactly that
- status: resolved
- severity: major
- reviewer: critic
- round: 1
- targets: spec.md Approach "Departures", R24, Out of scope "Must not change" (status.mismatches() and every place that uses it); sdlc/build.py working_run() and green(); sdlc/gate.py decide(); sdlc/cli.py cmd_next
- why: After the red working commit, a new Departures line breaks the plan's hash. From then on, every edit gets the gate warning "Accept it again with /sdlc:next before the work goes on", and `sdlc next` prints `first: ... run sdlc accept plan`. If the author says yes mid-batch and the builder runs `sdlc accept plan`, the result is a non-working commit on top of the red working commit. working_run() then reports it as a block, and `sdlc batch green` refuses with "sits among the working commits". R24 gives the safe order, but the spec freezes the messages that push the builder the other way, and it never says what to do if the plan was already accepted early.
- recommendation: Either let the gate and `next` wording change during the build stage, or have R24 and the build skill say plainly to ignore the mismatch warning until after green. Also add a failure-handling line for an acceptance made before green, and a test of that sequence.
- stance: fix
- resolution: New R27: a later acceptance refuses while build.has_working_commits() is true, telling the builder to finish the batch with sdlc batch green; R20 check 3 includes it; Approach explains the trap; R24 tells the builder to ignore the mismatch warnings until green; Testing and Must not change updated.
- applied: yes

### S16 D2/R16 and R14 conflict for a code span inside an HTML comment, and the new template comments will hold exactly that
- status: resolved
- severity: major
- reviewer: critic
- round: 1
- targets: spec.md D2, R14, R16, R3, R11, R23; Testing bullets 1 and 2
- why: D2 and R16 say a marker inside an HTML comment counts. R14 says a marker inside backticks doesn't. For a line like "<!-- a deferred question doesn't carry `[NEEDS DECISION]` -->", which is what R3's comment will likely say, two builders will return different results. If the comment counts, any document that keeps a template comment is refused for guidance text, and the refusal message points at a line that holds no decision.
- recommendation: Say which rule wins when a code span sits inside an HTML comment, and give that line as an R16 example. Require the templates to name the marker only in backticks, and add a test that open_decisions() returns [] for each template.
- stance: fix
- resolution: D2, R14 and R16 now say a code span wins inside an HTML comment, with one example each way in R16; new R28 makes the four templates name the marker only in code spans, with a test that open_decisions() returns nothing for each.
- applied: yes

### S17 The R13 to R17 test list ("one case per rule") misses the cases most likely to be built wrong
- status: resolved
- severity: major
- reviewer: critic
- round: 1
- targets: spec.md Testing bullet 2; R13, R15, D6
- why: Several cases have no test: one line with the marker both inside a code span and outside it (it must be returned), and two markers on one line (one entry or two?). D6 gets no tilde fence, no closing run longer than the opener, no backtick fence that tildes don't close, and no indented fence inside a list item. "Fence that never closes" and "a backtick run with no closing run" come from Failure handling, not from a rule, so "one case per rule" may skip them. Each of these is a branch in the scanner that can be wrong while every listed test passes.
- recommendation: List these cases in Testing, and say whether a line with two markers gives one tuple or two.
- stance: fix
- resolution: R13 says a line gives one entry however many markers it holds, and a line with one marker in a span and one outside is returned; Testing lists the scanner cases to cover.
- applied: yes

### S18 The contract doesn't say how advance() hands the marker lines to the command
- status: resolved
- severity: major
- reviewer: critic
- round: 1
- targets: spec.md Contracts, Approach "The marker check", R21, Testing bullet 3
- why: Today advance() returns the status dict and prints nothing, while cmd_advance prints `stage:`. The spec says advance() "calls it too, but only to warn", but gives no changed signature. A builder may print from inside the library, add a key to the status dict (which could then be saved into status.yaml), or return a tuple, and that last option breaks the existing callers in tests/test_accept.py that "pass unchanged". The R21 test "runs accept.advance()" can't check the warning without knowing which one it is.
- recommendation: Add the changed advance() signature, or the exact place the lines are returned, to the Contracts section. Say that the CLI prints the warning after `stage:`.
- stance: fix
- resolution: Contracts add document_text(path) and say advance() keeps its signature and prints nothing; cmd_advance prints the warning after the stage line; accept() uses document_text() for check 4; Testing covers advance()'s unchanged return value.
- applied: yes

### S19 The non-UTF-8 failure has no requirement number or test, would show as a traceback, and changes behaviour the spec freezes
- status: resolved
- severity: major
- reviewer: critic
- round: 1
- targets: spec.md Failure handling bullet 1; Out of scope "Must not change" (behaviour for a document without the marker); sdlc/cli.py ERRORS; sdlc/status.py content_hash()
- why: content_hash() reads bytes, so today `sdlc accept` takes a document that isn't valid UTF-8. The marker check needs text: a UnicodeDecodeError isn't in cli.ERRORS, so it ends in a traceback, not "an error that names the file". It also refuses a document with no marker, which "Must not change" rules out. In advance(), the read must come before set_stage()/save(), or "change no file" breaks, and nothing pins that order.
- recommendation: Make this a numbered requirement that names the error type (AcceptError naming the file) and says where the read happens in advance(). Add tests for both commands. Either accept the change to old documents openly in Risks, or decode with a fallback.
- stance: fix
- resolution: New R29: a document that isn't valid UTF-8 is decoded with replacement and checked, never refused for that reason; Approach and Failure handling say so, and the Testing line for it cites R29. No old document is newly refused.
- applied: yes

### S20 Indented code blocks without a fence aren't covered, so a marker in one counts
- status: resolved
- severity: nit
- reviewer: critic
- round: 1
- targets: spec.md D6, R15
- why: D6 ignores leading whitespace for fences, but a 4-space-indented code block with no fence is shown as code and not treated as one. A document that shows a sample line this way is refused. That is the safe direction, but the text doesn't say it is intended.
- recommendation: Add one line to D6 saying that indented code blocks are plain text to the check, and that the fix is backticks or a fence.
- resolution: D6 says an indented code block with no fence is plain text to the check, and the fix is backticks or a fence.
- applied: yes

### S21 R25 adds missed departures to the summary only, so the plan's log stays incomplete, and "the commits show" can't be tested
- status: resolved
- severity: nit
- reviewer: critic
- round: 1
- targets: spec.md R25, Testing bullet 4
- why: At ship, a departure found from the commits can't go into plan.md, because that breaks the hash and `sdlc ship` refuses. So the summary and the plan's Departures log disagree, and nothing says which one is the record. "That the commits show" gives no test and no method.
- recommendation: Say that the summary is the record for late-found departures and that the plan is not changed at ship. Name what the ship skill compares (for example, the files the commits changed against the files the plan lists).
- resolution: R25 says what ship compares (files the commits changed vs files the batches list), that the summary records late departures, and that ship never changes plan.md.
- applied: yes

### S22 R27 adds a second new refusal to `sdlc accept`, which the intent rules out and R24 already makes unneeded
- status: resolved
- severity: major
- reviewer: zoom-out
- round: 2
- targets: spec.md R27, R20 check 3 ("then no unpushed working commit exists"), the Approach paragraph "Departures" (from "Until then the builder ignores..." onward), the Terms entries for batch, working commit and green commit, the Testing bullet for R27, and the Out of scope exception "except R27 during a batch"
- why: The intent's Constraints say "Acceptance works as before, except for the marker check". R27 adds another way for `sdlc accept` to refuse, so it changes acceptance beyond what the intent allows. It also repeats in code an order that R24 already gives the builder: accept after the green commit. If a builder accepts too early anyway, `build.green()` in /home/ikcholi/code/agentic-sdlc/sdlc/build.py already refuses and names the commit in the way ("`{block}` sits among the working commits"). So R27 only moves an existing refusal earlier, and to do that it costs a requirement, a step in the check order, a git-backed test, three new Terms and an exception in Out of scope.
- recommendation: Cut R27 and everything listed in targets that exists only because of it, and keep R24's instruction to accept after the green commit. If the author still wants the guard in code, record it as a stated departure from the intent's acceptance constraint, not a quiet addition.
- stance: escalate
- evidence: The guard was the author's choice when S15 was walked in conversation (skill text plus an accept guard, over skill text only). The reviewer is right that the spec doesn't record it as a departure from the intent's constraint 'Acceptance works as before, except for the marker check'.
- resolution: Kept R27 on the author's word. New D8 records it as a second new refusal and a stated departure from the intent's acceptance constraint, with relying on batch green's refusal as the rejected alternative. The intent's Constraints line now allows the guard; the intent is to be accepted again.
- applied: yes

### S23 The non-UTF-8 behaviour is written down three times
- status: resolved
- severity: nit
- reviewer: zoom-out
- round: 2
- targets: spec.md Approach "The marker check" (the last three sentences), R29, the first Failure handling bullet
- why: The Approach paragraph, R29 and the Failure handling bullet each say that bytes which can't be decoded are replaced and the document is accepted as before. That is one edge case stated three times, plus a `document_text()` contract that is one `read_text(errors="replace")` call.
- recommendation: Keep R29 and its test, and replace the other two with a pointer to R29. Optionally, leave `document_text()` as a private helper and drop it from the Contracts block.
- resolution: R29 is the one statement of the non-UTF-8 rule; Approach and Failure handling point to it.
- applied: yes

### S24 What does `sdlc advance` do, and which document is "the draft"?
- status: resolved
- severity: major
- reviewer: naive-reader
- round: 2
- targets: spec.md "Approach" (The marker check), Contracts paragraph after the code block, R21
- why: The text says "the draft still moves to its grill", "calls `open_decisions(document_text(path))` for the draft" and "move the stage and commit the draft as it does today". It never says what `advance` does, which document "the draft" is at each tier, or what happens at tiers 0 and 1, which have no grill.
- recommendation: Define `sdlc advance` and "the draft" in Terms. Say which document it reads at each stage and what it commits.
- stance: fix
- resolution: Terms define sdlc advance (what it moves, at which tiers, what it commits, that it refuses elsewhere) and the draft (spec.md at the spec stage, plan.md at the plan stage).
- applied: yes

### S25 Is `status.mismatches()` used in three places or four?
- status: resolved
- severity: major
- reviewer: naive-reader
- round: 2
- targets: spec.md "Approach" Terms ("Three places use it") against Out of scope ("the gate hook, the session-start line and `sdlc ship`")
- why: Terms lists three users: `sdlc next`, the gate hook and `sdlc ship`. Out of scope's "Must not change" list names a fourth, "the session-start line". The same list appears in "Departures" with three. A newcomer can't tell which surfaces the departure design must account for.
- recommendation: Give one list of every place that uses `mismatches()` and use it in all three spots. Or say why the session-start line is left out of the first two.
- stance: fix
- resolution: Terms list all four users of status.mismatches() (sdlc next, the gate hook, the session-start line, sdlc ship); Departures and Out of scope point at that list.
- applied: yes

### S26 How is a template section "marked tier 1 only", and how can a "short plan" keep every other section?
- status: resolved
- severity: major
- reviewer: naive-reader
- round: 2
- targets: spec.md R10, and the tier table row 1 ("A short plan, with no spec")
- why: R10 says "shall be marked tier 1 only, to be deleted at tiers 2 and 3". It also says "At tier 1 every other section stays", yet the table calls the tier 1 plan "short". No marking convention is defined, and a tier 1 plan with seven sections is hard to square with "short".
- recommendation: State the marking convention, such as the comment text or a label in the heading, and what a tier 1 plan keeps. Test R10 against that wording.
- stance: fix
- resolution: R10 gives the marking convention (a comment starting 'Tier 1 only; delete this section at tiers 2 and 3.', as How to revert does), which its test checks; the tier table says a plan of one batch in place of short.
- applied: yes

### S27 How does `sdlc accept` tell a first acceptance from a later one?
- status: resolved
- severity: nit
- reviewer: naive-reader
- round: 2
- targets: spec.md "Approach" Terms ("later acceptance") and R20 check 3
- why: A later acceptance is defined as running again "once an accepted document has changed". R20 branches on "first" against "later" without saying what the code looks at. Presumably it checks for an `accepted:` entry.
- recommendation: Say in one phrase what separates the two cases, such as whether the document has an `accepted:` entry in `status.yaml`.
- resolution: Terms say a later acceptance is one where the document already has an entry under accepted: in status.yaml.
- applied: yes

### S28 Which "playbook" is meant, and what is "base branch"?
- status: resolved
- severity: nit
- reviewer: naive-reader
- round: 2
- targets: spec.md "Testing" ("test_the_intent_template_has_the_playbooks_five_sections"); R25 ("against the base branch"); "Out of scope" ("AI-native SDLC playbook")
- why: "The playbook" is named only as the source of the old five-section intent, and the Out of scope bullet describes it as living outside the repo. "Base branch" is not defined, and neither is how a plan's batches "list" files.
- recommendation: Say in a few words what the playbook is. Name the base branch, for example the `main` branch or a config key. Say where in a batch its files are listed.
- resolution: R25 names the base branch (main or else master, commits.BASE_REFS) and the batch's Files: entry; Testing says what the playbook is.
- applied: yes

### S29 Why are the requirement numbers out of order?
- status: resolved
- severity: nit
- reviewer: naive-reader
- round: 2
- targets: spec.md "Requirements" ("R27", "R28", "R29" placed among R16 to R21)
- why: R16 is followed by R29, R28 and R17, and R27 sits after R21. Text refers to "R27" before the list reaches it, so a reader hunting for a number has to scan.
- recommendation: Order the requirements by number, or say that the numbers are stable IDs and not a sequence.
- resolution: Requirements open with a line saying the numbers are stable ids, and why R27 to R29 sit among the marker-check requirements.
- applied: yes

### S30 A fence opened on a list-item line is missed, so its closing line opens a fence that hides the rest of the document
- status: resolved
- severity: major
- reviewer: critic
- round: 2
- targets: spec.md R15 (opening rule "after any leading whitespace, it starts with three or more backticks"), D6, Risks bullet 2, Testing (R13 to R17 cases)
- why: Take the lines `- ```sh` / ` sdlc accept plan` / ` ```` / then `[NEEDS DECISION] Which batch?`. Line 1 starts with `-`, so R15 opens no fence there. CommonMark does open one, and a viewer shows it as code. Line 3 (` ````) then opens a fence that never closes, so every line after it is skipped, and the real open decision is accepted without a word. The Risks mitigation ("the rendered document shows that text as code, so the author sees the fence is wrong") is false here, because the rendered document looks correct. D6 says the rules match what a viewer shows, but for this input they don't, and none of the listed tests covers it. I rated this major rather than nit because the failure is silent and defeats the one check this ticket adds, even though `- ```` and `1. ```` are less common than a fence on its own line.
- recommendation: In R15, also count a leading list marker (`-`, `*`, `+`, `N.`, `N)` followed by a space) as leading whitespace before the run. If the spec won't do that, it should say that a document with an unclosed fence gets a warning. Either way, add a test case: a fence opened on a list-item line, followed by a marker after its closing line.
- stance: fix
- resolution: R15 defines a line's prefix (leading whitespace plus list markers -, *, +, N., N) and a space, nested too); fences open and close after the prefix. Examples 9-12 show a list-item fence with a marker after it; Testing and Risks bullet 2 updated.
- applied: yes

### S31 R27 applies at every stage, but Out of scope limits it to "during a batch", and its message points to a command that refuses outside build
- status: resolved
- severity: major
- reviewer: critic
- round: 2
- targets: spec.md R27, R20 check 3, Out of scope "Must not change" ("except R27 during a batch"); sdlc/build.py has_working_commits(), green() _require_stage; sdlc/commits.py is_working()
- why: `has_working_commits()` doesn't look at the stage. It counts any unpushed commit whose header starts with `fixup! `, `squash! ` or `wip`, or that has a `Working:` footer, and `commits.check` lets `fixup!`/`squash!` commits through at any stage. So at stage `review`, or at a grill stage, a later acceptance of the intent, spec or plan is refused. The message R27 requires ("finish the batch with `sdlc batch green`") sends the user to a command that refuses with "a green batch belongs to the build stage". The right way out there is `sdlc tidy`, which is what `cmd_ship` says for the same condition. Two testers would read R27 and "during a batch" differently.
- recommendation: Either limit R27 to the build stage, as the Out of scope line says, or keep it at every stage and make the message name `sdlc tidy` (or `sdlc batch green` only when the stage is `build`). Give the exact refusal text in Contracts, as R18's text is given, and add a test outside the build stage.
- stance: fix
- resolution: R27, D8, R20 check 3 and Out of scope now limit the guard to the build stage; Contracts give the exact refusal text; Testing adds a case at the review stage that R27 doesn't refuse.
- applied: yes

### S32 A ticket in flight whose plan has the old shape has no Departures section for the builder to write to or the ship skill to read
- status: resolved
- severity: major
- reviewer: critic
- round: 2
- targets: spec.md R24, R25, R11, Approach "Departures"; intent.md Constraints ("Old documents stay as they are … A ticket in flight writes its next document from the new template")
- why: The intent names four projects that pick up the update with tickets in flight. A ticket already at `build` has an accepted plan from the old template, with no `## Departures` and no `None.`. R24 tells the builder to "add a line to the plan's Departures section", and R25 tells ship to "list every entry of the plan's Departures section". Neither says what to do when the section doesn't exist. So one builder adds a heading (and where?), another falls back to the old skill's "note it for the summary", and ship lists nothing. The first departure on such a ticket will hit this.
- recommendation: State the rule for a plan with no Departures section. For example, the builder adds `## Departures` before `## How to revert` (or at the end) with the first entry, in the same batch, and the plan is accepted again as usual. Also say that ship treats a missing section as `None.`.
- stance: fix
- resolution: R24 says where the builder adds a Departures section to an old-shape plan (before How to revert, or at the end); R25 says ship counts a missing section as None.
- applied: yes

### S33 An escaped backtick opens a code span under R14, which can hide a real marker
- status: resolved
- severity: nit
- reviewer: critic
- round: 2
- targets: spec.md R14, D6
- why: In ``Use \` then [NEEDS DECISION] then ` here``, CommonMark reads `` \` `` as a literal backtick, and a viewer shows the marker as plain text. R14 has no escape rule, so the first backtick opens a span that closes at the last one, and the marker is skipped. The open decision is accepted.
- recommendation: Add one rule: a backtick preceded by a backslash, outside a span, opens no span. Or name this as a known difference in D6 next to the indentation one.
- resolution: R14 adds: a backslash-escaped backtick outside a span is plain text and opens no span, with an example; Testing adds the case.
- applied: yes

### S34 The tests don't cover R29 on `sdlc advance`, a non-UTF-8 document that holds the marker, or R27's place in the check order
- status: resolved
- severity: nit
- reviewer: critic
- round: 2
- targets: spec.md Testing (R18 to R21 bullet, R27 bullet), R29, R20
- why: The only R29 test accepts a non-UTF-8 document with no marker. The Approach claim that "the marker … is still found" has no test, and neither does R29's rule that `sdlc advance` shall not stop with an error. `cmd_advance` reads the draft separately, so a plain `read_text(encoding="utf-8")` there would raise `UnicodeDecodeError`, and no test would fail. Also, no test runs a later acceptance that both holds the marker and has a working commit, so R20's order (check 3 before check 4) can't be told from the reverse.
- recommendation: Add three tests: `sdlc advance` on a non-UTF-8 draft that holds the marker (warns, exit 0); `accept()` on a non-UTF-8 document that holds the marker (refused, with the line); and a later acceptance with both a marker and a working commit (expects the R27 message).
- resolution: Testing adds three R29 tests (accept with and without the marker, advance with it) and a later acceptance with both a marker and a working commit that expects the R27 message.
- applied: yes

### S35 No path for an author who refuses the departure after the batch's green commit
- status: resolved
- severity: nit
- reviewer: critic
- round: 2
- targets: spec.md R24, Approach "Departures", Failure handling bullet 5; skills/build/SKILL.md step 4 (push right after green)
- why: R24 asks for the author twice: "stop for the author", then "after that commit, on the author's word, run `sdlc accept plan`". Failure handling covers a refusal only before the green commit. If the author refuses at the accept step, the departure is already committed and, per the build skill, pushed. The plan then has to be put back byte-for-byte to its accepted hash in a new commit, or `sdlc ship` refuses for ever. Nothing says how.
- recommendation: Say that the author's consent is given at the stop, before green, and that `sdlc accept plan` after green only records that consent. Or add a Failure handling line for a refusal after green: revert the departure and the Departures line in a new batch, after which the plan's hash matches again.
- resolution: R24 says the author agrees or refuses at the stop before green, and sdlc accept plan after green only records that consent.
- applied: yes

### S36 R27 is stated in five places, and the Risks section repeats R15
- status: resolved
- severity: nit
- reviewer: zoom-out
- round: 3
- targets: spec.md Approach "Departures" (the sentences from "Until then the builder ignores..." to "...(R27)."), R27's last sentence "This check runs as part of check 3 of R20", Risks bullet 2's added sentence "A fence opened on a list-item line is found through its prefix..."
- why: The R27 guard appears in the Approach, D8, R20 item 3, R27 itself and the Contracts message. The Approach copy and R27's closing sentence give the same rationale and ordering that D8 and R20 already give. The new sentence in Risks restates R15's prefix rule. It names no risk, and R15's line 9-12 example already covers the case.
- recommendation: In the Approach, keep one clause that points to R27 and D8, and drop the mechanism explanation. Drop R27's "This check runs as part of check 3 of R20", because R20 item 3 already says it. Drop the added Risks sentence.
- resolution: The Approach keeps one pointer to R27 and D8; R27 drops its repeated last sentence; Risks drops the restated R15 rule.
- applied: yes

### S37 The test that advance() "returns the status dict as before" with a marker proves nothing new
- status: resolved
- severity: nit
- reviewer: zoom-out
- round: 3
- targets: spec.md Testing, R18 to R21 bullet, last sentence ("One test checks that `advance()` returns the status dict as before when the draft holds the marker.")
- why: The Contracts section now says `advance()` keeps its signature, prints nothing and never calls `open_decisions()`. Only `cmd_advance` in `sdlc/cli.py` runs the check. So the marker can't change `advance()`'s behaviour, and the existing advance tests in `tests/test_accept.py`, which "pass unchanged" under "What must not change", already pin its return value.
- recommendation: Cut this test. Keep the `sdlc advance` command test for the R21 warning and exit code 0, which is where the new behaviour lives.
- resolution: Cut the advance() return-value test; the sdlc advance command test for R21 stays.
- applied: yes

### S38 Is "unpushed working commit" the same thing as `build.has_working_commits()`?
- status: resolved
- severity: major
- reviewer: naive-reader
- round: 3
- targets: spec.md "Departures" (paragraph), D8, R27, "Contracts" (R27 refusal message)
- why: The prose and the message say "an unpushed working commit". R27 tests `build.has_working_commits()`. Nothing says the function looks at whether a commit was pushed, or what "unpushed" is measured against. A working commit is defined only as one made by `sdlc batch red`. The R27 test paragraph also never says how a "pushed" case is built.
- recommendation: Use one term. Say what `has_working_commits()` checks, such as commits since the last green commit or since the upstream. Say whether pushing clears the condition.
- stance: fix
- resolution: Terms define a working commit as commits.is_working() does, and an unpushed working commit as one no remote branch and no main/master holds; build.has_working_commits() is tied to that term, and the text says only sdlc batch green clears it in practice.
- applied: yes

### S39 Does the R27 message say `plan.md` when the document is a spec?
- status: resolved
- severity: major
- reviewer: naive-reader
- round: 3
- targets: spec.md "Contracts" (`sdlc accept` refusal for R27), R27, R24
- why: R27 applies to any later acceptance at the build stage. R24 also has the builder accept `spec.md` again. The only message shown is "sdlc: plan.md can't be accepted again…" with the file name written in. R27 says "the message of the Contracts section" and doesn't say whether the name changes per document.
- recommendation: State that the message names the document being accepted, as the marker refusal does. Alternatively, say it is fixed text, and show the spec case.
- stance: fix
- resolution: Contracts say the R27 message names the document being accepted, with the plan as the example; Testing adds sdlc accept spec at the build stage with a working commit, expecting spec.md in the message.
- applied: yes

### S40 Are "second acceptance" and "later acceptance" the same thing?
- status: resolved
- severity: nit
- reviewer: naive-reader
- round: 3
- targets: spec.md R19 ("on a second one after a change"), Testing ("a second acceptance"), Terms ("later acceptance")
- why: Terms defines a *later acceptance*, meaning one made while an `accepted:` entry exists. R19 and the Testing section call it a "second" acceptance. A reader can't tell whether a third acceptance is covered.
- recommendation: Use "later acceptance" throughout.
- resolution: R19 and Testing say later acceptance, as Terms define it.
- applied: yes

### S41 Is the summary template one of the "three document templates" or a fourth?
- status: resolved
- severity: nit
- reviewer: naive-reader
- round: 3
- targets: spec.md "Summary" ("The three document templates gain…", "Everything else stays guidance"), R12, R28
- why: The Summary mentions three templates. R12 changes `templates/summary.md` and R28 covers "the four templates", but "Terms" defines a *document* as only an intent, spec or plan. The summary template is never placed in that scheme, and the skills it names don't list `summary.md` as touched.
- recommendation: Say once in Approach that the summary template also changes, in one comment. Say it is not a *document* in the sense of Terms.
- resolution: Approach says summary.md changes in one comment and is not a document in the Terms sense: never accepted, never checked.
- applied: yes

### S42 R25's file comparison reports the ticket's own documents as missed departures, and a plain two-dot diff adds files that changed on the base branch
- status: resolved
- severity: major
- reviewer: critic
- round: 3
- targets: spec.md R25; templates/plan.md (`**Files:**` lists "Every file this batch creates or changes"); sdlc/commits.py BASE_REFS (local refs)
- why: Every ticket at tiers 1 to 3 changes files that no batch lists: `intent.md`, `spec.md`, `plan.md`, `status.yaml` and `grill-*.md` in its feature folder. Read literally, R25 makes the ship skill add each of them to the summary as "a departure the log missed". Also, `git diff --name-only main` compares the trees of the local `main` and HEAD. If `main` has moved since the branch point, files changed only on `main` show up as departures too.
- recommendation: Say that the comparison leaves out the ticket's feature folder (and any other path the plan doesn't own). Name the merge-base form, for example `git diff --name-only <base>...HEAD`.
- stance: fix
- resolution: R25 uses git diff --name-only <base>...HEAD from the merge-base and leaves out the ticket's feature folder before comparing with each batch's Files: entry.
- applied: yes

### S43 A plan has no later document to defer to, yet the refusal message and the Contracts both offer deferral for a plan
- status: resolved
- severity: major
- reviewer: critic
- round: 3
- targets: spec.md Contracts "The marker and a deferred question" ("in the Decisions section of a spec or a plan"), the `sdlc accept` refusal text ("or write it as deferred to a later document"), R23; templates/plan.md Batches comment ("no design choices left to make")
- why: A deferred question "names that document", but nothing comes after the plan. When `sdlc accept plan` refuses, an agent following the message will write something like "Deferred to the build: which batch adds the hook" with no marker, and the plan is accepted. That is a tier 1 plan or a tier 2/3 plan leaving a design choice to the builder: problem 7 of the intent, which the check was built to stop. Two authors of the brainstorm skill (R23) would also give different advice for plans.
- recommendation: Say what deferral means for a plan: either a plan can't defer and must settle the question, or a deferral can only name a follow-up issue. Make the refusal text for `plan.md` match that rule.
- stance: fix
- resolution: A plan can't defer: it settles every question or names a follow-up issue. Contracts give the plan's own last line of the refusal message and an example; R23 tells the brainstorm skill to say so.
- applied: yes

### S44 The escape rule added for S33 doesn't say what happens to a backtick run of length 2 or more after a backslash, or to an escaped backslash
- status: resolved
- severity: nit
- reviewer: critic
- round: 3
- targets: spec.md R14 fourth rule ("A backtick preceded by a backslash, outside a span, is plain text and opens no span"), Testing R13 to R17 list
- why: For `a \`` [NEEDS DECISION] ` b`, CommonMark escapes only the first backtick, and the second one opens a span that hides the marker. A builder who treats the whole run `` \`` `` as escaped finds no span, so the marker counts. A builder who escapes only the first backtick skips it. For `\\`, the backslash is itself escaped, and R14 still says no span opens. The two builds differ, and no listed test separates them.
- recommendation: Say that only the one backtick right after the backslash is escaped, and the rest of the run is still a run. Say whether `\\` counts as an escape. Add one test case.
- resolution: R14 says only the one backtick after a backslash is escaped, the rest of its run stays a run, and a double backslash escapes nothing; Testing adds both cases.
- applied: yes

### S45 D6 says the reduced rules differ from CommonMark "in one way", but R14 and R15 differ in more
- status: resolved
- severity: nit
- reviewer: critic
- round: 3
- targets: spec.md D6, R14 ("the next run of exactly the same length on the same line"), R15 (prefix holds only whitespace and list markers)
- why: A code span that CommonMark lets run across a line break is plain text here, so a mention wrapped over two lines is refused. A fence inside a blockquote (`> ```) isn't found. Each of these differences refuses rather than skips, so they are safe. But D6's claim that the rules "match what a Markdown viewer shows" except for indentation is wrong, and a grill or a later reader may trust it.
- recommendation: List the known differences in D6 (code spans on one line only, no blockquote fences, indentation), and say that each one leads to a refusal and never to a skipped marker.
- resolution: D6 lists every known difference from CommonMark and says each one counts a marker a viewer shows as code, never skips one shown as text.
- applied: yes

### S46 Undoing a refused departure in an old-shape plan doesn't bring back its accepted hash
- status: resolved
- severity: nit
- reviewer: critic
- round: 3
- targets: spec.md Failure handling bullet 5 ("the builder shall put `None.` back"), R24 (adding `## Departures` to an old-shape plan)
- why: An old-shape plan had no Departures section, so the builder added the heading along with the first entry. If the author refuses, Failure handling says to put `None.` back. That leaves a new `## Departures` / `None.` section in the plan, so `status.mismatches()` still lists the plan. The gate then warns on every edit, and `sdlc ship` refuses until the author accepts a plan change they turned down.
- recommendation: Say that undoing a refused departure puts the plan back exactly as it was accepted, which means removing the whole section if the builder added it. Or say that an accept is expected afterwards.
- resolution: Failure handling says a refused departure puts plan.md back exactly as accepted, removing an added Departures section from an old-shape plan, so the hash matches again.
- applied: yes

### S47 A departure that changes a Contract or a Decision, rather than a requirement, leaves the accepted spec wrong
- status: resolved
- severity: nit
- reviewer: critic
- round: 3
- targets: spec.md R24 ("When the departure changes a requirement, change `spec.md`"), Approach "Departures"
- why: Specs now carry exact signatures and command output in Contracts. Say a build changes `open_decisions()`'s signature or a message's text. R24 asks for a spec change only when a requirement changes, so one builder updates Contracts and another doesn't, and the accepted spec no longer matches the code.
- recommendation: Widen R24 to say that a departure changing anything in the spec's Requirements, Contracts or Decisions changes `spec.md` in the same batch.
- resolution: R24 and Approach say a departure that changes the spec's Requirements, Contracts or Decisions changes spec.md in the same batch.
- applied: yes
