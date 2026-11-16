# AI SDLC plugin: design

As of 2026-11-13. A design for a Claude Code plugin, `sdlc`, that runs feature work through the chain in Anthropic's [AI-native SDLC playbook](https://claude.com/resources/articles/the-ai-native-sdlc-playbook): intent, spec, plan, build, review. GitHub issues are the backlog, and an issue's number names its feature folder. The plugin lives in this repo, so that brick-set-generator, `familycfo`, `splitproof` and later projects share one copy. "This project" below means brick-set-generator, the pilot, where the design was first written.

This document covers the whole workplan in outline and milestone 1 in detail. Milestones 2 to 4 each get their own spec and plan when their turn comes.

## Decisions taken

| Question | Decision |
| --- | --- |
| Where the toolkit lives | A plugin named `sdlc` in its own GitHub repo, `agentic-sdlc`, installed through a marketplace entry |
| Where feature folders sit | `docs/features/<issue>-<slug>/`, a per-project setting. The existing `docs/specs/` files stay as history |
| How acceptance is recorded | One branch and one draft PR per issue. Each accepted artifact is a commit, and the issue's stage label moves on |
| Which documents an issue needs | A tier classifier decides: a rubric, then per-project hard rules that can only raise the tier. Four tiers |
| How firmly gates hold | Hooks block, with a bypass that only the author can run and that is recorded |
| Plugin structure | One skill per stage over a shared `status.yaml` in the feature folder |
| Who drafts intent, spec and plan | A fork of the `brainstorming` skill, carried in the plugin |
| How spec and plan are tested | A grill stage: up to four fresh-context reviewers in rounds, then a walk through their findings, all recorded in the grill record |
| Where the work happens | A per-project worktree policy: never, when the checkout is busy, or always. Worktrees go in `../<repo>-worktrees/` |
| Order of tests and code | Red tests first, batch by batch, as the plan lays out. Mandatory for T1 bug fixes, the default from T1 up; T0 has no plan and no tests by default |
| Commits | Tidied before each push into the fewest commits that each pass the gates. Conventional commit messages, with the ticket in a `Refs:` footer |
| Code review | The built-in `/code-review` for correctness. The plugin adds what it can't know: conformance, test review and a PR brief |

## Workplan

| # | Milestone | Delivers |
| --- | --- | --- |
| 1 | Core chain | `init`, `triage` and tiers, `brainstorm` (intent, spec, plan), `grill` with its four reviewers, the gate hook, the session-start hook, tidied conventional commits with their git hooks |
| 2 | Build and test guardrails | Build-time hooks (formatter, protected paths, protection of red tests, credentials), a verifier agent, the plan-drift check |
| 3 | Review | `review` with its rounds and answered findings, the security pass, the conformance agent, `test-review` with optional mutation testing, `pr-brief` |
| 4 | Evals, CI and maintain | Release notes from the commit history. Evals for the classifier and the skills, among them specs with planted flaws that score whether the grill's reviewers find them. Review in CI. The reviewer run on known-clean PRs, to count false alarms. A scheduled drift report that compares accepted specs with the code. Incidents that become new intents, each asking which layer should have caught it, with the answer landing as a lint rule, a hook, a line in `CLAUDE.md` or an eval case |

The plugin's own work is tracked by issues in the plugin's repo. Milestone 1 is built the current way, since the process doesn't exist yet. From milestone 2 on, the plugin is built through itself.

Brick-set-generator is the pilot. The open items finish the current way. The next feature after them, the phone's Build mode, is the first to run through the chain.

## Tiers

`/sdlc:triage` classifies each issue. The tier decides which artifacts are mandatory.

| Tier | Example here | intent | spec | plan | grill | ADR |
| --- | --- | --- | --- | --- | --- | --- |
| T0 | A typo, a dependency bump | no | no | no | no | no |
| T1 | A bug fix, a catalog parts batch | no | no | short | no | no |
| T2 | A feature inside one area, such as the axle rule | yes | yes | yes | once, after the plan | no |
| T3 | A schema change, a new surface, work across packages | yes | yes, with a risk section | yes | on the spec, then on the plan | yes |

T0 needs an issue and a PR, and a folder that holds only `status.yaml`: no documents. T1 for a bug commits a failing test before the fix (see Red tests first).

**The rubric.** The skill scores four things: blast radius (how many packages and surfaces), whether behaviour is new or only corrected, how hard the change is to reverse, and size. It proposes a tier and gives its reasons.

**Hard rules.** Each project lists rules in `sdlc.yaml`. A rule can raise the rubric's tier, never lower it. For this project:

- An issue that touches an agreed Pydantic schema, or needs an ADR, is T3 (ADR 10).
- An issue that touches a protected path is at least T2.

**Confirmation.** The author confirms or overrides the proposed tier. The tier and its reasons go into `status.yaml` and onto the issue as a `tier:N` label.

**Changing tier.** If the work grows, any stage skill may propose raising the tier, and the artifacts that the new tier needs become mandatory before the next gate. A tier is lowered only by the author, by running `/sdlc:triage` again, and the change is recorded.

## Feature folder and state

A branch is named `<issue>-<slug>`. Skills and hooks find the folder by the ticket id at the start of the branch's name. The id is handled as text that matches a pattern from `sdlc.yaml`, by default digits, so that a tracker with ids such as `PROJ-123` can be added later without changing how folders and branches are named.

```text
docs/features/34-build-mode/
  status.yaml   always
  intent.md     T2, T3
  spec.md       T2, T3
  grill-spec.md T3
  grill-plan.md T2, T3
  plan.md       T1 and up
  review.md     written at review (milestone 3)
  summary.md    written at ship (T1 and up)
```

```yaml
issue: 34
slug: build-mode
tier: 2
tier_reasons: [new behaviour, one package]
stage: plan          # triage, intent, spec, grill-spec, plan, grill-plan, build, review, done
accepted:
  intent: {hash: 3f9a1c0e, date: 2026-11-15}   # the artifact's content hash, not a commit
  spec:   {hash: b72d4e61, date: 2026-11-16}
grill:
  spec: {round: 2, open: 0, deferred: 1, not_run: []}   # open counts blockers and majors
build: {batch: 2, phase: red}   # red, green or done, per batch
bypasses: []         # each: {date, stage, reason}
reviewed_patch: null # the patch id of the diff the review covered (milestone 3)
brief_url: null      # set by pr-brief (milestone 3)
```

`status.yaml` is the truth. The issue's `tier:N` and `stage:*` labels mirror it for the backlog view. Where the two disagree, the file wins and the labels are rewritten.

## The audit trail

The trail must survive a rebase onto the main branch, which gives every commit on the branch a new SHA. So nothing in it is a commit's SHA. It rests on three things that a rebase doesn't change:

| Recorded | How | Why it survives |
| --- | --- | --- |
| That an artifact was accepted, and in what form | The artifact's content hash and the date, in `status.yaml` | The hash depends only on the file's text. It is written in the same commit as the artifact |
| Which commit accepted an artifact, or applied a grill fix | A footer in the commit's message: `Accepted: spec`, `Grill: P3.1` | A rebase keeps messages. `git log --grep` finds the commit under whatever SHA it has now |
| What the review covered | The patch id of the branch's diff against the main branch | It is the same after a clean rebase, and changes when the diff does |

The content hash also shows an edit that was never accepted: if `spec.md` no longer matches its recorded hash, the gate hook warns and `ship` refuses, until the artifact is accepted again.

A squash merge of the PR replaces the branch's commit messages with one, so the footers are lost; the content hashes still hold. A project that wants the footers on its main branch merges with a merge commit or a rebase merge.

## Stages

The full order is triage, intent, spec, grill, plan, grill, build, review, done. A tier skips the stages it doesn't need:

- **T0:** triage, build, review, done.
- **T1:** triage, plan, build, review, done.
- **T2:** triage, intent, spec, plan, grill (spec and plan together), build, review, done.
- **T3:** all of them.

A stage ends when the author accepts its artifact. Acceptance is one commit that holds the artifact and its entry in `status.yaml`, with an `Accepted:` footer in its message, and the stage label moved on the issue. See The audit trail, below.

## Skills (milestone 1)

All are namespaced `sdlc:`.

**`init`** sets up a project once: writes `.claude/sdlc.yaml`, creates the tier and stage labels, adds an issue template, adds `.sdlc/` to `.gitignore`, and adds a short block to `CLAUDE.md` or `AGENTS.md` that names the process. It also adds two files for the author to fill in:

- A PR template with three headings: Testing, Risk, How to revert.
- A `REVIEW.md` with four parts: what failure looks like in this repo (here: an unbuildable model gets out, a schema changes without a flag), a cap on nits, paths to skip (golden files, lock files, generated schemas), and a rule that a finding cites a file and line.

**`triage`** creates an issue or adopts an existing one, runs the rubric and hard rules, and proposes a tier. Once the author confirms, it makes the branch (in the main checkout or in a worktree, by the project's policy; see Worktrees), the folder with `status.yaml`, and a draft PR that links the issue.

**`brainstorm`** drafts intent, spec or plan, according to the stage. It is a fork of the installed `brainstorming` skill, changed in these ways:

- It reads `status.yaml`, so it knows the tier and stage, writes into the feature folder, and resumes a stage that a broken session left half done.
- Its depth follows the tier: a T1 plan takes a few questions, a T3 spec the full dialogue.
- It asks through the choice dialog, one question at a time, with previews where a layout or a table is being chosen. The browser companion is dropped.
- It reads the project's ADRs, glossary and `sdlc.yaml` before it asks anything.
- Each artifact comes from a template. `intent.md` has the playbook's five sections: problem, proposed outcome, affected users and systems, constraints, open questions. `spec.md` adds requirements that are numbered (R1, R2 and so on), so that the plan, the grill and the tests can point at them. `plan.md` names the files, the order of work in batches, and the tests that prove each batch. Each test is tied to a requirement number, and each batch is marked `red-first`, `after` or `none` (see Red tests first). A T3 plan has a section on how to revert the change. A plan is ready when it could be built with no design choices left to the builder, and it lists every file it will touch; the `readiness` reviewer holds it to that, and milestone 2's plan-drift check compares edits with that list.
- It ends by handing over to the next stage, not to a `writing-plans` skill.

**`grill`** tests a spec or a plan with reviewers that start from fresh context, then walks the author through what they found. See The grill, below.

**`build`** works the plan batch by batch, red tests first where the batch says so, and runs the project's gate commands after each batch. In milestone 1 it is thin: it reads the plan and the gate commands, follows the red and green steps, and stops at each batch's gate with the output. After the last batch it sets the stage to review.

**`ship`** closes the review stage. It writes `summary.md` (what was built, what changed from the plan, any schema change flagged), fills in the PR template from the plan and the gate output for the author to sign off, and marks the PR ready. In milestone 1 it checks only that the gates pass; from milestone 3 it also checks the review (see Review stage). It sets the stage to done in that last commit: done means the work is shipped as a ready PR. Whether the PR has merged is GitHub's to say, and writing it into the file would need a commit after the merge. If the work is in a worktree, it says how to remove it once the PR merges.

**`next`** reads `status.yaml` and calls the skill for the current stage. It also re-syncs the issue's labels with the file.

**`bypass <reason>`** opens the gate for the current session and appends a record to `bypasses`. It is marked so that only the author can invoke it, never the model.

## The grill

The session that wrote an artifact reviews it badly: it takes what it remembers for what the text says. So the grill's reviewers are agents with fresh context, which read only the artifact, the documents it rests on (intent, ADRs, glossary) and the code. Several ideas here are adapted from Google's [Elephant-Goldfish Model](https://github.com/google/elephant-goldfish-model) (Apache-2.0).

**Four reviewers,** each with one narrow job:

| Reviewer | Asks |
| --- | --- |
| `zoom-out` | Should this exist in this form? Is anything speculative, over-built, or already in the code under another name? |
| `naive-reader` | Could someone new follow this? Which terms are undefined, which context is assumed? |
| `critic` | How does this fail? Which edge cases, failure modes and contradictions with the ADRs are missing? For a plan: which cases does the test list miss? |
| `readiness` | Could the plan be built with no design choices left to the builder? Does it list every file it touches, and do its paths, names and signatures match the code as it is now? |

**Which reviewers run** depends on the tier and the artifact:

| Grill | Reviewers |
| --- | --- |
| T2, once, on spec and plan together | `critic`, `readiness` |
| T3, on the spec | `zoom-out`, `naive-reader`, `critic` |
| T3, on the plan | `zoom-out`, `critic`, `readiness` |

**A round** goes in this order:

1. *Zoom-out first,* where it runs. If it raises a blocker, the round stops there and the author settles it before the costlier reviewers run.
2. *The other reviewers,* in parallel. Each finding becomes a branch in the grill record, with duplicates merged.
3. *The stance.* The authoring session, which holds the context, takes a stance on each branch: fix, contest, escalate or decline.
4. *The walk.* The author goes through blockers and majors one at a time, and may open sub-branches. Nits are shown as one list and declined together, unless the author picks some to fix.
5. *The fixes.* Each accepted change is applied in a commit whose message carries the branch's id in a `Grill:` footer, and the branch is marked as applied.

**The stances** follow rules that keep the author's session from waving findings away:

- *Fix:* the finding is right. The stance gives the exact change.
- *Contest:* the finding is wrong, and the stance cites evidence the reviewer could have read: a file and symbol, an ADR, a line of the artifact. "This was intended" is not evidence.
- *Escalate:* the finding is wrong, but only something outside the files shows it, such as a decision made in conversation. The author decides.
- *Decline:* the finding is a nit that isn't worth a change.

A finding from `naive-reader` can't be contested: if a fresh reader couldn't follow the text, the text is missing something. A stance can't lower a finding's severity; it can only contest it.

**Further rounds.** If a round changed the artifact, the reviewers run again on the changed text. In that round `zoom-out` looks only at what the grill added, and prunes defences that the review itself brought in, since a review tends to make a document grow. A settled branch stays settled. A fixed branch reopens if a later round raises the same point. The grill ends at the first round with no new blocker or major. After three rounds it stops and asks the author to accept the artifact as it is, go on, or return to drafting.

**A reviewer that fails** (a timeout, an error, an empty reply) is run once more. If it fails again it is recorded as not run. It is never counted as a reviewer that found nothing, and the gate stays shut until it has run or the author defers it with a reason.

Each branch is a record:

```markdown
### P3.1 What happens when the join code expires mid-claim?
- status: resolved        # open, resolved, deferred, rejected
- severity: major         # blocker, major, nit
- reviewer: critic
- round: 1
- parent: P3
- targets: spec.md R7
- why: two phones can hold the same sub-build
- recommendation: the claim is atomic on the server; the loser is told
- stance: fix
- resolution: accepted as recommended
- applied: yes            # the commit is found by its `Grill: P3.1` footer
```

The grill record also has a table for each round: which reviewers ran, and which did not.

A session that breaks resumes from the grill record: at the first open branch, or at the reviewer that hasn't run. An artifact can't be accepted while it has an open blocker or major, or a reviewer that didn't run. Deferring or rejecting a branch needs a reason, written in `resolution`; a contested branch that the author upholds is rejected with its evidence. Deferred branches are carried into the PR brief. At T2 the single grill runs in the `grill-plan` stage, before the plan is accepted, and covers the spec too: a branch that changes the already accepted spec is applied in a commit, and the spec's hash in `status.yaml` is updated in that same commit.

**One record per grilled document.** Each grill stage keeps its own record in the feature folder: `grill-spec.md` at `grill-spec` and `grill-plan.md` at `grill-plan`. A record counts its own rounds, so a plan grill starts at round 1 and the three-round limit applies to each grill separately; a finished spec grill is never rewritten. A finding's id carries the record's letter, `S` for the spec grill and `P` for the plan grill (`S1`, `P3.1`), so ids are unique within a ticket and a `Grill:` footer names one finding. A new record says under its title which document it grills. A ticket whose folder already holds the old single `grill.md` keeps using it for both stages, with `G` ids and one shared round count; it isn't migrated.

## Red tests first

The plan lists each batch's tests before any code is written. When the plan is grilled, the `critic` reviewer reads that list for missed edge cases, which is the cheapest moment to add them.

Each batch in `plan.md` carries one of three marks:

- **`red-first`:** the default, and mandatory for a T1 bug fix.
- **`after`:** the tests can't exist before the code. This project's golden files are the example: they are generated from output.
- **`none`:** nothing to test, such as a docs batch or catalog data that a lint already covers.

`after` and `none` each need a reason in the plan. T0 has no plan: its one batch is `none` unless the author asks for tests, and the tier is the reason: work is triaged as T0 only when it isn't expected to change the product's behaviour. If it turns out to, as a dependency bump can, the build stops and the ticket is re-triaged.

`build` works a `red-first` batch in this order:

1. Write the batch's tests.
2. Run only those tests and confirm that each one fails. A test that passes before the code exists is reported: it proves nothing, or the behaviour is already there.
3. Commit the tests as a working commit. `status.yaml` records the batch as red, with the names of the tests that failed.
4. Write the code without editing those tests, until they pass.
5. Run the gate commands, tidy the batch's commits (see Commits), and push.

A red commit never reaches the remote: it fails by definition, so it is folded into the batch's commit before the push. Until then it is marked as a working commit by a `Working: red` footer, which is what the `pre-push` hook looks for. The record that the tests failed first is in `status.yaml`, not in the history.

If a red test turns out to be wrong, it may be changed, but as a stated departure from the plan: `plan.md` is updated in the same commit, and `summary.md` lists it. In milestone 1 this rests on the skill's instructions. Milestone 2 adds a hook that blocks edits to a batch's committed red tests while the batch is being built.

## Commits

**Tidying.** Before a push, the commits that haven't been pushed are reorganised into the fewest commits that are each a meaningful unit and each pass the gates. For a build batch that is normally one commit: its red tests, its code and any fix-ups together. Where a batch is better as two or three commits, each is checked against the gates before the push.

Two kinds of commit are left as they are:

- *Pushed commits.* Tidying never rewrites them. The one rewrite of pushed commits that the process allows is a rebase onto the main branch, pushed with `--force-with-lease`.
- *Acceptance and grill-fix commits.* Each is made once, in its final form, as a single documentation commit with its footer.

**Messages** follow the Conventional Commits form, with the ticket in a footer:

```text
feat(engine): axles stop inside a wheel's hole

Refs: #34
```

- The ticket goes in a `Refs:` footer, not in the subject, where GitHub puts a PR's number. The footer takes any id that matches `ticket_pattern`.
- `Closes #34` goes in the PR's description, so the issue closes at the merge.
- A breaking change carries `!` after the type and a `BREAKING CHANGE:` footer. A project can require that for paths it names in `sdlc.yaml`; here, a commit that touches an agreed schema must carry it (ADR 10).
- Acceptance commits use the `docs` type, so release tooling leaves them out of the notes.

**Enforcement** is by git's own hooks, which `init` installs, so that they hold for the author's commits as well as Claude's:

- `commit-msg` adds the `Refs:` footer from the branch's name, then rejects a message that isn't in the conventional form or that names another ticket. One hook does both, so that a message typed in the editor gets its footer too.
- `pre-push` rejects a push that holds a working commit, or a commit that fails the message check.

The message check also runs in CI on the PR, since a local hook can be skipped. On a branch with no ticket, only the conventional form is checked.

Release notes are generated from this history. The tool is chosen in milestone 4, and the plugin's own repo is its first user.

## Worktrees

Each project sets a policy in `sdlc.yaml`:

- **`never`:** every issue's branch is made in the main checkout.
- **`when-busy`:** a worktree is used only when the main checkout has uncommitted changes or is on another issue's branch that isn't done. This project's setting.
- **`always`:** every issue gets a worktree, which suits running sessions in parallel.

For a repo at `~/code/repo-a`, worktrees go in `~/code/repo-a-worktrees/<issue>-<slug>`. The parent folder is a setting, with that as its default.

A new worktree has none of the files that git ignores, so `sdlc.yaml` lists setup commands, and `triage` runs them after it makes the worktree. `triage` then tells the author to open the session there.

The hooks find the feature folder from the branch name, so they work the same in a worktree. `ship` gives the command to remove the worktree after the merge. It doesn't remove it, since the session is running inside it.

## Agents

Milestone 1 ships the grill's four reviewers: **`zoom-out`**, **`naive-reader`**, **`critic`** and **`readiness`**. All are read-only and are used only by `grill`.

**Models.** A skill names no model: it runs in the author's session, in the model the author chose. An agent's file names a default by alias (`inherit`, `sonnet`, `haiku`), never by model id, so the plugin doesn't go stale. An agent that judges defaults to `inherit`; one that does lighter work may default lower:

| Agent | Default |
| --- | --- |
| `critic`, `zoom-out`, `readiness`, `conformance-reviewer` | `inherit` |
| `naive-reader`, `verifier` | `sonnet` |

A project overrides any of these in `sdlc.yaml`, and the skill passes the model when it starts the agent. The defaults are a judgment, not a measurement: milestone 4's planted-flaw evals run each reviewer on each model, and a reviewer moves down only where it catches as much. The same evals test whether a reviewer on a different model from the author's catches more.

Later milestones add `verifier` (milestone 2: runs the app and the gates, reports, doesn't fix) and `conformance-reviewer` (milestone 3).

## Hooks (milestone 1)

**Gate, on edits (`PreToolUse` for Edit and Write).** The hook reads the branch name, finds the folder, and reads `status.yaml`. It blocks the edit, with the reason, when all of these hold:

- the branch has a leading issue number;
- the tier is T1 or above;
- the stage is before build;
- the file is outside the features folder and outside the paths that `sdlc.yaml` lists as always open (by default `docs/`).

It exits with code 2, so the reason reaches Claude. A bypass for the session lets the edit through. T0 branches and branches with no number are left alone.

**Session start.** Prints the issue, tier, stage, and the count of open grill blockers and majors.

Both hooks read only local files, so they are fast and work offline.

## Review stage (milestone 3, in outline)

Review runs after build and before the PR is marked ready, so the author only opens a PR that has been reviewed and fixed at least once. Several rules here come from Anthropic's account of [how the Claude Code team reviews code](https://claude.dev/blog/solving-code-review-at-anthropic/).

`/sdlc:review` first runs the tier's hard rules again, on the paths the diff really touched. If they give a higher tier than the issue has, the review stops and says so: the change sets the tier, not the first guess.

It then runs five passes and records them in `review.md`.

1. **Correctness.** The built-in `/code-review`, at low effort for T1, medium for T2 and high for T3. The max and ultra levels run only when the author asks.
2. **Security.** The built-in `/security-review`, for T2 and above.
3. **Conformance.** The `conformance-reviewer` agent checks the diff against `spec.md`, `plan.md` and the ADRs. It reports requirements that aren't built and changes that no plan batch covers.
4. **Tests.** `/sdlc:test-review` reports four lists and changes nothing until the author approves:
   - *Redundant:* tests whose removal loses no coverage, judged by per-test coverage where the project's runner supports it.
   - *Hollow:* tests whose assertions touch only mocks, and that still pass when the code under test is stubbed out.
   - *Mergeable:* near-duplicates that become one parametrised test.
   - *Missing:* cases from the spec's numbered requirements and from the grill records' branches that no test exercises.

   It runs coverage only over the tests that the diff touches. It never removes a test in a T1 bug fix.

   *Mutation testing* is an option, set per project in `sdlc.yaml` as a list of tools, one per language, each with the paths it covers. A changed file goes to the first entry whose paths match it, so a PR that touches two languages runs both tools. A changed file that no entry covers gets no mutation testing, and the report says so. It mutates only the lines the diff changed. A surviving mutant goes on the missing list; a test that kills no mutant goes on the redundant or hollow list. It is off by default and on by default for T3 where a tool is configured. A project can say that it runs only in CI, as this one will.
5. **Brief.** `/sdlc:pr-brief` builds one self-contained HTML page:
   - *How to read this:* one line set by the tier. T0 and T1 with clean passes: merge on the evidence. T2: read the attention map. T3: read the flagged code too.
   - *Architecture:* a before-and-after diagram of the modules and interfaces that changed.
   - *Attention map:* files ranked by risk (schema changes, protected paths, thin coverage, review findings), each linked to the diff.
   - *What the checks would miss:* what no test, gate or reviewer covered in this change. If this can't be said, the change needs a real reading, not a quick approval.
   - *Trace:* requirement to plan batch to commits to tests.
   - *Loose ends:* deferred grill branches, bypasses, findings answered without a fix, and the gate output.

   The page is published as a private Artifact on claude.ai, one per issue, republished to the same URL on each review. The link goes in the PR description and in `status.yaml`. The HTML source is kept in `.sdlc/briefs/`, which is git-ignored. A CI job can't publish an Artifact, so in CI the page is attached to the workflow run as a file.

**Findings.** Each finding in `review.md` has a tag and an answer.

- The tag is *important*, *nit* or *pre-existing*. A pre-existing finding is a bug that the PR didn't introduce. It isn't fixed in this PR: `review` offers to open a GitHub issue for it, so that it enters the backlog and gets a tier of its own.
- The answer is *fixed* (with the commit), *wrong*, *intentional* or *doesn't matter*, each of the last three with a reason. Every finding must have one. The counts by answer measure the reviewer's noise, and are what `REVIEW.md` is tuned against.

**Rounds.** An agent that writes and an agent that reviews can loop without end, so:

- After the first full pass, a further round reviews only what changed since.
- A finding that was already posted is never posted again.
- A bug is flagged as a class, so that every instance is fixed in one round, not one line at a time.
- After three rounds the review stops and asks the author whether the approach is wrong.

**What review covers.** `status.yaml` records the patch id of the branch's diff against the main branch, as it was reviewed. If the diff changes, by a new commit or by a rebase that had to resolve conflicts, the id changes and the review and the brief are stale. A clean rebase leaves the id as it was, and the review stands.

**`ship` after review.** `ship` refuses while an important or security finding has no answer, or while the review is stale. Findings never approve a PR. The author merges.

## Per-project settings

`.claude/sdlc.yaml`, written by `init` and committed:

```yaml
tracker: github                  # the only one built; see Out of scope
ticket_pattern: '\d+'            # the id at the start of a branch and folder name
features_dir: docs/features
open_paths: [docs/**]            # editable before a plan is accepted
protected_paths: []              # raise the tier; milestone 2 also blocks edits
test_globs: ["**/tests/**"]
gates:                           # run by build after each batch
  - pnpm lint
  - pnpm schemas:check
  - pnpm test:quick
tier_rules:                      # raise only
  - {paths: ["packages/**/schemas/**"], min_tier: 3}
  - {needs_adr: true, min_tier: 3}
worktrees:
  mode: when-busy                # never, when-busy, always
  dir: ../{repo}-worktrees
  setup:
    - cp {main}/.env .env
    - pnpm install
    - uv sync
breaking_paths: ["packages/**/schemas/**"]   # a commit that touches these must be marked breaking
mutation:
  ci_only: true
  tools: []                      # one entry per language, such as
                                 # {tool: mutmut, paths: ["packages/engine/**/*.py"]}
models: {}                       # per agent, such as {naive-reader: haiku}; empty keeps the defaults
```

The values shown are this project's. The gate commands and schema paths are checked against the repo when `init` runs here.

## Failure handling

- **Offline, or `gh` fails.** Work goes on from `status.yaml`. `next` re-syncs the labels when GitHub is reachable.
- **`status.yaml` missing or unreadable.** The gate hook warns and lets the edit through. A broken file must not stop work.
- **Labels and file disagree.** The file wins.
- **A branch with no issue number.** The hooks do nothing. `main` and scratch branches work as they do today.
- **A grill session breaks.** The grill record holds every branch and its status, so the next session resumes at the first open one.
- **The reviewers find nothing.** The grill record records that each one ran and found nothing, and the gate opens.
- **A reviewer fails twice.** It is recorded as not run, and the gate stays shut until it runs or the author defers it with a reason.
- **The grill doesn't settle in three rounds.** It stops and the author chooses: accept, go on, or return to drafting.
- **A red test passes before the code is written.** `build` stops and reports it. The author decides whether the test is wrong or the batch is already done.
- **A worktree's setup command fails.** `triage` reports the output and leaves the worktree in place, so the author can fix it and carry on.
- **A tidied commit fails the gates.** The tidy is undone, back to the working commits, and `build` reports which commit failed.
- **The git hooks aren't installed** (a fresh clone, or a worktree made by hand). The session-start hook says so and names `init`. CI's message check still holds.
- **An accepted artifact was edited and not accepted again.** Its hash no longer matches. The gate hook warns, and `ship` refuses until it is accepted again.
- **The branch was rebased.** Nothing in the trail changes. The review stands if the diff's patch id is the same.
- **The tier was wrong.** Raising it is proposed by any stage skill. The author can also bypass and record why.

## Testing (milestone 1)

- **Hook scripts** are unit-tested against small fixture repos: each tier, each stage, a bypass, a missing file, a branch with no number, and the same from inside a worktree.
- **The commit check** is tested on messages: each conventional type, a missing or wrong ticket, a breaking mark missing on a breaking path, a branch with no ticket. **Tidying** is tested in a fixture repo: a red, a code and a fix-up commit become one; a pushed commit and an acceptance commit are left alone; a failing result is undone.
- **The worktree policy** is tested for each mode against a fixture repo: a clean checkout, a dirty one, and one on another issue's branch.
- **The classifier** is tested on this repo's merged PRs #19 to #32, each labelled by the author with the tier it should have had. The hard rules are tested directly: a schema path always gives T3.
- **The grill record** has parser tests: a file with open, resolved and deferred branches of each severity gives the right counts; a resume picks the first open branch or the reviewer that hasn't run; an open nit doesn't shut the gate and an open major does.
- **The pilot.** Build mode runs through the chain here. What gets in the way is written down and fixed before the plugin goes to the other projects.

## Out of scope

- Moving the existing `docs/specs/` files or opening issues for past milestones.
- The playbook's managed settings, production release gates, monitoring bands and Slack incident play. They are for teams and deployed services. Milestone 4 keeps only the part that fits: an incident or a bug report becomes a new intent.
- A bug-finding reviewer of our own.
- Trackers other than GitHub issues, such as Jira. Every call to the tracker goes through one module with a small interface (create or adopt a ticket, set its tier and stage, link the PR), and the ticket id is text, so another tracker is one new module when a project needs it.

## Decisions for later milestones

These were open when the design was first written, and are now settled. Each is detailed in its milestone's own spec.

**Review policy (milestone 3).** The local `/code-review` reads `CLAUDE.md` and doesn't read `REVIEW.md`. Only the managed Code Review service on GitHub reads `REVIEW.md`, and it reads it from the base branch. So the rules are split by who must see them:

- A rule that the code must follow goes in `CLAUDE.md` (here, `AGENTS.md`), where the built-in review, the managed service and every session read it.
- Review-only tuning (what failure looks like, what to skip, the cap on nits) goes in `REVIEW.md` at the repo's root, which `init` starts from a template. `/sdlc:review` reads it and applies it when it ranks and filters the correctness pass's findings into `review.md`, and the `conformance-reviewer` agent reads it too. The same file serves the managed service if a project turns that on.

**The credential for review in CI (milestone 4).** The author's Anthropic API key, stored as the repo secret `ANTHROPIC_API_KEY`. It is billed apart from the Vercel gateway that the engine's own model calls use. In this project the key stays out of `.env`: the engine's design loop uses an Anthropic key when it finds one there, and would then bypass the gateway's spending cap. The CI review runs only on PRs of T2 and above unless the author asks for it, to bound the cost.

**Mutation tools (milestone 3).** Set per project in `sdlc.yaml`, as a list with an entry for each language the project has. The defaults by language:

| Language | Tool | Limiting it to the diff |
| --- | --- | --- |
| Python | mutmut | Mutate the changed files, then keep only the mutants on changed lines |
| TypeScript | StrykerJS | The `mutate` setting takes files with line ranges, and incremental mode reuses earlier results |
| Rust | cargo-mutants | `--in-diff` takes the diff directly |

How each tool is narrowed to the diff is checked against its installed version when milestone 3 is specified.
