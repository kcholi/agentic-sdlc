---
name: design
description: Write the current ticket's design.md from its issue and the code, run one fresh-context review at tier 2, and record the author's acceptance. Use at the design stage of an sdlc ticket, or when /sdlc:next hands over to it. It writes the document only, never code.
---

# Design: one document, drafted, reviewed once, accepted once

You turn an issue into the ticket's `design.md`. You write that one file in the ticket's folder and no code: a hook blocks source edits until the design is accepted, and it is right to.

The `sdlc` command is on the path. It records the acceptance. Never write `status.yaml` by hand, and don't commit `design.md` yourself: the acceptance commit is its first commit.

## 1. Find where the ticket stands

Run `sdlc status`. It gives the issue, the tier and the stage.

- If it says the branch has no ticket folder, stop and tell the author to run `/sdlc:triage`.
- If the stage isn't `design`, this skill has nothing to do. Tell the author to run `/sdlc:next`.

The ticket's folder is `<features_dir>/<issue>-<slug>/`, with `features_dir` from `.claude/sdlc.yaml`.

**Resuming.** If `design.md` already exists, a session broke off. Read it, tell the author in two lines where it stands, and carry on from there.

**A ticket started before this skill existed** may have an `intent.md`, `spec.md` or `plan.md` in its folder. Write `design.md` from them, and leave those files untouched. An accepted one that changes would block the ship.

## 2. Read, then draft

Read, in this order, as much as the document needs:

1. The issue: `sdlc issue view <number>`. It is the intent. Link it in the document; don't restate it.
2. The project's rules: `CLAUDE.md` or `AGENTS.md`, its design docs, `.claude/sdlc.yaml`, and the document named by `architecture` in those settings, if set. That document records the project's components, the volatility each encapsulates, and the rules for which may call which. If the setting names something that isn't a readable file (missing, or a directory), tell the author in one line and go on as if the setting were empty. In autopilot that line goes in the hand-over; it is not a stop.
3. The code the work touches. Read it closely enough to name the files, the interfaces that change and the tests that already pin them.

Never ask the author something the repo answers.

**Too big?** If the work is several things that could each ship alone, say so first, and propose splitting it into issues.

Then write the whole document in one go from `${CLAUDE_PLUGIN_ROOT}/templates/design.md`, as `design.md` in the ticket's folder. Remove the template's comments and the sections it marks for another tier.

| Tier | What the document holds |
| --- | --- |
| T1 | Why and what, Behaviour, Plan. Usually one batch. For a bug: observed, expected, and the confirmed root cause |
| T2 | All sections: Design with the exact interfaces that change, Decisions with the rejected alternative, and Risk and revert when a revert isn't enough |

Rules that the later stages depend on:

- **Behaviours are numbered** R1, R2 and so on, one each, never renumbered. The tests, the review and the PR all point at these numbers.
- **The plan lists files and tests, not steps.** Each batch is one commit that passes the project's checks alone. It names every file it touches and each test with the R it proves. Don't write code bodies: the builder decides how, within the interfaces stated here.
- **Each batch is marked** `red-first`, `after` or `none`. `red-first` is the default and is mandatory for a bug fix. `after` and `none` need a reason.
- **Where it lands**: at tier 2 when the architecture document was read: a short note in `## Design` that names the components the ticket changes or adds (a new one is named as new), the volatility each encapsulates, and each new call between components with the rule that allows it. Where the ticket adds another variant of a volatility the document names, say how it extends the component rather than editing it. At tier 1 there is no such note.

## 3. Settle the real decisions

A choice that the repo can't settle goes in the document as `[NEEDS DECISION]` with its options. Ask the author about each one with the question dialog, one at a time, with your recommendation first and marked. Most tickets have none to three. Then replace each marker with the answer. A question left on purpose for later is written as deferred, without the marker.

**In autopilot** (`sdlc next` prints `autopilot: on`), take the recommended option yourself, and record it under Decisions as `Dn (autopilot). X over Y, because ...`. Keep the Decisions section at tier 1 for this. Still ask the author when there is no clear recommendation, or when the choice is hard to undo.

`sdlc accept` refuses the document while a marker is left outside code.

## 4. Review it, at tier 2 only, or in autopilot, at tier 1 too

With autopilot off, a tier 1 design is not reviewed.

The session that wrote a document reviews it badly: it takes what it remembers for what the text says. So the review is done by the plugin's agent `sdlc:reviewer`, which starts with no history. Run it once. If `.claude/sdlc.yaml` has `models: {reviewer: ...}`, pass that as the agent call's `model`.

Its brief is facts and paths only. Never include your reasoning, or what the author said:

```
Review the design for issue #<number>, "<title>".

Document: <path to design.md>
The issue: `sdlc issue view <number>`
The project's decisions: <CLAUDE.md or AGENTS.md, the design docs, .claude/sdlc.yaml>
The architecture: <path>
```

Only at tier 2 does the brief have the `The architecture:` line, and only when the architecture document was read. It names the document's path from the settings, as `The architecture: <path>`. At tier 1 in autopilot, leave it out: a tier 1 design has no Where it lands note to check.

It returns `FINDING ... END` blocks, or `NO FINDINGS`. A timeout or an error isn't a clean result: run it once more, and if it fails again tell the author.

For each finding, check it against the code yourself. You wrote the document, so a wish to defend it is not evidence.

- **You agree:** fix the document. Most findings are this.
- **You disagree, and something the reviewer could have read shows it:** decline it, with that evidence.
- **You disagree, but only something outside the files shows it,** such as a decision made in conversation: ask the author with the question dialog: fix, decline, or discuss.

**In autopilot,** these are stops, put to the author: a finding in that last group, a reviewer that fails twice, and a blocker in the first pass that needs a second, when the second pass still leaves a blocker.

Run a second pass only if a blocker changed the approach. Then add the section the acceptance checks, at the end of the document:

```
## Review

Reviewer: <n> findings (<b> blockers, <m> majors, <k> nits), <date>
<or: Reviewer: NO FINDINGS, <date>>

Declined:
- <each declined blocker or major, with the evidence>
```

Leave out the `Declined` list when nothing was declined. Don't list the fixed findings one by one: the document now says what they asked for.

## 5. Hand over

**In autopilot,** first score the work again by the triage skill's rubric, now that the document says what will change. If a score rose, record it: `sdlc retier --tier <the higher of the current tier and the tier the scores give> --scores <B,N,R> --reason "<why>"`. Never lower a score, or use `--lower`, without the author's word. If the tier must rise, that is a stop: ask the author before recording it. A tier that rises to 2 owes what tier 2 holds: add the missing sections, the Where it lands note included when the architecture document was read, and run the review again with the tier 2 brief, replacing the `## Review` section with the new pass's. With a score of 3, the `--auto` acceptance below refuses, and the author accepts. Then run `sdlc accept design --auto`:

- If it accepts, push the branch, tell the author in a few lines what the design decided and what the review changed, and run `sdlc:next` with the Skill tool.
- If it refuses because the files can't be read, write each batch's `**Files:**` entry as plain paths in backticks and run it again. Don't leave a file out, or reword the document, to get past a refusal.
- If it refuses for any other reason, show the author the reasons and go on below, as with autopilot off. Once they accept, push and run `sdlc:next`.

With autopilot off:

Tell the author the file is written, with its path, in one or two lines. Name anything you decided without asking, and at tier 2 what the review found and changed. Then ask with the question dialog:

- **Accept and go on to the build**
- **Accept and stop here**
- **Change it**: they say what, you change it, and ask again

Only the author's choice counts as acceptance, except `sdlc accept design --auto` in autopilot. Never run plain `sdlc accept design` without their word. On acceptance, run:

```sh
sdlc accept design
```

It makes one commit with `design.md`, its content hash and the `Accepted: design` footer, and moves the stage to `build`. If it refuses, show the author its message: it says what is missing.

Push the branch, so the draft PR shows the document. Then tell the author the ticket is at `build` and that `/sdlc:next` carries on. Stop there unless they chose to go on or the ticket is in autopilot.

## When the accepted design must change

During the build, a departure that leaves every R as written goes in the batch's commit body; see the build skill. A departure that changes an R is a change to the document: edit `design.md`, tell the author what changed and why, and on their word run `sdlc accept design` again.

## What this skill never does

- It never writes or changes code, tests or configuration.
- It never accepts the design for the author, except `sdlc accept design --auto` in autopilot.
- It never edits an accepted design without saying so.
