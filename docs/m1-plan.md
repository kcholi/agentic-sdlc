# AI SDLC plugin, milestone 1 (core chain): plan

As of 2026-11-13. The plan for milestone 1 of [the AI SDLC plugin design](design.md): the repo, the state file, the two hooks, the tier classifier, and the skills for triage, brainstorm, grill (with its four reviewers), build, ship and next. It ends with the plugin installed in this project, ready for Build mode as the pilot.

Milestone 1 is built the current way: one draft PR in the new repo, a push at each batch's gate. The process it builds doesn't exist yet to run it.

## What was found

- **Plugin layout.** The plugins installed on this machine (`hookify`, `session-hub`) show the layout: `.claude-plugin/plugin.json`, `skills/<name>/SKILL.md`, `agents/<name>.md`, `hooks/hooks.json`, with hook commands that start from `${CLAUDE_PLUGIN_ROOT}`. A marketplace is a `.claude-plugin/marketplace.json` that lists plugins by source, as `~/.claude/local-mods` does. One repo can be both the marketplace and the plugin.
- **Hooks in Python.** `hookify`, an official plugin, runs its hooks as `python3` scripts. Python 3 is on every machine these projects use, and the same code can serve the hooks and the skills.
- **The installed tools.** Claude Code is 2.1.303 and `gh` is signed in, so `triage` can create issues, labels and draft PRs.
- **Three things checked against the docs in batch 0** (Claude Code 2.1.303):
  1. A skill with `disable-model-invocation: true` in its frontmatter runs only when the author types its command. `bypass` uses it.
  2. A skill's body can read the session's id as `${CLAUDE_SESSION_ID}`, and a hook receives the same id as `session_id`. So a bypass lasts one session, and decision 3's four-hour fallback isn't needed.
  3. A `PreToolUse` hook receives JSON on stdin with `session_id`, `cwd`, `tool_name` and `tool_input`; for Edit and Write the path is `tool_input.file_path`. Exit code 2 with the reason on stderr blocks the edit and gives the reason to Claude. The matcher is `Edit|Write|MultiEdit|NotebookEdit`.
- **Also learned there:**
  - Files in a plugin's `bin/` folder are on the Bash tool's path, so the helper is a `bin/sdlc` wrapper that the skills call by name.
  - Hooks get `CLAUDE_PLUGIN_ROOT` and `CLAUDE_PROJECT_DIR` as environment variables; a skill gets them only as text substituted into its body.
  - A session-start hook's plain output goes into Claude's context. Whether the author sees it isn't documented, so the hook is checked by hand in batch 2.
  - An Agent call's `model` overrides the model in the agent's file, which is how a project's `models` setting takes effect.
  - The input fields for MultiEdit and NotebookEdit aren't documented. The gate hook reads `file_path` and, where it is missing, `notebook_path`, and lets the edit through with a warning if it finds neither.

## Shape of the code

One small Python program does everything that must be exact. The skills are prompts that call it.

```text
agentic-sdlc/
  .claude-plugin/plugin.json, marketplace.json
  sdlc/                     Python, standard library only
    status.py               read and write status.yaml
    config.py               read .claude/sdlc.yaml
    gate.py                 may this file be edited now?
    tiers.py                hard rules: raise only
    grill.py                parse grill.md, counts, first open branch, add, resolve
    worktree.py             main checkout or worktree, by policy
    commits.py              check a message; add the ticket footer; tidy unpushed commits
    tracker.py              every gh call: create or adopt an issue, set tier and stage, link the PR
    cli.py                  `sdlc <command>`, used by skills and hooks
  bin/sdlc                  the wrapper that puts the helper on the Bash tool's path
  hooks/hooks.json, gate.py, session_start.py
    githooks.py             write git's commit-msg and pre-push hooks, each a call to `sdlc`
  skills/init, triage, brainstorm, grill, build, ship, next, bypass
  agents/zoom-out.md, naive-reader.md, critic.md, readiness.md
  templates/intent.md, spec.md, plan.md, grill.md, summary.md, sdlc.yaml, REVIEW.md, pull_request_template.md
  tests/                    pytest, with fixture repos made in tmp dirs
```

`status.yaml` and `sdlc.yaml` are only ever written by this program or by `init`, in a fixed, simple form (scalars, lists and one level of mapping), so a small reader in `status.py` is enough and nothing outside the standard library is needed. The reader refuses anything outside that form, and the gate hook treats a refusal as an unreadable file: it warns and lets the edit through.

## Batches

Each batch is marked as the design asks: `red-first`, `after` or `none`.

### Batch 0: the repo and the three checks (`none`: no behaviour yet)

- Create `~/code/agentic-sdlc` and the private GitHub repo `kcholi/agentic-sdlc`.
- `plugin.json` (name `sdlc`, version 0.1.0), `marketplace.json`, a README that says how to install, `pyproject.toml` with pytest and ruff through uv, and a CI workflow that runs both.
- Answer the three unverified points from the docs, and write the answers at the top of this plan (done; see What was found).
- Open the milestone's issues in the new repo, one per batch, so the backlog exists from the first day.
- Gate: the plugin installs from the local path and `/sdlc:` shows no commands yet without an error.

### Batch 1: state and settings (`red-first`)

- `status.py`: read, write, set the stage, record an acceptance (artifact, content hash, date), check an artifact against its recorded hash, record a bypass, record a batch's red or green phase. The file also carries `reviewed_patch` and `brief_url`, empty until milestone 3.
- `config.py`: read `sdlc.yaml`, with the design's defaults for anything missing, the `models` overrides among them.
- Folder lookup: branch name to ticket id, by `ticket_pattern`, to `<features_dir>/<id>-*`.
- Tests first: a round trip of the design's example file; each setter; a branch with no number; a `PROJ-123` id under a pattern that allows it; two folders with the same id (an error that names both); a file outside the simple form (refused).

### Batch 2: the gate hook, the session-start hook, the bypass (`red-first`)

- `gate.py`, by the design's four conditions. It also warns, without blocking, when an accepted artifact no longer matches its recorded hash. Output is exit code 2 with the reason and the name of the next skill to run, or exit 0.
- `hooks/session_start.py` prints the issue, tier, stage and open grill branches (the count is zero until batch 5).
- `skills/bypass`: author-only. It writes a marker for this session under the git-ignored `.sdlc/` folder, which the hook reads, and appends the record to `status.yaml`, which is committed.
- Tests first: every tier against every stage; a file in the features folder; a file in an open path; T0; no number; a missing and a malformed `status.yaml` (warn, exit 0); a bypass for this session and for another; the same from inside a worktree.
- Gate adds a timing check: the hook answers in under 100 ms on the fixture repo.

### Batch 3: tiers, triage, init, worktrees (`red-first` for the code; `after` for the skills)

- `tiers.py`: the hard rules. Given the rubric's tier and the paths and flags an issue names, return the tier and which rule raised it. It never lowers.
- `worktree.py`: `never`, `when-busy`, `always`; the path from the `dir` setting; the setup commands.
- `tracker.py`: the one module that calls `gh`. It creates or adopts an issue, creates the `tier:0` to `tier:3` and `stage:*` labels, sets one of each on an issue, and links the draft PR. The rest of the code calls it through a small interface and never calls `gh` itself. Tested against a fake `gh` on the path.
- `skills/init` and `skills/triage`, with the rubric written into `triage` as a table of four scores and worked examples. `init` also writes the PR template (Testing, Risk, How to revert) and the `REVIEW.md` template from `templates/`, installs the two git hooks (`commit-msg`, which also adds the footer, and `pre-push`), and offers to add the message check to the project's CI workflow.
- `commits.py`, the message half: parse a conventional message; check the type, the `Refs:` footer against the branch's ticket, and the breaking mark on `breaking_paths`; add the footer from the branch's name.
- Tests first for the message check: each type; no ticket, a wrong ticket, a branch with no ticket; a schema path with and without the breaking mark; the footer added once and not twice.
- Tests first for the three modules: a schema path gives T3 from any start; a protected path gives at least T2; a clean, a dirty and a busy checkout under each worktree mode; a failing setup command leaves the worktree and reports.
- The skills can't be tested before they exist. At the gate I run `init` and `triage` by hand in a scratch repo with a scratch GitHub issue, for a T0, a T1 and a T3 case, and show the results.

### Batch 4: brainstorm and the templates (`after`: prompts and templates)

- `templates/`: `intent.md` (the five sections), `spec.md` (numbered requirements, and a risk section used at T3), `plan.md` (batches, each with every file it touches, tests tied to requirement numbers, and its mark; at T3, a section on how to revert), `summary.md`.
- `skills/brainstorm`: the fork of your installed `brainstorming`, with the design's five changes. It keeps the parts that work: the hard gate against building before approval, one question at a time, two or three approaches with a recommendation, the self-review of the written artifact. The original's licence notice is kept (decision 4).
- On acceptance it calls `sdlc accept <artifact>`, which writes the artifact's content hash into `status.yaml`, commits both in one commit with an `Accepted:` footer, and moves the label.
- Tests: `accept` is code, so it is tested first in a fixture repo (one commit holds the artifact and its hash and carries the footer; the stage moved; after a rebase onto a new main the hash still matches and the commit is still found by its footer; an edit to the accepted artifact is reported as a mismatch). The skill is walked by hand in the scratch repo: an intent, a spec and a plan for a made-up T2 feature, then a broken session resumed in the middle of the spec.

### Batch 5: the grill (`red-first` for the code; `after` for the skill and agents)

- `grill.py`: parse `grill.md`; counts by status and severity; the first open branch in tree order; add a branch under a parent with the next id; set a stance; resolve, defer or reject with a reason; mark a branch as applied; record a round's reviewers as run or not run; reopen a fixed branch. `status.yaml`'s grill entry is updated on every change.
- `sdlc accept` refuses an artifact that has an open blocker or major, or a reviewer that didn't run and wasn't deferred.
- `agents/`: `zoom-out`, `naive-reader`, `critic`, `readiness`. Each has read-only tools, one narrow brief, and returns findings with a severity and the lines or requirement they target. The briefs are adapted from the Elephant-Goldfish Model's reviewer prompts, with its Apache-2.0 notice kept. Each file names its default model by alias (`inherit` for three, `sonnet` for `naive-reader`), and the skill passes a project's override from `sdlc.yaml`'s `models` when it starts an agent.
- `skills/grill`: picks the reviewers by tier and artifact; runs `zoom-out` first and stops on a blocker; runs the rest in parallel; merges duplicates and adds branches through `sdlc grill add`; takes a stance on each by the design's rules; walks blockers and majors one at a time and nits as one list; applies fixes; runs further rounds up to three.
- Tests first: the design's example branch parses; nested ids; a resume lands on the first open branch, or on a reviewer not yet run; a deferral with no reason is refused; a contest with no evidence is refused; a `naive-reader` finding can't take the contest stance; acceptance is refused with an open major, passes with only open nits, and is refused with a reviewer not run; a fourth round is refused.
- By hand: grill the made-up feature's spec from batch 4, into which I plant three flaws first (an undefined term, a missing failure case, a path that doesn't exist). The gate shows which the reviewers caught. Then stop the session in the middle of the walk, and resume.

### Batch 6: build, ship, next (`red-first` for the code; `after` for the skills)

- `sdlc batch red <n>` and `sdlc batch green <n>` record the phase. `red` runs the named tests and refuses unless each one fails. `green` runs the gate commands and refuses unless they pass.
- `commits.py`, the tidy half: `sdlc tidy` folds a batch's unpushed working commits into one by a soft reset to the batch's start, leaves pushed commits and acceptance and grill-fix commits alone, runs the gates on the result, and undoes itself if they fail. The `pre-push` hook rejects a working commit.
- `skills/build`: the red and green order, batch by batch, a tidy before each push, with a stop at each gate.
- `skills/ship`: refuses unless the gates pass; then `summary.md`, the PR template filled in from the plan and the gate output, the PR marked ready, and the worktree's removal command if there is one. `build` sets the stage to review after the last batch, and `next` sets it to done when the PR has merged.
- `skills/next`: read the state, re-sync the labels, call the stage's skill. In milestone 1 the review stage has no review skill yet, so `next` calls `ship` there.
- Tests first: a red, a code and a fix-up commit tidy into one with a valid message; a pushed commit is untouched; a tidy whose range holds an acceptance or grill-fix commit refuses and names it; a failing tidy is undone; `pre-push` rejects a working commit. `red` refuses a passing test; `green` refuses a failing gate; `next` maps every stage and tier to the right skill, and a merged PR to done; `ship` refuses on a failing gate; a label that disagrees with the file is rewritten.
- By hand: the made-up feature goes from its accepted plan to a ready PR in the scratch repo.

### Batch 7: the classifier's cases, and this project (`after`)

- A table of this repo's PRs #19 to #32, each with its title and the paths it touched. You label each with the tier it should have had. I run the rubric on each and we compare. A miss changes the rubric's wording or adds a hard rule, and the cases are kept in `tests/cases/` for milestone 4's evals.
- In brick-set-generator, on a branch: add the marketplace entry, run `/sdlc:init`, and check the written `sdlc.yaml` against the design's values for this project. A PR here adds `sdlc.yaml`, the issue template and the block in `AGENTS.md`.
- Tag the plugin 0.1.0.

## Decisions (defaults in bold)

1. The repo is **private**; or public from the start, which lets the other machines and CI install it with no token.
2. The hooks and the helper program are in **Python, standard library only**; or shell, which starts faster but makes the state file and the grill parser much harder to test.
3. A bypass lasts for **one session**. Batch 0 confirmed that the session's id reaches a skill, so the four-hour fallback is dropped.
4. The brainstorm skill is **a fork of your installed copy with its licence notice kept**; or written fresh from the design, which loses the wording that already works for you.
5. The scratch repo for the hand-run gates is **a private throwaway GitHub repo, deleted after batch 7** (it needs real issues and labels); or this repo with test issues, which would put noise in your backlog before it starts.
6. Order: **as above**. Batches 4 and 5 could swap, but the grill needs a spec to attack.

## The gate

Each batch: `uv run ruff check`, `uv run pytest`, the batch's hand-run steps where it has them, shown with their output, then a push so CI runs on the PR. The suite is small and uses only temporary repos, so it runs on the laptop.

What the hand-run steps can't prove is that the skills behave the same on the tenth run as on the first. That is milestone 4's job (evals); until then the pilot is the real test.
