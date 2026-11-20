# Lean the process: one design document, one review pass, tiers 0 to 2

Issue #40. Written in the new shape this ticket introduces. It is built outside the chain under `/sdlc:bypass`, the way milestone 1 was, because the current chain would make it a tier 3 ticket with two grills. See "How this ticket gets through" at the end.

## Why and what

The issue gives the evidence. In short, the interview, the three documents and the three grill rounds cost most of a ticket's time, and they didn't find the bugs. Code review found them. This ticket keeps issue-first triage, the edit gate, red tests first, the commit hooks, one fresh-context review of the document at tier 2, and `/code-review` on the diff. It removes the rest.

**Non-goals:**
- Recording the code review and making `ship` refuse until it is done. That is #41.
- Moving the hooks to a pre-commit config (#24).
- Rewriting the old feature folders. They stay as history.
- Deleting the old GitHub labels. That is done by hand after the merge (see Risk and revert).

## Design

### The process after this ticket

| Tier | When | Stages | Document | Before build |
|---|---|---|---|---|
| 0 | Typo, bump, config, docs | triage, build, review, done | none | none |
| 1 | A bug fix or a small change in one area (the default) | triage, design, build, review, done | `design.md`, short | none |
| 2 | A new surface, a format or schema change, hooks, work that is hard to undo | triage, design, build, review, done | `design.md`, full | one reviewer pass |

The design skill drafts `design.md` from the issue and the code. A choice that the repo can't settle is written as `[NEEDS DECISION]` and put to the author with the question dialog. At tier 2 the skill then runs one reviewer agent and fixes what it agrees with. It asks the author only about the findings it disagrees with. Last, it adds the `## Review` section. It asks for acceptance once. `sdlc accept design` makes the ticket's only documents commit after triage.

**Departures from the document during the build:**
- A departure that leaves every R as written goes only in the batch's commit body.
- A departure that changes an R stops the build for the author. On their word, `design.md` is edited and accepted again, as an accepted document is today.

Ship collects both kinds into the summary and the PR.

### Interfaces that change

**`status.yaml`**
- `STAGES` = `triage, design, build, review, done`.
- `ARTIFACTS` = `design`.
- A tier is 0, 1 or 2.
- `new()` writes no `grill` key.

`load()` reads old files without failing:
- tier 3 is read as 2;
- the stages `intent`, `spec`, `grill-spec`, `plan` and `grill-plan` are read as `design`;
- a `grill` key is ignored.

`save()` writes the new values.

**Legacy acceptance.** For a ticket started before this change, an accepted `plan` stands in for an accepted `design`:
- `tiers.retier` doesn't send that ticket back to `design`;
- the build and ship skills read `plan.md`, and `spec.md` if there is one, when `design.md` is absent.

**`sdlc` commands**

| Command | After |
|---|---|
| `sdlc accept [design]` | The argument is optional and defaults to `design`. A legacy name (`intent`, `spec`, `plan`) is allowed only to re-accept a document already under `accepted`. |
| `sdlc advance` | Removed |
| `sdlc grill …` | Removed, with `sdlc/grill.py` |
| `sdlc start`, `sdlc tier`, `sdlc retier` | `--tier` / `--rubric` take 0 to 2. `sdlc tier --needs-adr` stays |
| `sdlc next` | At stage `design` it prints `skill: sdlc:design` |
| `sdlc labels ensure` | Its message says `tier:0` to `tier:2` |

**`sdlc accept design` refuses, changing nothing:**
- while `design.md` holds `[NEEDS DECISION]` outside a fenced code block or an inline code span. The message names each line number;
- at tier 2, unless `design.md` has a `## Review` section with a line that starts `Reviewer:`. The template has no such section: the design skill writes it after the reviewer agent returns, as `Reviewer: <n> findings (<b> blockers, <m> majors, <k> nits), <date>` or `Reviewer: NO FINDINGS, <date>`;
- at a stage other than `design`, unless it is a re-acceptance of a changed document.

On success it records the hash and moves the stage to `build`. It makes one commit with `design.md` and `status.yaml`, the subject `docs(design): accept the design` (or `accept the changed design`), and the footer `Accepted: design`.

**Settings**
- A tier rule's `min_tier: 3` is read as 2, so the projects already set up keep working.
- `needs_adr` rules keep working. Triage still decides whether a decision is one the project would record as an ADR, and passes `--needs-adr`. Only the drafting of ADRs is gone.
- The `models` key takes `reviewer`.

**Labels:** `tier:0` to `tier:2`, described by their documents, and `stage:<s>` for the new stages.

**`templates/design.md`** has these headings. `## Review` isn't one of them.

```
# <title>
## Why and what        link the issue; non-goals; for a bug: observed, expected, root cause
## Design              tier 2: approach, interfaces that change, failure handling
## Decisions           tier 2: "D1. X over Y, because …"
## Behaviour           R1, R2 … one behaviour each, each proved by a named test
## Plan                per batch: Mark, Files, Tests (each with its R#). No code bodies
## Risk and revert     only when more than `git revert` is needed
```

A comment in the template says how to use `[NEEDS DECISION]`. `templates/intent.md`, `templates/spec.md` and `templates/plan.md` are removed.

**Skills**
- `brainstorm` becomes `design`. It states the `[NEEDS DECISION]` rule and the departure rule above. `grill` is removed.
- `triage` covers tiers 0 to 2. Rubric scores of 2 and 3 both give tier 2. The `--needs-adr` judgment stays.
- `build` reads `design.md`, or a legacy ticket's `plan.md`. A departure goes in the batch's commit body as a line `Departure: R<n>: <what and why>`, or `Departure: <what and why>` when no R is affected.
- `ship` collects the `Departure:` lines from `git log`. It states the review rule: `/code-review` at medium for tier 1 and at high for tier 2, plus `/security-review` at tier 2, then fix, then one re-review of the fix diff only.
- `next`, `init` and `bypass` follow the new names. `init` keeps its `needs_adr` proposal, at `min_tier: 2`.
- Every decision point uses the question dialog (#19): confirming the tier, accepting the document, a disputed review finding, and the end of the build.

**Agents:** `agents/reviewer.md` replaces `critic`, `naive-reader`, `readiness` and `zoom-out`. It is read-only, its model is `inherit`, and it returns the existing `FINDING … END` / `NO FINDINGS` form. Its brief:
- Does the document match the code (paths, names, signatures, files missing from the plan)?
- How does it fail (edge cases, error paths, contradictions, existing users)?
- Which behaviours have no test?
- Is anything over-built or already in the codebase?

It reports blockers and majors, and at most five nits.

**This repo's `.claude/sdlc.yaml`:** `protected_paths` becomes `hooks/**`, `.github/workflows/**`, `sdlc/status.py`, `sdlc/commits.py`, `sdlc/githooks.py` and `sdlc/gate.py`. `tier_rules` becomes empty. The empty, untracked `githooks/` folder, the target of the old `githooks/**` entry, matches nothing.

**Plugin version:** 0.1.0 becomes 0.2.0, in `.claude-plugin/plugin.json` and `sdlc/__init__.py`, so installed copies update.

### Failure handling

- **An old status file:** read as described above.
- **A ticket in another project at an old documents stage** lands at `design`. The design skill writes `design.md` from its intent, spec or plan, and leaves those files untouched. A legacy file that is accepted and then changed would make `ship` refuse for good.
- **A ticket in another project at `build` or `review`** carries on from its accepted `plan.md`.
- **A session that breaks while drafting:** `design.md` is on disk, uncommitted, and the design skill resumes from it.

## Decisions

- **D1.** One document over three. The three files exist in the playbook for three owners, and here one author holds all three roles.
- **D2.** The review is a step in the design skill at tier 2. A `Reviewer:` line that the skill writes after the agent returns is what `sdlc accept` checks. The alternative was a grill stage with `sdlc advance`, which adds a stage and a commit around one agent call.
- **D3.** Departures that keep every R go in the commit body, over a `Departures` section in `design.md`. Editing the document changes its content hash and forces a re-acceptance, the churn seen on #17, #29 and #32. A change to an R is still a document change.
- **D4.** Old values are read as new ones, over a migration command. Old folders are history, and an in-flight ticket elsewhere keeps working.
- **D5.** The draft isn't committed until acceptance, over draft commits that are folded later (#33). Folding is no longer needed, and a break loses nothing.
- **D6.** One reviewer with a combined brief, over four. On the past tickets the critic found 49 of the 59 real items. Readiness's code check and zoom-out's over-building question move into its brief.
- **D7.** Keep `--needs-adr` in triage, over removing it. Projects set up with a `needs_adr` rule keep their floor, and it costs one judgment at triage.

## Behaviour

- **R1.** Stages are `triage, design, build, review, done`, and the only artifact is `design`. Tier 0 runs `triage, build, review, done`. Tiers 1 and 2 run all five.
- **R2.** `sdlc start`, `sdlc tier` and `sdlc retier` refuse tier 3. `sdlc start` at tier 1 or 2 leaves the ticket at `design`.
- **R3.** A status file with tier 3 loads as tier 2. One at `intent`, `spec`, `grill-spec`, `plan` or `grill-plan` loads at `design`. A `grill` key is ignored, and saving writes the new form.
- **R4.** A tier rule with `min_tier: 3` raises to tier 2.
- **R5.** `sdlc accept` at stage `design` records the hash, moves the stage to `build`, and makes one commit with the subject, files and footer above.
- **R6.** `sdlc accept` refuses while `design.md` holds `[NEEDS DECISION]` outside code, names each line, and records nothing. The marker inside backticks or a fence doesn't count.
- **R7.** At tier 2, `sdlc accept` refuses a `design.md` with no `## Review` section, and one whose `## Review` has no line starting `Reviewer:`. At tier 1 it asks for neither.
- **R8.** `sdlc accept plan` re-accepts a changed `plan.md` that a legacy ticket has under `accepted`. It refuses a legacy name that isn't under `accepted`.
- **R9.** `sdlc advance` and `sdlc grill` are unknown commands. `sdlc next` at `design` prints `skill: sdlc:design`.
- **R10.** The gate blocks a source edit at `triage` and `design`, and allows it at `build`. Its message speaks of the design, not the plan.
- **R11.** The session-start line says no more about grill findings.
- **R12.** `ensure_labels` creates `tier:0` to `tier:2` and the five stage labels.
- **R13.** `templates/design.md` has the headings above and no `## Review`. The intent, spec and plan templates are gone.
- **R14.** `agents/` holds only `reviewer.md`. It is read-only, its model is `inherit`, and it uses the FINDING form.
- **R15.** `retier` on a legacy ticket at `build` with an accepted `plan` keeps it at `build`, whether the tier is raised or lowered.

## Plan

There are two batches. **Each ends with the whole suite green**, since the gates run all of `pytest`. Batch 1 is large because the stages, the CLI, the skills and the agents are pinned by each other's tests.

**Batch 1: the process.** Mark: red-first for the code's tests. The skill, agent and template tests follow their files.

- **Code files:**
  - `sdlc/status.py`, `sdlc/tiers.py`, `sdlc/accept.py`, `sdlc/cli.py`, `sdlc/session.py`, `sdlc/tracker.py`
  - `sdlc/gate.py` (its docstring and message)
  - `sdlc/build.py` (its docstring names grill-fix commits)
  - `sdlc/grill.py` (deleted)
- **Text files:**
  - `skills/design/SKILL.md` (from `skills/brainstorm/`)
  - `skills/grill/` (deleted)
  - `skills/triage/SKILL.md`, `skills/next/SKILL.md`, `skills/build/SKILL.md`, `skills/ship/SKILL.md`, `skills/init/SKILL.md`, `skills/bypass/SKILL.md`
  - `agents/reviewer.md` (new), with `critic.md`, `naive-reader.md`, `readiness.md` and `zoom-out.md` deleted
  - `templates/design.md` (new), with `templates/intent.md`, `templates/spec.md` and `templates/plan.md` deleted
  - `templates/summary.md`
  - `templates/sdlc.yaml` (comments: tier rules, `models`)
  - `hooks/hooks.json` (description)
- **Test files:**
  - `tests/test_status.py`, `tests/test_tiers.py`, `tests/test_accept.py`, `tests/test_tracker.py`, `tests/test_gate.py`
  - `tests/test_build.py` (the `SKILL_FOR` table and the old stages)
  - `tests/test_worktree.py` (the stage that `sdlc start` writes)
  - `tests/test_tier_zero.py`, `tests/test_hooks.py` (the session line), `tests/test_templates.py`, `tests/test_agents.py`
  - `tests/test_grill.py` (deleted)
- **Tests:**
  - `test_stages_and_artifacts` (R1)
  - `test_stages_per_tier` (R1)
  - `test_tier_three_is_refused` (R2)
  - `test_start_leaves_tier_one_and_two_at_design` (R2)
  - `test_legacy_tier_and_stage_load_as_new` (R3)
  - `test_legacy_grill_key_is_ignored` (R3)
  - `test_rule_min_tier_three_raises_to_two` (R4)
  - `test_accept_design_commits_once_and_moves_to_build` (R5)
  - `test_accept_refuses_open_decision_marker_with_lines` (R6)
  - `test_accept_ignores_marker_in_code` (R6)
  - `test_tier_two_accept_needs_review_section` (R7)
  - `test_tier_two_accept_needs_reviewer_line` (R7)
  - `test_tier_one_accept_needs_no_review_section` (R7)
  - `test_legacy_plan_is_re_accepted` (R8)
  - `test_legacy_name_not_accepted_is_refused` (R8)
  - `test_advance_and_grill_are_gone` (R9)
  - `test_next_names_design_skill` (R9)
  - `test_gate_blocks_at_design_opens_at_build` (R10)
  - `test_session_line_has_no_grill_count` (R11)
  - `test_labels_are_tiers_zero_to_two_and_new_stages` (R12)
  - `test_the_design_template_has_its_headings_and_no_review` (R13)
  - `test_the_old_templates_are_gone` (R13)
  - `test_only_the_reviewer_agent_exists` (R14)
  - `test_retier_keeps_legacy_ticket_at_build` (R15)

  The existing tests that pin the old stages and the old routing are rewritten to match. The existing agent tests are kept for `reviewer`. The existing skill tests (only known commands and templates) cover the renamed skills.

**Batch 2: docs, settings and version.** Mark: none, since this is docs, settings and a version string. `tests/test_skeleton.py` checks the version pair.
- **Files:** `docs/design.md` (the decisions table, Tiers, Feature folder and state, Stages, Skills, The grill becomes Design review, Agents, Commits, and the dangling "ADR 10"), `CLAUDE.md`, `templates/agents-block.md`, `README.md`, `.claude/sdlc.yaml`, `.claude-plugin/plugin.json` (description and version), `sdlc/__init__.py` (version).

## Risk and revert

- **Reverting the PR restores the old chain.** A ticket started in between has a `design.md` that the old tooling can't accept. Finish or re-triage that ticket by hand.
- **Other projects that use the plugin** pick this up with the 0.2.0 update. Their in-flight tickets carry on by R3, R4, R8 and R15.
- **After the merge, by hand:** delete the GitHub labels `tier:3`, `stage:intent`, `stage:spec`, `stage:grill-spec`, `stage:plan` and `stage:grill-plan`. Then run `sdlc labels ensure`.

## How this ticket gets through

Its `status.yaml` is tier 3 at `intent`, and the old tooling can't accept a `design.md`.

1. The author accepts this document in conversation and opens the gate with `/sdlc:bypass`.
2. **Batch 1 is committed by hand,** because `sdlc batch` needs stage `build`. The red tests are run and seen to fail before the code, and their output goes in the PR.
3. **With batch 1's code in place,** the status loads as tier 2 at `design`. `sdlc accept design` records the acceptance the author already gave and moves the ticket to `build`.
4. Batch 2 goes through `sdlc batch green --batch 2 --last`, which moves the ticket to `review`.
5. Then the ship skill runs, with the new review rule applied to this PR.

## Review

Reviewer: 11 findings (0 blockers, 6 majors, 5 nits), 2026-11-18. All 11 are fixed in this version:

- batches that couldn't each pass the suite;
- files missing from the plan;
- the `## Review` check passing before any review;
- legacy tickets at build;
- legacy files changed by the fold;
- `needs_adr` rules left with no trigger;
- the marker not being taught;
- R changes during the build;
- the version bump;
- a protected path that matches nothing;
- how this ticket itself ships.

None was declined.
