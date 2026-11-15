---
name: grill
description: Test the current ticket's spec or plan before it is accepted. Runs fresh-context reviewers over it, records every finding in the stage's grill record, then walks the author through the findings and applies the fixes. Use at the grill-spec or grill-plan stage of an sdlc ticket, when /sdlc:next hands over to it, or to resume a grill that a session left unfinished.
---

# Grill: test a spec or a plan before it is accepted

The session that wrote a document reviews it badly: it takes what it remembers for what the text says. So the review is done by agents that start with no history, and you, who hold the context, answer their findings in front of the author.

Everything is recorded in the stage's grill record in the ticket's folder, through the `sdlc grill` command: `grill-spec.md` at `grill-spec`, with findings `S1`, `S2`…, and `grill-plan.md` at `grill-plan`, with findings `P1`, `P2`…. A ticket that already has an old `grill.md` keeps using it, with `G` ids. Never write a grill record or `status.yaml` by hand. Because the record is complete, this skill can stop at any point and resume later.

## 1. Find where the grill stands

Run `sdlc status`, then `sdlc grill next`. If the first says the stage isn't `grill-spec` or `grill-plan`, there is nothing to grill: tell the author to run `/sdlc:next`.

`sdlc grill next` always says the one thing to do now. Do it, then run it again. Repeat until it says `done`.

| It prints | Do |
| --- | --- |
| `start a round` | Section 2 |
| `reviewer: <name>` | Section 3 |
| `branch: <id>` | Section 4 |
| `nits: <ids>` | Section 5 |
| `done` | Section 6 |

If you are resuming, tell the author in two lines where things stand (`sdlc grill counts`) before you carry on.

## 2. Start a round

```sh
sdlc grill round
```

It prints the round's number and its reviewers, which depend on the tier and the stage. What is reviewed:

| Stage | Document under review | Rests on |
| --- | --- | --- |
| `grill-spec` (T3) | `spec.md` | `intent.md` |
| `grill-plan` at T3 | `plan.md` | `spec.md`, `intent.md` |
| `grill-plan` at T2 | `plan.md` and `spec.md` together | `intent.md` |

If it refuses because three rounds have run, go to section 7.

## 3. Run a reviewer

The reviewers are this plugin's agents: `sdlc:zoom-out`, `sdlc:naive-reader`, `sdlc:critic`, `sdlc:readiness`.

**Order.** If `zoom-out` is in the round, run it first and alone. If it returns a blocker, record its findings, mark it as run, and go straight to the walk for that blocker (section 4, with `sdlc grill show <id>`): the other reviewers wait until it is settled, since their work may be wasted. Otherwise, start all the remaining reviewers at once, in one message, so that they run in parallel.

**The brief.** A reviewer knows nothing but what you put in its brief, and that is deliberate. Give it facts and paths. Never give it your reasoning, the author's answers, or why the document says what it says.

```
Round <n> of the grill on issue #<number>, "<title>".

Review: <path to the document, or both paths at T2>
It rests on: <paths>
The project's decisions: <the ADR folder, the glossary, CLAUDE.md or AGENTS.md, .claude/sdlc.yaml>

Settled already, don't raise again:
<each settled branch's id and title, or "nothing yet">

<round 2 and later, for zoom-out only>
Review only what the grill added. This is the change since the first draft:
<the output of `git diff <the draft's commit>..HEAD -- <the document>`>
```

Find the draft's commit with `git log --format=%h --grep="draft for the grill" -1 -- <the document>`.

**The model.** If `.claude/sdlc.yaml` has an entry for the reviewer under `models`, pass it as the agent call's `model`. Otherwise pass none, and the agent's own default holds.

**Record what comes back.** A reviewer returns `FINDING ... END` blocks, or `NO FINDINGS`.

1. Merge duplicates. Two reviewers who found the same thing make one branch: record the more severe one. If the same thing is already recorded from another reviewer, don't add it again. If you find two recorded branches that say the same thing, close the less severe one: `sdlc grill duplicate <id> --of <the one that stays>`.
2. Compare with the record (`sdlc grill show`). A finding that repeats a deferred or rejected branch is dropped. A finding that says an earlier fix is wrong reopens that branch: `sdlc grill reopen <id> --reason "<what is still wrong>"`.
3. Add each remaining finding, copying the reviewer's words and its severity exactly:

   ```sh
   sdlc grill add --title "<title>" --severity <severity> --reviewer <name> \
     --targets "<targets>" --why "<why>" --recommendation "<recommendation>"
   ```

4. Mark the reviewer: `sdlc grill reviewer <name> --status ran`.

**A reviewer that fails.** A timeout, an error, or a reply that is neither findings nor `NO FINDINGS` is a failure, not a clean result. Run it once more. If it fails again:

```sh
sdlc grill reviewer <name> --status not-run --reason "<what happened>"
```

Tell the author. The document can't be accepted until that reviewer runs, or the author says to go on without it: `sdlc grill reviewer <name> --status deferred --reason "<the author's reason>"`.

## 4. Walk a branch with the author

`sdlc grill next` printed an open blocker or major. First take a stance on it. You wrote the document, so a wish to defend it is not evidence that the reviewer is wrong.

| Stance | When | You must give |
| --- | --- | --- |
| `fix` | The finding is right | The exact change to the document |
| `contest` | The finding is wrong, and something the reviewer could have read shows it | That evidence: a file and symbol, an ADR, a line of the document |
| `escalate` | The finding is wrong, but only something outside the files shows it, such as a decision made in conversation | What that is. The author decides |

Rules that the command enforces, and that you follow in spirit too:

- A `naive-reader` finding can't be contested. If a fresh reader couldn't follow the text, the text is missing something.
- "It was intended" is not evidence. If you can't cite something the reviewer could have read, the stance is `fix` or `escalate`.
- Never change a finding's severity. If you think a blocker is a nit, contest it and say why.
- Don't add text to the document only to satisfy a reviewer. Add it when a human reader needs it.

```sh
sdlc grill stance <id> --stance <stance> [--evidence "<evidence>"]
```

Then put it to the author, with the question dialog. Show the finding, who raised it, your stance and what you propose. Offer:

| Your stance | The author's choices |
| --- | --- |
| `fix` | Apply the fix · Defer it · Discuss |
| `contest` | Agree, no change · Overrule, fix it · Discuss |
| `escalate` | Confirm, no change · Add it to the document · Discuss |

Act on the answer:

- **A fix:** edit the document, then `sdlc grill apply <id> --resolution "<what changed>"`. It makes one commit with the footer `Grill: <id>`. Don't commit it yourself.
- **No change:** `sdlc grill reject <id> --reason "<the evidence, or the author's reason>"`.
- **Defer:** `sdlc grill defer <id> --reason "<the author's reason>"`. A deferred branch is carried into the PR.
- **Discuss:** talk it through. If the talk raises a new question, add it under this branch with `sdlc grill add --parent <id> ...` and walk it too.

One branch at a time. Show escalations first when several are open, since they need the author's knowledge and not only their approval.

## 5. Settle the nits

Show the open nits as one list, each in a line. Ask the author once: decline them all, or pick some to fix.

- Fix the chosen ones as in section 4.
- Then `sdlc grill decline-nits` settles the rest together.

## 6. When a round is done

Look at what this round did (`sdlc grill show`).

- **It raised a blocker or a major and the document changed:** the fixes need checking. Start another round (section 2). The same reviewers run on the changed text, and `zoom-out` looks only at what the grill added.
- **It raised no new blocker or major:** the grill has settled. Go on to acceptance.

**Acceptance.** Tell the author what the grill found and what changed, in a few lines: how many findings by severity, how many fixed, and each deferred branch by name. Ask whether they accept the document. On their word:

- At T2, if the grill changed the already accepted spec, first run `sdlc accept spec`.
- Then `sdlc accept spec` at `grill-spec`, or `sdlc accept plan` at `grill-plan`.

If the command refuses, it lists what is still open. Go back to `sdlc grill next`.

Push the branch. Tell the author the stage the ticket is now at, and that `/sdlc:next` carries on.

## 7. When three rounds haven't settled it

Stop. A document that three rounds can't settle usually has a problem that fixes won't reach. Give the author the three choices:

1. **Accept it as it is.** Every open blocker and major must then be deferred, with their reason.
2. **Go on:** `sdlc grill round --extra` starts a fourth round.
3. **Return to drafting.** The approach needs rethinking, with `/sdlc:brainstorm`.

Say which you would choose and why.

## What this skill never does

- It never accepts a document for the author, and never defers or rejects a branch without their word.
- It never tells a reviewer what the author thinks, or what answer is hoped for.
- It never counts a reviewer that failed as one that found nothing.
- It never changes code. Fixes are to the spec and the plan.
