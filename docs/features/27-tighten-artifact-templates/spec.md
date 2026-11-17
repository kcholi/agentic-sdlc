# Spec: Tighten the intent, spec and plan templates, and refuse acceptance with an open decision

Issue #27. As of 2026-11-16. Answers [intent.md](intent.md).

This spec is written in the shape it proposes: a Decisions section, a Contracts section, and requirements in "When X, the system shall Y" form.

## Summary

The three document templates gain the sections the intent asks for, and the `brainstorm`, `build` and `ship` skills say how to write and read them. One piece of code changes: `sdlc accept` refuses an intent, spec or plan that still holds the open-decision marker, and `sdlc advance` warns about one. Everything else stays guidance, held by the author and the grill.

## Approach

**Terms.**

- A *document* is an intent, a spec or a plan in a ticket's feature folder.
- The *marker* is the exact text `[NEEDS DECISION]`.
- `sdlc advance` moves a finished draft to its grill: the spec at tier 3, and the plan at tiers 2 and 3. It commits the draft and `status.yaml`, and accepts nothing. At any other stage it refuses, as today. The *draft* is the document of the current stage: `spec.md` at the spec stage, `plan.md` at the plan stage.
- A *departure* is any way the build differs from the accepted plan: a changed step, a changed test, a file the plan didn't list, or work the plan didn't describe.
- The *STE rules* are the writing rules this spec takes from the ASD-STE100 standard (see the Contracts section). The STE dictionary is not adopted.
- The *grill* is the stage where reviewer agents with fresh context test a document before it is accepted. At tier 3 the spec is grilled, then the plan. At tier 2 one grill runs after the plan, on the spec and the plan together. Tiers 0 and 1 have no grill. A grill's findings are kept in its *grill record*, `grill-spec.md` or `grill-plan.md` in the feature folder.
- To *accept* a document is to run `sdlc accept <intent|spec|plan>` on the author's word. It records the content hash and makes one commit, whose message has an `Accepted: <document>` footer. It can run again at any stage, once an accepted document has changed: that is a *later acceptance*. `sdlc accept` tells the two apart by the document's entry under `accepted:` in `status.yaml`: with an entry, the acceptance is a later one.
- A *batch* is one unit of work in the plan, and becomes one commit. Its tests are often committed first as a *working commit* (`sdlc batch red`). A working commit is one that `commits.is_working()` accepts: its header starts with `fixup! `, `squash! ` or `wip`, or its message has a `Working:` footer, which `sdlc batch red` adds. An *unpushed working commit* is one on the branch that no remote branch holds, and that `main` or `master` doesn't hold either. `build.has_working_commits()` is true when the branch holds one. The pre-push hook refuses to push a working commit, so in practice only `sdlc batch green`, which folds it, clears the condition. The *green commit* is the one commit that `sdlc batch green` makes once the project's gate commands pass: it folds the batch's working commits and its code together.
- When a document is accepted, its *content hash* (the first 16 hex digits of the file's SHA-256) is stored under `accepted:` in the ticket's `status.yaml`. `status.mismatches()` compares each stored hash with the file's hash now, and returns the documents that differ. Four places use it: `sdlc next` prints a `first:` line, the gate hook warns on each edit, the session-start line (`sdlc/session.py`) names the document, and `sdlc ship` refuses.
- A grill is *settled* when `grill.blocking()` in `sdlc/grill.py` returns nothing: no open blocker or major finding, and no reviewer left unrun.

**Tiers.** `/sdlc:triage` gives each ticket a tier from 0 to 3, which decides the documents it writes (see "Tiers" in `docs/design.md`):

| Tier | Documents | Grill |
| --- | --- | --- |
| 0 | None | None |
| 1 | A plan of one batch, with no spec. Its Context section stands in for the spec | None |
| 2 | Intent, spec, plan | One, after the plan, on the spec and the plan together |
| 3 | Intent, spec with a Risks section, plan with a How to revert section | On the spec, then on the plan |

**Templates.** Each template keeps its present sections and gains the new ones in place. The summary template, `templates/summary.md`, also changes, in one comment (R12). The summary is not a *document* in the sense of Terms: it isn't accepted, and the marker check doesn't read it. The guidance for each section stays a one- or two-line HTML comment, which the `brainstorm` skill removes when it writes the document. Templates don't repeat the writing rules: the `brainstorm` skill states them once, per document.

**The marker check.** A new function in `sdlc/accept.py` scans a document's text and returns the lines that hold the marker as plain text. A mention of the marker inside an inline code span or a fenced code block is not plain text, so a document can talk about the marker without being refused. `accept()` calls the function and refuses while any line is returned. The `sdlc advance` command calls it too, but only to warn: the draft still moves to its grill, which can help settle the question. A document that isn't valid UTF-8 is checked as R29 says. The check doesn't change how a document is hashed or committed.

**Departures.** During the build the plan is already accepted, so a new line in its Departures section changes its hash. This is wanted: `status.mismatches()` and its four users (see Terms) make the author see each departure, and `sdlc accept plan` records their consent. The build skill puts the line in the batch that makes the departure, and runs `sdlc accept plan` after the batch's green commit, on the author's word. An earlier acceptance is refused at the build stage (R27, D8). A departure that changes the spec's Requirements, Contracts or Decisions changes `spec.md` in the same batch, and the spec is accepted again the same way. The ship skill copies the Departures log into the summary.

**The record of the decision.** This ticket is tier 3, which asks for an ADR. The repo has no ADR folder yet (issue #15), so the decision is recorded as a row in the "Decisions taken" table of `docs/design.md`, the repo's present record of decisions. Issue #15 moves it into an ADR with the others.

## Decisions

- **D1. Only the marker is enforced in code.** The sections and the writing rules are guidance. Rejected: a document linter in `sdlc accept` that checks for the tier's sections. It would refuse old-shape documents of tickets in flight, against the intent's constraint that old documents stay valid. Rejected: a separate `sdlc check` command; it adds a command surface that `sdlc accept` and `sdlc advance` already cover.
- **D2. A marker inside an inline code span or a fenced code block doesn't count; one inside an HTML comment does, unless it is also in a code span.** A mention is written in backticks, as Markdown already marks literal text, and that holds inside a comment too. So a template comment can name the marker in backticks. Rejected: counting the marker only at the start of a line, which lets a marker in mid-sentence through. Rejected: counting it everywhere, which forces documents that discuss the marker to misspell it.
- **D3. `sdlc advance` warns and does not refuse.** The grill can help settle an open decision, and `sdlc accept` still refuses at the grill's end. Rejected: refusing, which keeps the grill from helping. Rejected: no check at all, which sends an open decision to the reviewers unannounced.
- **D4. A departure is signed off by accepting the plan again.** Rejected: leaving the Departures section out of the plan's content hash. It changes how every plan is hashed, and a departure would no longer need the author's consent.
- **D5. The decision is recorded in `docs/design.md`, not in a new ADR folder.** Rejected: starting `docs/adr/` here, which pre-empts issue #15's choice of folder and form.
- **D6. Code is found by a reduced form of CommonMark's rules, given exactly in R14 and R15.** They match what a Markdown viewer shows for the documents this plugin writes. The known differences: a fence's indentation isn't checked; a code span ends on its own line; a fence inside a blockquote (`> ` then a fence) isn't found; and an indented code block with no fence is plain text. Each of these differences makes the check count a marker that a viewer shows as code, never skip one that a viewer shows as text. One more difference goes the other way: a fence opened inside a list item and never closed runs to the end of the text here, while a viewer ends it with the list item. So a marker after it is skipped, though a viewer shows it as text. The fix is backticks or a fence. Rejected: CommonMark's full rules, which need a block parser for no gain here.
- **D7. The writing rules live in the `brainstorm` skill only.** The skill writes every document, so one statement reaches every author. Rejected: a rules comment in each template section, which repeats the rules in three files and lengthens the templates against the intent's constraint.
- **D8. At the build stage, a later acceptance refuses while the branch holds an unpushed working commit (R27).** This is a second new refusal in `sdlc accept`, beyond the marker check. It was added after the intent was first accepted, and the intent's acceptance constraint was changed to allow it. Rejected: relying on `sdlc batch green`, which already refuses once an acceptance commit sits on top of a working commit. That refusal comes only at the end of the batch, after the builder has done the work, and the way out is to rewrite commits by hand. The guard stops the acceptance before its commit is made.

## Contracts

**The marker check, in `sdlc/accept.py`:**

```python
MARKER = "[NEEDS DECISION]"

def open_decisions(text: str) -> list[tuple[int, str]]:
    """Each line that holds MARKER outside a code span or a fenced block,
    as (line number from 1, the line with outer whitespace stripped)."""

def document_text(path: Path) -> str:
    """The file's text, decoded as UTF-8 with errors="replace"."""
```

`advance(root, folder) -> dict` keeps its signature and its return value, and prints nothing. `cmd_advance` in `sdlc/cli.py` calls `advance()`, prints the `stage:` line, then calls `open_decisions(document_text(path))` for the draft and prints the warning below. `accept()` calls `open_decisions(document_text(path))` for its check 4 (R20).

**`sdlc accept <artifact>` refusal,** on stderr, exit code 1:

```text
sdlc: spec.md holds open decisions, so it can't be accepted:
  line 14: - **D2.** [NEEDS DECISION] Which file name?
  line 40: [NEEDS DECISION] What happens on a timeout?
Settle each one, or write it as deferred to a later document, without the marker.
```

For `plan.md` the last line reads instead:

```text
Settle each one, or move it to a follow-up issue. A plan has no later document to defer to.
```

**`sdlc advance` warning,** on stderr, after the usual `stage:` line on stdout, exit code 0:

```text
sdlc: plan.md holds open decisions. The grill can help settle them, and `sdlc accept` refuses until they are:
  line 22: [NEEDS DECISION] Which batch adds the hook?
```

**The marker and a deferred question.** The marker goes at the start of the unsettled item, in the section where its answer belongs. When the decision is made, the item is rewritten and the marker goes. A question that a later document answers is *deferred*: it names that document and carries no marker. A deferred question goes in the intent's Open questions, or in the spec's Decisions. A plan has no later document, so it can't defer. It settles every question, or names a follow-up issue for work outside this ticket: `Deferred to issue #41: a reviewer that checks the writing rules.`

```text
- **D3.** [NEEDS DECISION] Which file name: grill-spec.md or spec-grill.md?        <- an open decision
- **D3.** The file is grill-spec.md. Rejected: spec-grill.md, because ...          <- the same, settled
- Deferred to the plan: which batch adds the hook.                                 <- a deferred question
```

**`sdlc accept` refusal for R27,** on stderr, exit code 1. It names the document being accepted, as the marker refusal does. For the plan:

```text
sdlc: plan.md can't be accepted again while the batch in progress has an unpushed working commit.
Finish the batch with `sdlc batch green`, then run `sdlc accept plan` again.
```

**The intent template's headings,** in order: `## Problem`, `## Proposed outcome`, `## Affected users and systems`, `## Constraints`, `## Non-goals`, `## Open questions`.

**The spec template's headings,** in order: `## Summary`, `## Approach`, `## Decisions`, `## Contracts`, `## Requirements`, `## Failure handling`, `## Testing`, `## Out of scope`, `## Risks`. Decisions are written `- **D1.**`, requirements `- **R1.**`.

**The plan template's headings,** in order: `## Context`, `## What was found`, `## Batches`, `## The gate`, `## Decisions`, `## Departures`, `## How to revert`. `## The gate` lists the gate commands each batch must pass; it is not the gate hook, which blocks source edits before the plan is accepted. A Departures entry is one line:

```text
- Batch 2: the test for R4 now uses a temporary repo. Why: the fixture shared state between tests. Affects: R4, step 3.
```

At acceptance the Departures section holds the single line `None.`

**The STE rules,** as the `brainstorm` skill states them. An *instruction* is a sentence that tells the reader to do something, such as a plan's step: "Add `MARKER` to `sdlc/accept.py`." A *description* is a sentence that says what is or what happens, such as a requirement, a contract, or the plan's What was found: "`sdlc accept` refuses a document that holds the marker."

1. One instruction, or one behaviour, per sentence.
2. An instruction has 20 words at most. A description has 25 words at most.
3. Active voice: name who or what acts.
4. Instructions are in the imperative.
5. One name for each thing, taken from the code, the accepted documents, or the project's glossary where it has one. No synonyms.
6. Required behaviour uses "shall". No "should", "may", "appropriate", "as needed", "etc." or "and/or" in a requirement.

**The descriptive rules:** one topic per paragraph, active voice where something acts, one name for each thing. No limit on sentence length.

**Which rules apply:**

| Document | STE rules | Descriptive rules | Exempt |
| --- | --- | --- | --- |
| Intent | | | All of it |
| Spec | Requirements, Contracts, Failure handling | Summary, Approach, Decisions, Testing, Out of scope, Risks | |
| Plan | All of it | | |

## Requirements

The numbers are stable ids, not a sequence. A requirement added during the grill takes the next free number and sits in the group it belongs to, so R27 to R29 appear among the marker-check requirements.

**Templates**

- **R1.** The intent template shall hold the six headings of the Contracts section, in that order.
- **R2.** The intent template's comments shall ask for numbers in constraints. They shall say that an intent longer than one screen means the issue should be split.
- **R3.** The intent template's comment on Open questions shall say that a question left for a later document names that document and doesn't carry the marker.
- **R4.** The spec template shall hold the nine headings of the Contracts section, in that order.
- **R5.** The spec template's Decisions section shall show the form `- **D1.**`. Its comment shall ask each decision to name the alternative it rejected, and shall say that decision numbers are never reused.
- **R6.** The spec template's comment on Contracts shall say that the section is optional, and that it gives the exact signatures, file formats and command output of each changed interface.
- **R7.** The spec template's comment on Requirements shall give the form "When <trigger>, the system shall <behaviour>." It shall ask for the error cases, and for an example where a requirement could be read two ways.
- **R8.** The spec template's comment on Out of scope shall ask for two things: what is not built, and what must not change.
- **R9.** The plan template shall hold the seven headings of the Contracts section, in that order.
- **R10.** The plan template's Context section shall be marked tier 1 only, in the form the template already uses for How to revert: its comment starts "Tier 1 only; delete this section at tiers 2 and 3." At tier 1 every other section stays, except How to revert, which stays tier 3 only. The Context comment shall give the parts for a bug (observed, expected, root cause and how it was confirmed) and for a small change (the change, why, one acceptance criterion).
- **R11.** The plan template's Departures section shall hold `None.` and a comment that gives the one-line form of an entry. The comment shall say that an entry is added in the batch that makes the departure, that the first entry replaces `None.`, and that `None.` comes back when the last entry is removed.
- **R12.** The summary template, `templates/summary.md`, is the end-of-ticket summary that the `ship` skill writes. Its comment on "What changed from the plan" shall ask for every entry in the plan's Departures section.

**The marker check**

- **R13.** When `open_decisions()` reads a line that holds the marker outside any code span or fenced block, the system shall return that line's number, counted from 1, and its text with outer whitespace stripped. A line gives one entry, however many markers it holds. A line where one marker is in a code span and another is not is returned.
- **R14.** When the marker is inside an inline code span, `open_decisions()` shall not return that line for it. The rules for a code span, on any line outside a fence, inside an HTML comment or not:
  - A run of one or more backticks opens a span.
  - The span closes at the next run of exactly the same length on the same line. Runs of another length inside it are text.
  - A run with no closing run on its line is plain text.
  - A backtick preceded by a backslash, outside a span, is plain text and opens no span. Only that one backtick is escaped: the rest of its run is still a run, one shorter. A backslash preceded by another backslash is itself escaped, so `\\` followed by a backtick escapes nothing.

  Examples. Each line starts after its number and two spaces.

  ~~~~text
  1  a `[NEEDS DECISION]` b
  2  a ``x ` [NEEDS DECISION] ` y`` b
  3  a `[NEEDS DECISION] b
  4  a ``[NEEDS DECISION]` b
  ~~~~

  On lines 1 and 2 the marker is inside a span and doesn't count. On line 2 the single backticks don't close the double run. On lines 3 and 4 no run has a closing run of its length, so the marker counts. In ``Use \` then [NEEDS DECISION] then ` here``, the first backtick is escaped, so the last one has no closing run, and the marker counts.
- **R15.** When the marker is inside a fenced code block, `open_decisions()` shall not return that line. The rules for a fence:
  - A line's *prefix* is its leading whitespace, together with any list markers among it. A list marker is `-`, `*` or `+`, or digits followed by `.` or `)`, and then a space. Nested markers, such as `- 1. `, all belong to the prefix.
  - A line *opens* a fence when, after its prefix, it starts with three or more backticks or three or more tildes. Text after the run is the info string. A backtick run whose info string holds a backtick opens no fence.
  - A line *closes* the fence when, after its prefix, it holds only a run of the fence's character at least as long as the opening run, and optional trailing whitespace.
  - The opening line, the closing line and every line between them are inside the fence.
  - A fence that never closes runs to the end of the text.

  Examples. Each line starts after its number and two spaces.

  ~~~~text
  1  ```python
  2  [NEEDS DECISION]
  3  ```text
  4  ````
  5     ~~~
  6  ```
  7  ~~~
  8  ``` `x` [NEEDS DECISION]
  9  - ```sh
  10    sdlc accept plan
  11    ```
  12  [NEEDS DECISION] Which batch?
  ~~~~

  Line 1 opens a fence, with the info string `python`. Lines 2 and 3 are inside it: a closing line can't carry text. So the marker on line 2 doesn't count. Line 4 closes the fence with a longer run of the same character. Line 5 opens a tilde fence, after leading whitespace. Line 6 is inside it, because backticks don't close a tilde fence. Line 7 closes it. Line 8 opens no fence, because its info string holds a backtick, so its marker counts. Line 9 opens a fence after the prefix `- `. Line 11 closes it, so the marker on line 12 counts.
- **R16.** When the marker is inside an HTML comment and not in a code span, `open_decisions()` shall return that line. Examples: it returns `<!-- [NEEDS DECISION] the timeout -->`. It doesn't return ``<!-- a deferred question doesn't carry `[NEEDS DECISION]` -->``.
- **R29.** When a document isn't valid UTF-8, `sdlc accept` and `sdlc advance` shall decode it with `document_text()` and run the marker check on the result. They shall not stop with an error for that reason. A document with no marker shall be accepted as it is today.
- **R28.** Each of the templates `intent.md`, `spec.md`, `plan.md` and `summary.md` shall name the marker only inside code spans. `open_decisions()` shall return nothing for each template.
- **R17.** `open_decisions()` shall match the marker exactly, with its case. Example: `[needs decision]` and `[NEEDS DECISION ]` don't count.
- **R18.** When `sdlc accept <artifact>` runs and `open_decisions()` returns lines for that document, the system shall refuse with the message of the Contracts section and exit code 1. The system shall change no file and make no commit.
- **R19.** R18 shall apply to the intent, the spec and the plan, at every tier, on a first acceptance and on every later acceptance.
- **R20.** `sdlc accept` shall run its checks in this order, and stop at the first that fails. The checks marked new are this ticket's.
  1. The ticket's tier has this document.
  2. The document's file exists.
  3. On a first acceptance, the stage is the one where this document is accepted. On a later acceptance, `status.mismatches()` lists the document, and then, at the build stage, no unpushed working commit exists (R27, new).
  4. The marker check (R18, new).
  5. On a first acceptance at a stage that has a grill, the grill is settled (`grill.blocking()` returns nothing).
- **R21.** When `sdlc advance` runs and `open_decisions()` returns lines for the draft, the system shall move the stage and commit the draft as it does today. It shall also print the warning of the Contracts section on stderr, and exit with code 0.
- **R27.** When `sdlc accept` runs as a later acceptance, the stage is `build`, and `build.has_working_commits()` is true, the system shall refuse with exit code 1 and the message of the Contracts section. At any other stage this check doesn't run. The system shall change no file and make no commit.

**Skills and docs**

- **R22.** The `brainstorm` skill shall state the STE rules, the descriptive rules and the table of which apply, as the Contracts section gives them. It shall not claim STE compliance.
- **R23.** The `brainstorm` skill shall say when to write the marker: for a question the document itself must answer before acceptance. It shall say how to defer a question: name the later document that answers it, without the marker. It shall say that a plan can't defer, and settles every question or names a follow-up issue. It shall give the three example lines of the Contracts section, and where each goes. Its self-check shall look for the marker before handing over.
- **R24.** The `build` skill shall say, for a departure: add a line to the plan's Departures section in the batch that makes the departure, and stop for the author. The first entry replaces `None.`. When the plan has no Departures section, because it was written from the old template, add `## Departures` with the first entry, just before `## How to revert`, or at the end when there is none. The author agrees to the departure, or refuses it, at that stop, before the green commit. Ignore the mismatch warnings of `sdlc next` and the gate hook until the batch's green commit. After that commit, run `sdlc accept plan`: it records the consent already given. When the departure changes anything in the spec's Requirements, Contracts or Decisions, change `spec.md` in the same batch, and accept the spec again the same way.
- **R25.** The `ship` skill shall list every entry of the plan's Departures section under "What changed from the plan". A plan with no Departures section counts as `None.`. It shall also compare the files the ticket's commits changed with the files listed under each batch's **Files:** entry. The changed files are the output of `git diff --name-only <base>...HEAD`, from the merge-base with the base branch (`main`, or else `master`, as `commits.BASE_REFS` names them), less every path in the ticket's feature folder. It shall add each file that no batch lists as a departure the log missed. The summary is the record of these late departures. The `ship` skill shall not change `plan.md`.
- **R26.** `docs/design.md` shall describe the intent's six sections, the spec's Decisions and Contracts, the plan's Context and Departures, and the marker. Its "Decisions taken" table shall gain a row for the marker and the writing rules.

## Failure handling

- When the document isn't valid UTF-8, see R29.
- When a document has a fence that never closes, the check shall skip every line after the fence. A marker after it doesn't count (R15).
- When a backtick run has no closing run on its line, the check shall read the backticks as plain text. A marker after them counts (R14).
- When `sdlc accept` refuses for the marker, the stage, the hashes and the grill records shall stay as they were. Running it again after the fix shall succeed with no other step.
- When the build makes a departure and the author refuses it, the builder shall undo the departure before the batch's green commit, and put `plan.md` back exactly as it was accepted: `None.` back when the line was the only entry, or the whole `## Departures` section removed when the builder added it to an old-shape plan. The plan's hash then matches its acceptance again.

## Testing

- **R1 to R12** are tested in `tests/test_templates.py`, by headings and their order, and by key phrases in the comments. The existing test `test_the_intent_template_has_the_playbooks_five_sections` is replaced by one for the six headings. The old name refers to the AI-native SDLC playbook, Anthropic's published guide to the intent, spec, plan, build and review chain, whose intent had five sections.
- **R28** is a test in `tests/test_templates.py` that runs `open_decisions()` on each of the four templates and expects an empty list.
- **R13 to R17** are unit tests of `open_decisions()` in `tests/test_accept.py`. They cover at least these cases:
  - each numbered example line of R14 and R15, and both examples of R16;
  - two markers on one line, which give one entry;
  - one marker in a code span and one outside it on the same line, which give one entry;
  - a fence that never closes, and a backtick run that never closes;
  - an escaped backtick before a marker, an escaped backtick at the start of a longer run, and a double backslash before a backtick (R14);
  - a tilde fence that backticks don't close, and a closing run longer than the opening run;
  - a fence indented inside a list item, and a fence opened on a list-item line (`- ```sh`) with a marker after its closing line;
  - a lower-case marker and a marker with an extra space (R17);
  - a text with no marker, which gives an empty list.
- **R18 to R21** run `accept.accept()` and `accept.advance()` against a feature folder from the existing `feature` fixture in `tests/conftest.py`, and the `sdlc` command for the message and exit code. They cover each artifact, a later acceptance, the order of checks (a marker in a document whose grill is unsettled gives the marker message), and the advance warning. Three tests cover R29: `accept()` on a document that isn't valid UTF-8 and holds no marker (accepted); `accept()` on one that holds the marker (refused, with its line); `sdlc advance` on a draft that isn't valid UTF-8 and holds the marker (moves the stage, warns, exit code 0). One test runs a later acceptance at the build stage that both holds the marker and has a working commit, and expects the R27 message, which proves that check 3 runs before check 4.
- **R27** makes a red working commit in a feature folder's repo, changes the accepted plan, and runs `accept.accept()`: it refuses, and the status and the commits stay as they were. After `sdlc batch green`, the same acceptance succeeds. A test of `sdlc accept spec` at the build stage with a working commit expects the message to name `spec.md` and `sdlc accept spec`. A second test makes a working commit at the `review` stage and accepts a changed spec: R27 doesn't refuse it.
- **R22 to R25** are tested in `tests/test_templates.py` by key phrases: the marker in backticks in the `brainstorm` skill, "Departures" in the `build` and `ship` skills. Whether an agent follows the rules is not tested automatically; the grill and the author check that.
- **R26** is checked by reading. `docs/design.md` has no test.

## Out of scope

**Not built:**

- A check of a document's sections or headings in code (D1).
- A `sdlc check` command (D1).
- A grill reviewer that checks the writing rules.
- Parts of the *reference templates*: a set of document templates for the AI-native SDLC playbook, kept outside this repo, that issue #27 compared with these. Not taken: their metadata tables, gate sections, Part A / Part B split, iDesign sections, verification map table, escalation checklist and parallel groups.
- An ADR folder (issue #15).
- Migrating old documents, in this repo or another project.

**Must not change:**

- How a document is hashed, and the `Accepted:` footer of an acceptance commit.
- The grill-settled check before acceptance, and the grill records.
- `status.mismatches()`, and the four places that use it (see Terms).
- Tier 0, which writes no documents.
- The PR template and the issue template.
- The behaviour of `sdlc accept` and `sdlc advance` for a document without the marker, except R27 at the build stage. The present tests of `tests/test_accept.py` pass unchanged.

## Risks

- **Every project that runs the plugin picks this up on its next update.** A document that quotes the marker in plain text, outside backticks, is now refused. That is unlikely before this change, since the marker is new. The refusal names the line, so it is noticed at once and fixed by adding backticks.
- **A marker hidden after an unclosed fence is skipped** (R15). The rendered document shows that text as code, so the author sees the fence is wrong. The exception is a fence opened inside a list item and never closed (D6): the page looks right, and only the grill or the author reading the source catches it.
- **Departures add an acceptance step during the build.** A builder that forgets it is stopped by `sdlc ship`, which refuses while the plan's hash doesn't match.
- **The writing rules are guidance only.** A document can break them and still be accepted. The grill and the author are the check; a later ticket can add a reviewer if that proves weak.
- **The commits that change templates and skills are breaking.** `breaking_paths` in `.claude/sdlc.yaml` lists the paths whose commits must be marked breaking (`feat!:` or a `BREAKING CHANGE:` footer), and `templates/**` and `skills/**` are among them. A project that updates the plugin sees the mark in the commit history.
- **Undoing it:** revert the ticket's commits. Documents written in the new shape stay readable: extra sections do no harm, and the marker becomes plain text again.
- **The decision record:** a row in the "Decisions taken" table of `docs/design.md` (D5), moved into an ADR by issue #15.
