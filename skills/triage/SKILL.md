---
name: triage
description: Start work on a GitHub issue the sdlc way. Gives the issue a tier (0, 1 or 2), which decides whether it needs a design and a review, then makes its branch, feature folder and draft PR. It can also file an issue without starting it, after checking the open issues for one that already covers the idea. Use when the author wants to start a feature, fix or chore, names an issue number to work on, asks what tier something is, or wants an idea filed for later.
argument-hint: <issue number, or a description of the work> [--file-only]
---

# Triage: give an issue a tier and a place to work

You are starting a piece of work. Nothing is built in this skill. It ends with a branch, a feature folder and a draft PR, and hands over to `/sdlc:next`. In autopilot, it runs the next stage itself (section 6).

Or the author only wants an idea filed: then it ends with an open issue and nothing else, no branch, no folder, no change to the checkout (section 2).

The author asked for: **$ARGUMENTS**

The `sdlc` command is on the path. It does every step that must be exact. Never call `gh` yourself and never write `status.yaml` by hand.

## 1. Check the project is set up

If `.claude/sdlc.yaml` doesn't exist, stop and tell the author to run `/sdlc:init` first.

## 2. Find or create the issue

Take `--file-only` out of the arguments first, and read what is left as a number, a description or nothing.

- **A number was given:** run `sdlc issue view <number>` and read it.
- **A description was given:**
  1. Draft a title and a body with four short parts (what is wanted, why now, what it touches, done when), from the description and the code. No interview.
  2. Search the open issues: `sdlc issue search "<a few key words from the draft>"`. Use plain words: no `:`, no leading `-`, no `OR` or `NOT`, which GitHub's search reads as qualifiers and operators. Read a likely hit with `sdlc issue view <number>` before judging it. If a hit covers the idea, the work goes there: say so, with the issue as the search names it, number and title. Create nothing unless the author says the new issue is still wanted. If the author still wants the new issue, go on to step 3. Otherwise, without `--file-only`, offer to start the covering issue instead: on their word, go on as if its number was given. With `--file-only`, stop there. If the search fails, say so, and ask whether to create the issue anyway.
  3. Show the draft. In the question dialog, the author chooses **Create it and start** (first), **File it, don't start**, or **Change it**. With `--file-only`, offer only **File it, don't start** and **Change it**. After **Change it**, search again if the change moved the draft's subject.
  4. On **Create it and start**, run `sdlc issue create --title "<title>" --body "<body>"`. It prints the new issue's number. Go on to section 3.
  5. On **File it, don't start**, run the same `sdlc issue create`, tell the author the new number and that `/sdlc:triage <number>` starts it later, and stop. The skill runs no other command: no `git`, no `sdlc start`, no `sdlc pr`, no `sdlc labels`. So filing can happen in the middle of other work, on any branch, in any checkout.
- **Nothing was given:** ask what the work is.

With `--file-only`:

- `--file-only` with a number: the issue already exists, so there is nothing to file. Say so and name the issue; the skill stops without starting it.
- `--file-only` alone: ask what the idea is, then go on file-only.

GitHub's search can miss an issue created a moment ago, so an idea filed twice within that window may not be caught. Don't wait or retry for it.

If the folder for this issue already exists, this is a re-triage: go to section 7.

If a branch for this issue exists but has no folder (a tier-0 branch made before tier 0 kept a folder), `sdlc start` refuses it because the branch name is taken. Start it with a new slug and `--base <the old branch>`, so the old branch's commits carry over, and tell the author to delete the old branch afterwards.

**A project that requires a ticket.** When `.claude/sdlc.yaml` has `require_ticket: true`, a source edit or a push on a branch with no ticket is refused, and the message points here. Triage is the way out: it makes the branch `<issue>-<slug>`. `sdlc start` also refuses a number that is not an open issue. Only the author, not Claude, opens the gate early, with `/sdlc:bypass <reason>`.

**Does this continue a ticket that is already open?** A later batch of a feature, its closing step, a follow-up the design already listed: these belong to that ticket. Don't give them a tier of their own. Tell the author which ticket it belongs to, and that the work goes on there with `/sdlc:next`. If the open ticket's design doesn't cover it, the design changes, in that ticket.

## 3. Learn enough to judge

Read what the issue touches: the code it names, the ADRs in the project's docs, the settings in `.claude/sdlc.yaml`, and the document named by `architecture` in those settings, if set. If that setting names something that isn't a readable file, say so in one line and score without it. Keep this short. You need to know which paths will change and whether a decision is being made, not how to build it. List the paths you expect the work to touch.

## 4. Score the rubric

Score each of the first three from 0 to 3. The rubric's tier is the highest of the three, with a 3 read as tier 2: there are three tiers.

| Tier | Document | Before the build |
| --- | --- | --- |
| T0 | None: the issue and the PR | Nothing |
| T1 | A short `design.md` | Nothing |
| T2 | A full `design.md` | One fresh-context review of it |

| Score | Blast radius | Newness | Reversibility |
| --- | --- | --- | --- |
| 0 | The product runs the same: docs, comments, a patch-level dependency bump, and CI, build or test tooling | No behaviour changes | Undone by deleting a line |
| 1 | One module, behind its existing interface | Existing behaviour is corrected | A revert undoes it |
| 2 | One package or area, including what others see of it; or a small coordinated change across packages | New behaviour inside an existing design | A revert, plus cleanup such as regenerated data |
| 3 | Several packages, a public surface, or an agreed schema | A new concept, surface or decision that deserves an ADR | Others will depend on it: stored data, a schema, a published interface |

Score blast radius by **what others see change**, not by how many folders the diff touches. Two lines in each of three packages, to keep them in step, is a 2. A new surface that others will call is a 3, even in one file.

When the settings name an architecture document that can be read, a ticket that adds a component, or a kind of call between components that the document doesn't have, is a decision about the architecture, and scores 3 for newness.

Then judge **size**, which doesn't set the tier: if the work is more than about a week or has parts that could ship alone, propose splitting it into several issues before going on.

Worked examples:

| Work | Blast | New | Reverse | Tier |
| --- | --- | --- | --- | --- |
| Fix a typo in the README | 0 | 0 | 0 | T0 |
| Bump a dependency by a patch version | 0 | 0 | 0 | T0 |
| Add or speed up a CI workflow; the product is untouched | 0 | 0 | 0 | T0 |
| Fix an off-by-one in one function | 1 | 1 | 1 | T1 |
| Flip a convention that three packages share, a few lines in each | 2 | 1 | 1 | T2 |
| Add a batch of entries to a data catalog that a lint already checks | 1 | 1 | 1 | T1 |
| Change how one package picks a part, with new tests | 2 | 2 | 1 | T2 |
| Add an option to an existing command | 2 | 2 | 1 | T2 |
| Widen a field in a schema that other packages read | 3 | 2 | 3 | T2 |
| Add a new server surface | 3 | 3 | 3 | T2 |

When two scores are close, take the higher. A tier that is too high costs a review pass. A tier that is too low costs a surprise.

## 5. Apply the project's hard rules

Run this, with one `--path` for each path from section 3, and `--needs-adr` if a decision is being made that the project would record as an ADR:

```sh
sdlc tier --rubric <N> --path <path> --path <path> [--needs-adr]
```

`<N>` is the rubric's tier from section 4: 0, 1 or 2, never 3.

It prints the tier after the rules, each rule that raised it, and the artifacts and stages that the tier needs. The rules can raise your rubric's tier. They never lower it.

## 6. Confirm with the author, then start

Show the author, briefly:

- the three scores with one reason each;
- any hard rule that raised the tier;
- the tier, and what it means here: whether a design is needed, and whether it is reviewed.

Ask them two things in the question dialog:

- **The tier:** confirm it or choose another, with the proposed tier first.
- **How to run:** stage by stage (first), or autopilot. Autopilot runs the ticket to a PR that is ready to merge, without the routine questions. If a score is 3 or a protected path is touched, say that it will still stop for them to accept the design.

About the tier:

- They may **raise** the tier freely.
- If they choose a tier **below** what a hard rule gives, say which rule that overrides and ask for the reason. Record it as a reason that starts with `author override:`.

Propose a slug: two to four lower-case words joined by `-`. Then run:

```sh
sdlc start --ticket <number> --slug <slug> --tier <T> --scores <blast>,<newness>,<reversibility> --reason "<reason>" --reason "<reason>" [--autopilot]
```

Pass `--autopilot` only when the author picks it in that dialog.

Give each score's reason and each hard rule as its own `--reason`. The command makes the branch, in the main checkout or in a worktree as the project's policy says, and the folder and `status.yaml`. Read what it prints.

Then, **in the folder it printed** (the worktree, if it made one):

1. Commit the new `status.yaml` with the message `docs: triage as tier <T>`. The git hook adds the ticket footer. Push the branch with `git push -u origin <branch>`.
2. `sdlc pr --title "<the issue's title>" --issue <number>` opens the draft PR.
3. `sdlc labels sync` puts the tier and stage labels on the issue.

If a step that talks to GitHub fails, say so and carry on: `status.yaml` is the truth, and `/sdlc:next` syncs the labels later.

Finish by telling the author:

- the tier and the stage the ticket is now at;
- where the work happens. If a worktree was made, they must open a session in that folder: say so plainly, with the path;
- that `/sdlc:next` carries on from here.

In autopilot, with no worktree made, don't end there: run `sdlc:next` with the Skill tool. If a worktree was made, end as above: the new session's `/sdlc:next` carries on in autopilot.

## 7. Re-triage

When the issue already has a folder, the author is changing its tier. Run the rubric and the rules again as above, with what is now known about the work. Then:

```sh
sdlc retier --tier <T> --scores <B,N,R> --reason "<why it changed>"            # raising, or new scores at the same tier
sdlc retier --tier <T> --scores <B,N,R> --reason "<why it changed>" --lower    # lowering: only when the author asks
```

`--lower` is also needed to lower any score, or to record scores that are all below 3 on a ticket that has none: both are the author's call. Without `--scores`, the recorded scores are cleared, and autopilot then needs the author to accept the design.

Raising from tier 0 makes the design mandatory and moves the stage back to `design`. Raising from 1 to 2 keeps the stage: if the design is already accepted, tell the author it had no review pass, and offer one. Commit `status.yaml` with `docs: re-triage as tier <T>`, run `sdlc labels sync`, and tell the author what is now owed.
