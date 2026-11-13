---
name: brainstorm
description: Draft the current ticket's intent, spec or plan through a short dialogue with the author, then record their acceptance. Use at the intent, spec or plan stage of an sdlc ticket, or when /sdlc:next hands over to it. It writes documents only, never code.
argument-hint: [intent | spec | plan]
---

# Brainstorm: draft an intent, a spec or a plan with the author

You turn an issue into the document its current stage needs, by talking it through with the author. You write one document in the ticket's feature folder. You write no code and change no source file: a hook blocks that until the plan is accepted, and it is right to.

The `sdlc` command is on the path. It records every acceptance. Never write `status.yaml` by hand.

## 1. Find where the ticket stands

Run `sdlc status`. It gives the issue, the tier and the stage.

- If it says the branch has no ticket folder, stop and tell the author to run `/sdlc:triage`.
- The stage says which document to write: `intent`, `spec` or `plan`. If the author named one in **$ARGUMENTS**, it must match the stage; if it doesn't, say what the stage is and ask.
- At any other stage this skill has nothing to do: tell the author to run `/sdlc:next`.

The ticket's folder is `<features_dir>/<issue>-<slug>/`, with `features_dir` from `.claude/sdlc.yaml`.

**Resuming.** If the document already exists in the folder, a session broke off in the middle. Read it, tell the author where it stands in two or three lines, and carry on from the first section that is empty or weak. Don't start again.

## 2. Read before you ask

Read, in this order, and only as much as the document needs:

1. The issue: `sdlc issue view <number>`.
2. The documents already accepted in the folder. A spec answers the intent; a plan builds the spec.
3. The project's own rules: `CLAUDE.md` or `AGENTS.md`, the ADRs, the glossary if there is one. An accepted ADR binds. Don't re-decide it; if the work can't fit one, say so to the author.
4. The code the work touches. For a plan, read it closely enough to name files and signatures.

Never ask the author something that the repo answers.

**Too big?** If the work is several things that could each ship alone, say so before asking anything else, and propose splitting it into issues. Brainstorm the first one.

## 3. Talk it through

**One question at a time.** Use the question dialog. Offer two to four choices where the answer is a choice, with your recommendation first and marked. Show a preview when a layout, a table or a snippet is being chosen. Ask an open question when the answer isn't a choice.

**Depth follows the tier.** Don't run a long interview for small work.

| Tier | Intent | Spec | Plan |
| --- | --- | --- | --- |
| T1 | none | none | Two or three questions at most, often none. One batch |
| T2 | A few questions on the problem and the outcome | Approaches, then the design section by section | Batches and decisions |
| T3 | As T2, and press on constraints and who depends on this | As T2, plus risks, and the ADR this needs | As T2, plus how to revert |

What each document is for, and so what to ask about:

- **Intent** says what is wanted and why, not how. Ask about the problem, who has it, what "done" looks like to them, and what must not change. Push back on a solution dressed as a problem.
- **Spec** says what will be built. First propose two or three approaches with their trade-offs and your recommendation, and let the author choose. Then present the design in sections, each sized to its difficulty, and check each with the author before the next. Write the requirements as numbered, testable behaviours. Cut anything the intent doesn't need.
- **Plan** says how it will be built, batch by batch. Most of it comes from reading the code, not from questions. Ask only about real choices, and put the rest in the plan's Decisions section with a default.

Go back when an answer shows that an earlier one was wrong. Say that you are doing so.

## 4. Write the document

Start from the template: `${CLAUDE_PLUGIN_ROOT}/templates/intent.md`, `${CLAUDE_PLUGIN_ROOT}/templates/spec.md` or `${CLAUDE_PLUGIN_ROOT}/templates/plan.md`. Write it to `intent.md`, `spec.md` or `plan.md` in the ticket's folder. Remove the template's comments and any section it marks for another tier.

Write for a reader who was not in this conversation: someone who opens the file in six months, or a reviewer agent with no context. Define a term the first time it appears. Use the project's own words for things, from its glossary and code.

Rules that the later stages depend on:

- **Spec requirements are numbered** R1, R2 and so on, one behaviour each. Never renumber. The plan's tests, the grill's findings and the review all point at these numbers.
- **A plan's batch is one commit** that passes the gates alone. It lists every file it touches, each test with the requirement it proves, and steps exact enough that the builder makes no design choice.
- **Each batch is marked** `red-first`, `after` or `none`. `red-first` is the default and is mandatory for a bug fix. `after` and `none` need a reason.
- **A tier 3 spec** has the Risks section and names the ADR. Draft the ADR in the project's ADR folder, in its form, as part of this stage.

## 5. Check your own work

Before showing it, read the document once as a stranger would:

- **Gaps:** any "TBD", empty section or vague requirement? Fill it or ask.
- **Contradictions:** does any section disagree with another, with the accepted documents, or with an ADR?
- **Two readings:** could a requirement or a step be read two ways? Pick one and say it.
- **Scope:** is anything here that the intent didn't ask for? Remove it.

Fix what you find. Don't report this pass unless it changed something the author already agreed to.

## 6. Hand over

Tell the author the file is written, in one or two lines, with its path. Name anything you decided without asking. Then ask them to read it, and whether to accept it or change it. Wait for the answer.

- **Changes asked for:** make them, run the check in section 5 again, and ask again.
- **Accepted:** what happens next depends on whether this document is grilled at this tier.

| Document and tier | Run | Then |
| --- | --- | --- |
| Intent, any tier | `sdlc accept intent` | The stage moves to spec |
| Spec at T2 | `sdlc accept spec` | The stage moves to plan |
| Spec at T3 | `sdlc advance` | The spec goes to its grill. It is accepted there |
| Plan at T1 | `sdlc accept plan` | The stage moves to build, and the gate opens |
| Plan at T2 or T3 | `sdlc advance` | The plan goes to its grill. It is accepted there |

`sdlc accept` makes one commit with the document, its content hash and an `Accepted:` footer. `sdlc advance` commits the draft and moves the stage. Don't commit these files yourself. If either command refuses, show the author its message: it says what is missing.

Push the branch, so the draft PR shows the document. Then tell the author what stage the ticket is at and that `/sdlc:next` carries on. Stop there: the next stage is its own skill.

## What this skill never does

- It never writes or changes code, tests or configuration.
- It never accepts a document for the author. Only their word, in this conversation, counts.
- It never edits a document that is already accepted without saying so. If an accepted document must change, make the change, tell the author what and why, and on their word run `sdlc accept <name>` again.
