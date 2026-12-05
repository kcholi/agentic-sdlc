# AI SDLC plugin: design

As of 2026-11-18. A design for a Claude Code plugin, `sdlc`, that runs feature work from a GitHub issue to a reviewed pull request, following the shape of Anthropic's [AI-native SDLC playbook](https://claude.com/resources/articles/the-ai-native-sdlc-playbook): intent, design, build, review. An issue's number names its feature folder. The plugin lives in this repo, so that every project that adopts it shares one copy.

The first version ran each ticket through an interview, three documents (intent, spec, plan) and up to three rounds of four reviewers (a "grill"). Issue #40 cut it down to what earned its place on the first tickets. The evidence is on that issue. In short, 96% of interview answers were the recommended option, later grill rounds mostly re-checked their own fixes, and the real bugs were found by code review of the diff.

## Decisions taken

| Question | Decision |
| --- | --- |
| Where the toolkit lives | A plugin named `sdlc` in its own GitHub repo, `agentic-sdlc`, installed through a marketplace entry |
| Where feature folders sit | `docs/features/<issue>-<slug>/`, a per-project setting |
| How acceptance is recorded | One branch and one draft PR per issue. The accepted design is one commit, and the issue's stage label moves on |
| Which documents an issue needs | A tier classifier decides: a rubric, then per-project hard rules that can only raise the tier. Three tiers |
| How firmly gates hold | Hooks block, with a bypass that only the author can run and that is recorded |
| Plugin structure | One skill per stage over a shared `status.yaml` in the feature folder |
| What is written before code | One document, `design.md`, drafted from the issue and the code. The author is asked only about choices the repo can't settle |
| How the design is tested | At tier 2, one fresh-context reviewer, one pass, before acceptance |
| Where the work happens | A per-project worktree policy: never, when the checkout is busy, or always. Worktrees go in `../<repo>-worktrees/` |
| Order of tests and code | Red tests first, batch by batch, as the design lays out. Mandatory for bug fixes, the default from T1 up; T0 has no design and no tests by default |
| Commits | Tidied before each push into the fewest commits that each pass the project's checks. Conventional commit messages, with the ticket in a `Refs:` footer |
| Code review | The built-in `/code-review` at the tier's effort, plus `/security-review` at T2, then one re-review of the fixes |
| How settings stay readable across versions | The settings can name the sdlc version they were written for. An older sdlc leaves out the keys it doesn't know and says so; that version or a newer one refuses them as mistakes (#86) |

## Workplan

| # | Milestone | Delivers |
| --- | --- | --- |
| 1 | Core chain | `init`, `triage` and tiers, the gate hook, the session-start hook, tidied conventional commits with their git hooks, and the first documents chain. Done |
| — | The lean process (#40) | One `design.md`, one review pass at T2, tiers 0 to 2, departures in commits |
| — | Review recorded (#41) | `sdlc review` records the code review's patch id, and `ship` refuses until the current diff is reviewed. Done |

The old milestones 2 to 4 (build guardrails, a five-pass review stage, evals) were dropped with #40. Their useful parts are #41 and #24. Anything else comes back as a single issue when it is needed.

## Tiers

`/sdlc:triage` classifies each issue. The tier decides whether there is a design and whether it is reviewed.

| Tier | Example | `design.md` | Review of the design | Code review |
| --- | --- | --- | --- | --- |
| T0 | A typo, a dependency bump, CI config | no | no | when asked |
| T1 | A bug fix, a small change in one area (the default) | short | no | `/code-review` medium |
| T2 | A new surface, a format or schema change, hooks, work that is hard to undo | full | one pass | `/code-review` high, plus `/security-review` |

T0 needs an issue and a PR, and a folder that holds only `status.yaml`.

**The rubric.** The skill scores blast radius, newness and reversibility from 0 to 3. The tier is the highest score, with a 3 read as T2. Size doesn't set the tier: work of more than about a week is split into issues. When the project names an architecture document that can be read (see Design review), a ticket that adds a component, or a kind of call between components the document doesn't have, scores 3 for newness (#80).

**Hard rules.** Each project lists rules in `sdlc.yaml`. A rule can raise the rubric's tier, never lower it. A rule written for the old four tiers, `min_tier: 3`, is read as T2. For an example project:

- An issue that touches an agreed Pydantic schema, or makes a decision the project records as an ADR, is T2.
- An issue that touches a protected path is at least T2.

**Confirmation.** The author confirms or overrides the proposed tier. The tier and its reasons go into `status.yaml` and onto the issue as a `tier:N` label.

**Changing tier.** If the work grows, any stage skill may propose raising the tier. Raising from T0 makes the design mandatory. A tier is lowered only by the author, and the change is recorded.

## Feature folder and state

A branch is named `<issue>-<slug>`. Skills and hooks find the folder by the ticket id at the start of the branch's name. The id is handled as text that matches a pattern from `sdlc.yaml`, by default digits, so that a tracker with ids such as `PROJ-123` can be added later.

```text
docs/features/34-build-mode/
  status.yaml   always
  design.md     T1 and up
  summary.md    written at ship (T1 and up)
```

```yaml
issue: 34
slug: build-mode
tier: 2
tier_reasons: [new behaviour, one package]
scores: [2, 2, 1]    # blast radius, newness, reversibility; null when not known (#55)
autopilot: false
stage: design        # triage, design, build, review, done
accepted:
  design: {hash: 3f9a1c0e, date: 2026-11-15}   # the document's content hash, not a commit
build: {batch: 2, phase: red}   # red, green or done, per batch
bypasses: []         # each: {date, stage, reason}
reviewed_patch: null # the patch id of the diff the code review covered (#41)
brief_url: null
```

`status.yaml` is the truth. The issue's `tier:N` and `stage:*` labels mirror it for the backlog view. Where the two disagree, the file wins and the labels are rewritten.

**Older tickets.** A status file written before #40 still loads:

- tier 3 is read as T2;
- the old stages `intent`, `spec`, `grill-spec`, `plan` and `grill-plan` are read as `design`;
- a `grill` key is ignored;
- an accepted `plan` stands in for an accepted design.

Such a ticket at `build` carries on from its `plan.md`. Its accepted legacy documents can be accepted again after a change, with `sdlc accept plan` and so on.

## The audit trail

The trail must survive a rebase onto the main branch, which gives every commit on the branch a new SHA. So nothing in it is a commit's SHA. It rests on three things that a rebase doesn't change:

| Recorded | How | Why it survives |
| --- | --- | --- |
| That the design was accepted, and in what form | Its content hash and the date, in `status.yaml` | The hash depends only on the file's text. It is written in the same commit as the document |
| Which commit accepted it, and where the build departed from it | Footer and body lines in the commit message: `Accepted: design`, `Departure: R3: …` | A rebase keeps messages. `git log --grep` finds them under whatever SHA they have now |
| What the code review covered | The patch id of the branch's diff against the main branch, leaving out the ticket's folder | It is the same after a clean rebase, and changes when the diff does |

The content hash also shows an edit that was never accepted: if `design.md` no longer matches its recorded hash, the gate hook warns and `ship` refuses, until it is accepted again.

At ship, the ticket's bookkeeping commits are folded into one (#90): the acceptance footers then live on that last `docs: record the ticket's documents` commit, one `Accepted:` line per artifact, and `git log --grep` still finds them.

A squash merge of the PR replaces the branch's commit messages with one, so the footers are lost; the content hashes still hold. A project that wants the footers on its main branch merges with a merge commit or a rebase merge.

## Stages

The full order is triage, design, build, review, done. T0 skips `design`.

The design stage ends when the author accepts `design.md`. Acceptance is one commit that holds the document and its entry in `status.yaml`, with an `Accepted: design` footer, and the stage label moved on the issue. It is the ticket's only documents commit after triage: the draft isn't committed before, and the review's fixes are made to the uncommitted draft.

## Skills

All are namespaced `sdlc:`. Each decision point asks the author with the question dialog, not a typed reply: confirming the tier, accepting the design, a review finding the agent disputes, and the end of the build. Acceptance is always the author's choice in that dialog, never the agent's, except `sdlc accept design --auto` in autopilot (see Autopilot).

**`init`** sets up a project once:

- writes `.claude/sdlc.yaml`;
- creates the tier and stage labels;
- adds an issue template, a PR template (Testing, Risk, How to revert) and a `REVIEW.md`;
- adds `.sdlc/` to `.gitignore`;
- installs the git hooks;
- adds a short block to `CLAUDE.md` or `AGENTS.md` that names the process.

**`triage`** creates an issue or adopts an existing one, runs the rubric and the hard rules, and proposes a tier. Once the author confirms, it makes three things:

- the branch, in the main checkout or a worktree by the project's policy;
- the folder with `status.yaml`;
- a draft PR that links the issue.

With `--file-only`, or when the author chooses "file it, don't start", it only creates the issue, after `sdlc issue search` has looked for an open issue that already covers the idea. It makes no branch, folder or PR, and doesn't change the checkout.

**`design`** writes `design.md` from the issue and the code in one go, from the template. The issue is the intent, so the document links it and doesn't restate it.

A choice the repo can't settle is written as `[NEEDS DECISION]` and put to the author. `sdlc accept` refuses the document while one is left outside code. At T2 the skill then runs the reviewer (see Design review). It asks for acceptance once.

When `sdlc.yaml` names an `architecture` document, the skill reads it, and a T2 design's Design section says where the change lands: the components touched or added, the volatility each encapsulates, and each new call between components with the rule that allows it (#80).

The document's sections:

- **Why and what:** the issue linked, and non-goals. For a bug: observed, expected and the root cause.
- **Design** (T2): the approach, the exact interfaces that change, and failure handling.
- **Decisions** (T2): each one names the alternative it set aside.
- **Behaviour:** numbered behaviours R1, R2 and so on.
- **Plan:** batches, each with its mark, files and tests mapped to R numbers.
- **Risk and revert:** only when a revert isn't enough.
- **Review** (T2): written by the skill after the reviewer pass.

The plan lists files and tests, not steps. It doesn't write the code out. The builder decides how, within the interfaces and behaviours stated, because current models don't need code dictated, and a plan that dictates it churns with every small difference in the build.

**`build`** works the design batch by batch, red tests first where the batch says so, and runs the project's checks after each batch, through the hook tool (see How the hooks are installed). A departure that leaves every R as written goes in the batch's commit body as a `Departure:` line. A departure that changes an R stops the build. The author decides, and the design is edited and accepted again. After the last batch the stage is set to review.

**`ship`** closes the review stage:

- It runs the code review for the tier, fixes what is right, and runs one re-review of the fix diff.
- It writes `summary.md`: what was built, the departures collected from the commits, and flags.
- It fills in the PR template, marks the PR ready, and sets the stage to done in that last commit.
- If its push fails, it removes its own commit, so the ticket is back at `review` and `ship` can be run again. The PR isn't touched (#56).
- It refuses, at every tier, while there are uncommitted changes outside the ticket's folder: the checks run on the working tree, and only what is committed is pushed.

If the work is in a worktree, it says how to remove it once the PR merges.

**`next`** reads `status.yaml` and calls the skill for the current stage. It also re-syncs the issue's labels with the file.

**`bypass <reason>`** opens the gate for the current session and appends a record to `bypasses`. It is marked so that only the author can invoke it, never the model.

**`autopilot on|off`** switches the mode mid-ticket. Like `bypass`, only the author can invoke it.

## Autopilot

The author can choose autopilot when confirming the tier (#55). The stage skills then run to a PR that is ready to merge, without their routine questions. `status.yaml` records it, so a new session carries on in the same mode. The author still merges.

- **Decisions:** a choice with a clear recommendation that is easy to undo is taken, marked `(autopilot)` in the design, and listed in the PR.
- **The design review** runs at T1 as well as T2.
- **Acceptance** is `sdlc accept design --auto`, recorded as `by: autopilot`. It is refused when the mode is off, when a score is missing or is 3, when the document names a protected path anywhere or has a path with a `..` part, when the files can't be read for certain, when there is no review, and when the design was accepted before. The author then accepts as usual.
- **Risk that rises later:** if the scores become missing or hold a 3 after an automatic acceptance, `next` says so and `ship` refuses until the author accepts.
- **Scores** are raised freely. Lowering one, or recording scores that are all below 3 where there are none, needs `retier --lower`, which is the author's call.
- **Stops:** each skill names what still goes to the author. A stop leaves the mode on.

What the files list says is enforced; what the build then touches is not. A departure into a protected path is stopped by the build skill's text.

## Design review

The session that wrote a document reviews it badly: it takes what it remembers for what the text says. So at T2 the design is read once by the `reviewer` agent, which starts with no history and reads only the document, the issue, the project's decisions and the code. The idea of a fresh-context reader is adapted from Google's [Elephant-Goldfish Model](https://github.com/google/elephant-goldfish-model) (Apache-2.0).

The reviewer's brief has four questions:

- Does it match the code (paths, names, signatures, files missing from the plan)?
- How does it fail?
- Which behaviours have no test?
- Is anything over-built?

It reports blockers and majors, and at most five nits, in a `FINDING … END` form.

The design skill checks each finding against the code:

- Most findings are right, and the skill fixes the document.
- Where the skill disagrees, it declines the finding with evidence the reviewer could have read.
- Where only a conversation outside the files shows the finding is wrong, the author decides.

A second pass runs only when a blocker changed the approach. The skill then writes a `## Review` section: one `Reviewer:` line with the counts and the date, and the declined blockers and majors with their reasons. `sdlc accept` at T2 refuses a design without that line.

**The architecture** (#80). A project can name a document that records its components, the volatility each encapsulates, and the rules for which may call which, as `architecture` in `sdlc.yaml`. The idea is Juval Löwy's IDesign method: decompose by what is likely to change, and close the layering. The plugin doesn't require IDesign's roles; the document is the project's. At T2 the reviewer's brief names the document on a `The architecture:` line, and the reviewer checks the design against it: components that exist or are named as new, calls the rules allow, and a new variant of a named volatility added by extending its component rather than editing it. That is where open-closed applies; elsewhere an abstraction with one user is still over-built. A T1 design, reviewed or not, isn't checked against it. The key needs sdlc 0.7.0 or later wherever the file is read, so the project first moves the hook `rev` with `sdlc hooks install`, and replaces an existing CI ticket check with `sdlc ci-workflow`'s output by hand: a refresh doesn't.

One reviewer, not four: on the first tickets, one generalist reviewer (the old `critic`) found 49 of the 59 real items, and splitting the job mostly produced duplicates.

## Red tests first

The design lists each batch's tests, each with the R it proves, before any code is written.

Each batch carries one of three marks:

- **`red-first`:** the default, and mandatory for a bug fix.
- **`after`:** the tests can't exist before the code, such as golden files generated from output.
- **`none`:** nothing to test, such as a docs batch.

`after` and `none` each need a reason in the design. T0 has no design: its one batch is `none` unless the author asks for tests. If the work turns out to change the product's behaviour, the build stops and the ticket is re-triaged.

`build` works a `red-first` batch in this order:

1. Write the batch's tests.
2. Run only those tests and confirm that each one fails. A test that passes before the code exists is reported: it proves nothing, or the behaviour is already there.
3. Commit the tests as a working commit. `status.yaml` records the batch as red, with the names of the tests that failed.
4. Write the code without editing those tests, until they pass.
5. Run the project's checks, tidy the batch's commits (see Commits), and push.

A red commit never reaches the remote: it fails by definition, so it is folded into the batch's commit before the push. Until then it is marked as a working commit by a `Working: red` footer, which is what the `pre-push` hook looks for. The record that the tests failed first is in `status.yaml`, not in the history.

If a red test turns out to be wrong, changing it is a departure: it is recorded in the batch's commit, or, if it changes an R, the design is edited and accepted again.

## Commits

**Tidying.** Before a push, the commits that haven't been pushed are reorganised into the fewest commits that are each a meaningful unit and each pass the project's checks. For a build batch that is normally one commit: its red tests, its code and any fix-ups together.

Two kinds of commit are left as they are:

- *Pushed commits.* The build's tidying never rewrites them. The process rewrites pushed commits in two places only, each pushed with `--force-with-lease`: a rebase onto the main branch, and ship's fold.
- *Acceptance commits.* Each is made once, in its final form, as a single documentation commit with its footer.

**The fold at ship** (#90). When `sdlc ship` passes, the branch is rebuilt: each commit that changes something outside the ticket's folder is kept, with its message, author and date, and without its changes to the folder; the commits that change only the folder (triage, acceptances, the review's record, the summary) are dropped; one last commit, `docs: record the ticket's documents`, holds the folder in its final form. The tip's tree is unchanged, so the review's patch id still holds. A branch with a merge commit is refused, and so is a remote branch with commits the local one lacks, which the forced push would overwrite. `ship_tidy: false` in `.claude/sdlc.yaml` turns the fold off.

**Messages** follow the Conventional Commits form, with the ticket in a footer:

```text
feat(engine): axles stop inside a wheel's hole

Departure: R3: a wheel with no hole is skipped, not refused
Refs: #34
```

- The ticket goes in a `Refs:` footer, not in the subject, where GitHub puts a PR's number. The footer takes any id that matches `ticket_pattern`.
- `Closes #34` goes in the PR's description, so the issue closes at the merge.
- A breaking change carries `!` after the type and a `BREAKING CHANGE:` footer. A project can require that for paths it names in `sdlc.yaml` (`breaking_paths`).
- Acceptance commits use the `docs` type, so release tooling leaves them out of the notes.

**Enforcement** is by git's own hooks, which `init` installs, so that they hold for the author's commits as well as Claude's:

- `commit-msg` adds the `Refs:` footer from the branch's name, then rejects a message that isn't in the conventional form or that names another ticket.
- `pre-push` rejects a push that holds a working commit, or a commit that fails the message check.

**Which ticket a push is judged against** (#34, #45). Each pushed ref is judged by the ticket ids at the start of its local and remote branch names. A side that isn't a branch has none, and a local `HEAD` is the current branch.

| Remote ref | `require_ticket` off | `require_ticket` on |
| --- | --- | --- |
| A branch with no ticket, such as `main` or `release` | no ticket | no ticket; also refused by name unless it is in `exempt_branches` |
| A branch with a ticket, and no local ticket (`main:34-x`, a sha) | no ticket | the remote ticket |
| A branch with a ticket, and the same local ticket | that ticket | that ticket |
| A branch with a ticket, and a different local ticket (`34-x:12-y`) | the local ticket | refused: pushed under another ticket |
| Not a branch, such as `refs/for/main`, pushed from a branch | the local ticket | the local ticket |
| Not a branch, pushed from something that isn't one either, such as a tag to a tag | not judged | not judged |

A push to `main` or `master` is shared even when a loose `ticket_pattern` matches the name. A deletion isn't judged either. "No ticket" means that commits are judged for the form, the breaking mark and working commits, but not for the `Refs:` footer. Commits pushed under a name with no ticket, such as `34-x:wip`, then count as known to the remote, so a later push to `34-x` doesn't judge their footers: `commit-msg` and CI's check on the PR do.

The message check also runs in CI on the PR, since a local hook can be skipped. On a branch with no ticket, only the conventional form is checked.

**How the hooks are installed** (#24, #49). The plugin's repo publishes a hook manifest, `.pre-commit-hooks.yaml`, with `sdlc-commit-msg` and `sdlc-pre-push`. `sdlc hooks install`, which `init` runs:

- with no hook config, writes a `.pre-commit-config.yaml` that names them at the plugin's release tag (`rev: v<version>`), plus each check it is given with `--check` (or, with no config yet, a leftover `gates` list from the settings) as a local `pre-push` hook. It then installs it with prek, or pre-commit when prek is missing;
- in a config it wrote, updates only `rev:`;
- for a config it didn't write, or a lefthook or husky setup, prints the lines to add and changes nothing.

The scripts that older versions wrote into `.git/hooks` are removed when a tool installs in their place. `sdlc hooks status` reads `installed`, `stale` (sdlc's `rev` isn't the plugin's version), `old` or `missing`.

Two limits hold under prek and pre-commit, which pass a pre-push hook no stdin and only the first ref that has new commits:

- only the first ref of a multi-ref push is checked;
- a push with no new commits isn't checked, so its branch name isn't judged.

Plain git, lefthook and husky pass every ref, and CI's message check covers the commits.

**The checks** (#50). The project's lint, format and test commands live only in `.pre-commit-config.yaml`; `gates` is gone from the settings. `sdlc batch green` and `sdlc ship` run them through the hook tool: `run --all-files --hook-stage pre-commit`, then `--hook-stage pre-push`, after marking the batch's new files intent-to-add so hooks that take file names see them. They refuse when the tool or the config is missing, and for a lefthook or husky project, which has no pre-commit config to run them from. A leftover `gates` key loads with a warning. The checks sit at `pre-push`, so `sdlc batch red` still commits its failing tests through the hooks.

**Releases.** The hook config pins sdlc's hooks to a tag, so a change to the hooks' behaviour or to the settings keys bumps `version` in `.claude-plugin/plugin.json` in its PR. After the merge, the `release` workflow (#73) pushes the tag `v<version>` at the merge commit, when the push to `main` changed the version. A tag is never moved, and the push is never forced: a tag found at a commit off `main`'s history fails the run, and one found earlier on `main` (a reverted bump) is left alone. Until the tag is pushed, a config at that `rev` can't be installed. If the run fails, re-run it, or push the tag by hand: `git tag v<version> <merge commit> && git push origin v<version>`.

**Changelog** (#74). `CHANGELOG.md` has a section for each release from 0.6.0, newest first, headed `## <version>`, each with `### Changed` and an `### Upgrade` note that lists at least `sdlc hooks install` and, once the CI ticket check exists, rewriting it with `sdlc ci-workflow`. The ticket that makes a change a project sees, breaking or not, writes its line in its own PR, under `## Unreleased`: in `### Changed`, and in `### Upgrade` when the project must act. A commit marked breaking only because it touches a breaking path, and changing nothing a project sees, needs no note. The PR that bumps `version` renames `## Unreleased` to `## <version>`, or writes that section if there is none. `tests/test_changelog.py` fails a bump whose version has no section, a section newer than the version, sections out of order, and a release with no upgrade note. Whether each breaking change has its note is checked in the code review of the bump's PR, not by a test. The release section has no date: the tag's is the date.

**A newer key** (#86). A project adopts a key that a newer sdlc added by setting `sdlc_version` in its settings to the version that added it. A reader older than that version, such as a git hook or a CI check at an earlier `rev`, or a teammate's plugin, leaves out the keys it doesn't know and names them: on stderr, and in a line at session start. A reader at that version or newer refuses an unknown key by name, as every reader does when the settings name no version, so a misspelled key is caught by every up-to-date reader. A reader below the settings' version can't tell a misspelled key from a newer one, so the hook and CI `rev` are best kept at that version. An unknown value of a known key is refused by every reader. sdlc 0.7.0 and older refuse `sdlc_version` itself, so every reader moves to 0.8.0 before a project sets it.

## Worktrees

Each project sets a policy in `sdlc.yaml`:

- **`never`:** every issue's branch is made in the main checkout.
- **`when-busy`:** a worktree is used only when the main checkout has uncommitted changes or is on another issue's branch that isn't done.
- **`always`:** every issue gets a worktree, which suits running sessions in parallel.

For a repo at `~/code/repo-a`, worktrees go in `~/code/repo-a-worktrees/<issue>-<slug>`. The parent folder is a setting, with that as its default.

A new worktree has none of the files that git ignores, so `sdlc.yaml` lists setup commands, and `triage` runs them after it makes the worktree. `triage` then tells the author to open the session there.

The hooks find the feature folder from the branch name, so they work the same in a worktree. `ship` gives the command to remove the worktree after the merge. It doesn't remove it, since the session is running inside it.

## Agents

One agent: **`reviewer`**, read-only, used by `design` at T2.

**Models.** A skill names no model: it runs in the author's session, in the model the author chose. The agent's file names its default by alias, `inherit`, never by model id, so the plugin doesn't go stale. A project overrides it in `sdlc.yaml` (`models: {reviewer: opus}`), and the skill passes the model when it starts the agent. A reviewer on a different model from the author's may catch different things; that is the project's choice to try.

## Hooks

**Gate, on edits (`PreToolUse` for Edit and Write).** The hook reads the branch name, finds the folder, and reads `status.yaml`. It blocks the edit, with the reason, when all of these hold:

- the branch has a leading issue number;
- the tier is T1 or above;
- the stage is before build;
- the file is outside the features folder and outside the paths that `sdlc.yaml` lists as always open (by default `docs/`).

It exits with code 2, so the reason reaches Claude. A bypass for the session lets the edit through. T0 branches and branches with no number are left alone.

**Session start.** Prints the issue, tier and stage, and names an accepted document that changed since it was accepted.

Both hooks read only local files, so they are fast and work offline.

## Code review

Review runs in `ship`, after the build and before the PR is marked ready, so the author only opens a PR that has been reviewed and fixed at least once. Several rules here come from Anthropic's account of [how the Claude Code team reviews code](https://claude.dev/blog/solving-code-review-at-anthropic/).

| Tier | Passes |
| --- | --- |
| T0 | None unless the author asks |
| T1 | `/code-review` at medium effort |
| T2 | `/code-review` at high effort, then `/security-review` |

The max and ultra levels run only when the author asks.

**Rounds.** Fixes introduce bugs of their own, so after the fixes one re-review runs on the fix diff only, at the same effort. It stops there, unless the re-review finds a blocker. On #29, the second round found three bugs that the fixes had introduced, and two further rounds found none.

**Findings.** A finding is fixed, or declined with its evidence. The declined ones are listed in the summary and the PR. A bug that the PR didn't introduce isn't fixed in this PR: it becomes an issue of its own.

**What review covers** (#41). After the last round, `sdlc review` records in `status.yaml` the patch id of the branch's diff against the main branch, as it was reviewed. The base is `origin/main`, else `main`, then the same for `master`, else `origin/HEAD`. The diff leaves out the ticket's folder, which `sdlc` writes after the review. If the diff changes, by a new commit or by a rebase that had to resolve conflicts, the id changes and the review is stale. A clean rebase leaves the id as it was. At T1 and T2, `ship` refuses while the review is missing or stale. A branch that changes only its folder needs none, and so does T0.

**Review policy.** The local `/code-review` reads `CLAUDE.md` and doesn't read `REVIEW.md`. Only the managed Code Review service on GitHub reads `REVIEW.md`, from the base branch. So the rules are split by who must see them:

- a rule that the code must follow goes in `CLAUDE.md` or `AGENTS.md`;
- review-only tuning (what failure looks like, what to skip, the cap on nits) goes in `REVIEW.md`.

## Per-project settings

`.claude/sdlc.yaml`, written by `init` and committed. An example project's:

```yaml
tracker: github                  # the only one built; see Out of scope
ticket_pattern: '\d+'            # the id at the start of a branch and folder name
features_dir: docs/features
open_paths: [docs/**]            # editable before the design is accepted
protected_paths: []              # raise the tier to at least T2
test_globs: ["**/tests/**"]
tier_rules:                      # raise only
  - {paths: ["packages/**/schemas/**"], min_tier: 2}
  - {needs_adr: true, min_tier: 2}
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
  tools: []
models: {}                       # such as {reviewer: opus}; empty keeps the default
architecture: docs/architecture.md   # checked against at T2 (#80); empty: none
sdlc_version: 0.9.0              # the sdlc version these settings were written for (#86); empty: none
ship_tidy: true                  # fold the ticket's bookkeeping into one commit at ship (#90)
```

## Failure handling

- **Offline, or `gh` fails.** Work goes on from `status.yaml`. `next` re-syncs the labels when GitHub is reachable.
- **`status.yaml` missing or unreadable.** The gate hook warns and lets the edit through. A broken file must not stop work.
- **Labels and file disagree.** The file wins.
- **A branch with no issue number.** The hooks do nothing. `main` and scratch branches work as they do today.
- **A session breaks while drafting.** `design.md` is on disk, uncommitted, and the design skill resumes from it.
- **The reviewer fails.** It is run once more. If it fails again the author is told, and it is never counted as a review that found nothing: `sdlc accept` at T2 still needs the `Reviewer:` line.
- **A red test passes before the code is written.** `build` stops and reports it. The author decides whether the test is wrong or the batch is already done.
- **A worktree's setup command fails.** `triage` reports the output and leaves the worktree in place, so the author can fix it and carry on.
- **A tidied commit fails the checks.** The tidy is undone, back to the working commits, and `build` reports which commit failed.
- **The git hooks aren't installed** (a fresh clone, or a worktree made by hand), are the old scripts, or are at another version. The session-start hook says which, and names `sdlc hooks install`. CI's message check still holds.
- **An accepted document was edited and not accepted again.** Its hash no longer matches. The gate hook warns, and `ship` refuses until it is accepted again.
- **The branch was rebased.** Nothing in the trail changes. The review stands if the diff's patch id is the same.
- **The tier was wrong.** Raising it is proposed by any stage skill. The author can also bypass and record why.
- **A ticket from before #40.** It loads as described under Feature folder and state, and carries on.
- **The settings are written for a newer sdlc** (`sdlc_version` is above this one's). The keys this sdlc doesn't know are left out and named, on stderr and at session start. The gate, the git hooks and the CI check keep working with the rest. With no version, or one this sdlc has reached, an unknown key is refused by name, and the message names the ways out.

## Testing

- **Hook scripts** are unit-tested against small fixture repos: each tier, each stage, a bypass, a missing file, a branch with no number, and the same from inside a worktree.
- **The commit check** is tested on messages: each conventional type, a missing or wrong ticket, a breaking mark missing on a breaking path, a branch with no ticket. **Tidying** is tested in a fixture repo: a red, a code and a fix-up commit become one; a pushed commit and an acceptance commit are left alone; a failing result is undone.
- **Acceptance** is tested for each refusal: an open `[NEEDS DECISION]` outside code, a T2 design without its `Reviewer:` line, the wrong stage, no change since the last acceptance. A legacy status file is tested to load in the new form.
- **The worktree policy** is tested for each mode against a fixture repo: a clean checkout, a dirty one, and one on another issue's branch.
- **The skills and the agent** have shape tests: each skill names only commands and templates that exist, and the agent is read-only and returns the finding form.

## Out of scope

- The playbook's managed settings, production release gates, monitoring bands and Slack incident play. They are for teams and deployed services.
- A bug-finding reviewer of our own. `/code-review` does that.
- Trackers other than GitHub issues, such as Jira. Every call to the tracker goes through one module with a small interface, and the ticket id is text, so another tracker is one new module when a project needs it.
- ADRs as a plugin feature. A ticket's decisions live in its `design.md`. Project-wide decisions live in the project's own design docs. A project that keeps ADRs can still raise the tier for a decision that needs one (`needs_adr`).
