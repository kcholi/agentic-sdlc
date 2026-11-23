# Autopilot: run a ticket from triage to a ready PR

Issue #55, tier 2.

## Why and what

The issue: `sdlc issue view 55`. The author opts in once, at triage, and the stage skills then run to a ready PR without their routine questions. The author's read of the design is replaced by a recorded automatic acceptance, which is refused for risky work.

**Non-goals:**

- Merging, waiting for CI, and Claude Code's permission prompts.
- The edit gate, the bypass, the checks and the review record are unchanged.
- The helper can't tell who runs a command. As with `sdlc accept` today, only skill text stops the model from switching the mode on or accepting as the author.
- Tier 0 still gets no code review unless the author asks for one.
- `sdlc batch green` doesn't check for protected paths. A departure into one is stopped by the build skill's text.

## Design

### State: `sdlc/status.py`

`new()` adds two keys, and `load()` reads them:

```yaml
autopilot: false      # true only when the author chose it
scores: null          # or [blast, newness, reversibility], each 0 to 3
```

- `load` reads `autopilot` as true only when the file says exactly `true`. Any other value is off.
- `load` reads `scores` as `null` unless it is a list of exactly three whole numbers from 0 to 3. A missing key is `null`.
- `record_acceptance(data, folder, artifact, date, by: str | None = None)` adds `by` to the entry when it is given. The author's entry keeps its present form.

An older plugin drops both keys when it saves, which turns the mode off. It keeps `by`, which is inside `accepted`.

### Commands: `sdlc/cli.py`

- **`sdlc start ... [--scores B,N,R] [--autopilot]`.** `--autopilot` without `--scores` is a usage error, raised before the branch is made, and so is a malformed `--scores`.
- **`sdlc retier ... [--scores B,N,R]`.** Without `--scores` it sets `scores` to `null`, since the old ones no longer describe the work. With `--scores`, the tier may stay the same, and the reason is recorded; without, the same tier is refused as today. `tiers.retier` gains `scores: list[int] | None = None`. `--lower`, the author's call, is also needed to lower a score or to record scores that are all below 3 when none are recorded.
- **`sdlc autopilot on|off`.** It saves the key and leaves `status.yaml` uncommitted, as `bypass` does: a commit above a red commit stops the batch from being folded. `on` is refused at stage `done`. It prints `autopilot: on` or `autopilot: off`. Setting the value it already has is not an error.
- **`sdlc next`** prints `autopilot: on` or `autopilot: off` after `stage:`.
- **An automatic acceptance that became risky.** When the design's entry has `by: autopilot` and `scores` is `null` or holds a 3, `next` prints a `first:` line and `ship` refuses, until the author accepts. `accept` then allows the author to accept a design whose text hasn't changed, and the entry loses `by`. The stage doesn't move, so a red batch can be finished first.
- **`sdlc accept design --auto`**, below.

`session.summary` adds `, autopilot on` after the stage when it is on.

### Automatic acceptance: `sdlc/autopilot.py`, new

`refusals(root, folder, data, cfg) -> list[str]` returns each reason why the design can't be accepted automatically. `accept.accept` gains `cfg: dict | None = None` and `auto: bool = False`. With `auto`, it raises `AcceptError` with all the reasons, before it writes anything, and otherwise records `by: autopilot`. The reasons:

1. The artifact isn't `design`, or it is already accepted. A changed design is always the author's to accept again.
2. `autopilot` is off.
3. `scores` is `null`, or holds a 3.
4. `design.md` has no `## Review` section with a `Reviewer:` line. This holds at tier 1 too.
5. `design.md` names a path that matches `protected_paths` anywhere in its raw text, comments and code included, in any letter case; or a listed file leads to one through symlinks; or the project has protected paths and the text has a path with a `..` part.
6. The files can't be read for certain: there is no `### Batch` heading, or a batch doesn't have exactly one `**Files:**` entry, or an entry holds anything but code spans, commas, list markers and whitespace, or ends in a comma.
7. A listed path is a folder, ends in `/`, is absolute, leaves the repo (symlinks followed), has a `..` part, or holds whitespace or any of ``*?{}[],:;#|<>"'\``.

A `**Files:**` entry runs from its line to the next list item at its own level or less that is `**Mark:**` or `**Tests:**`, the next heading, or the end of the file. Lines with no indent in between are part of it. Every code span in it is a path, normalised (`./a` is `a`). Headings and entries inside fenced code or HTML comments count like any others, and the document must also be readable without them. A `[NEEDS DECISION]` anywhere, code included, is a refusal too. The ordinary checks still apply. A missing file and the wrong stage are refused first, then reasons 1 to 7 are gathered, then the text checks run.

The author's `sdlc accept design` is unchanged, whatever the mode.

### Skills

- **triage:** section 4's scores are passed as `--scores` to `start` and `retier`. Section 6's dialog asks for the tier and for how to run: stage by stage (first) or autopilot. Autopilot is passed only when the author picks it there. With it, and with no worktree made, triage runs `sdlc:next` instead of ending. With a worktree, it ends as today.
- **next:** in autopilot, it says so in the status line. A `first:` line is a stop.
- **design:** in autopilot, the reviewer runs at tier 1 too; otherwise at tier 2 only, as today. Once the document is written, the skill scores the work again, and records scores that rose with `sdlc retier --scores`. A choice with a clear recommendation that is easy to undo is taken, and recorded under Decisions (included at tier 1) as `Dn (autopilot).` with the alternative set aside. Other choices are asked. It then runs `sdlc accept design --auto`, pushes, and runs `sdlc:next`. If `--auto` is refused, it shows the reasons and asks for acceptance as today. Once the author accepts, autopilot carries on. The skill's two lines that forbid accepting for the author, and the same rule in `docs/design.md`, gain one exception: `sdlc accept design --auto` in autopilot. Plain `sdlc accept design` always needs the author's word.
- **build:** the closing question is skipped, and `sdlc:next` runs.
- **ship:** there are no new questions. The PR description has an `## Autopilot decisions` section straight after `Closes #`. It lists each `(autopilot)` decision and says who accepted the design. At tier 0 it is left out: there is no design. `summary.md` names an automatic acceptance under Flags.
- **autopilot,** new: `disable-model-invocation: true`, `argument-hint: on | off`, and it runs `sdlc autopilot <arg>`. It is how the author switches mid-ticket.

**Stops.** Each skill keeps its existing stops. These are named as stops in autopilot:

- a choice with no clear recommendation, or one that is hard to undo;
- a reviewer finding that only something outside the files could decline, a reviewer that fails twice, or a blocker left after the second design pass;
- a departure that changes an R or touches a protected path the design doesn't list, or a tier that must rise;
- a red test that passes early, or a check that still fails after three attempts;
- a blocker found by the round that follows the re-review;
- uncommitted changes outside the ticket's folder that the session didn't make, or an edit that the gate refuses.

A stop leaves the mode on. Once the author answers, the work goes on in autopilot.

### Other files

`templates/design.md` says Decisions is kept at tier 1 in autopilot. `agents/reviewer.md`'s description says tier 2, and tier 1 in autopilot. `docs/design.md` and `README.md` describe the mode. `templates/agents-block.md` and `CLAUDE.md` say when autopilot reviews and accepts. `.claude/sdlc.yaml` adds `sdlc/accept.py` and `sdlc/autopilot.py` to this repo's protected paths.

## Decisions

- **D1.** A key in `status.yaml`, over an argument to each skill. A key committed at triage survives a new session and a worktree; a switch made later reaches another checkout once it is committed. The author's decision.
- **D2.** Risky work pauses for the author's acceptance. The author's decision.
- **D3.** Scores are stored as data, over reading them from `tier_reasons`, which is free text.
- **D4.** Anything uncertain (no scores, unreadable files) refuses the automatic acceptance, over allowing it. The cost is one question.
- **D5.** An author-only skill switches the mode mid-ticket, over an argument to `next`. It follows `bypass`.
- **D6.** The re-review's existing extra round for a blocker is kept, and autopilot stops if that round finds another. The alternative was stopping at the first. The issue's "remains" allows either.
- **D8.** The whole document is searched for protected paths, over reading them from the `**Files:**` entries. The reviews found several ways to hide a path from a Markdown reader. The cost is that a design which only mentions one also pauses. The author's decision.
- **D7.** The commit for batch 3 is marked breaking, because `skills/**`, `agents/**` and `templates/**` are in `breaking_paths`. The version stays 0.4.0: no hook or settings key changes.

## Behaviour

- **R1.** A new status has `autopilot: false` and `scores: null`, both round-trip, and a file without the keys loads with those values.
- **R2.** `autopilot` in any form other than `true` loads as off. Malformed `scores` load as `null`. Example: `[3, 3]`, `[4, 0, 0]`, `[true, 0, 0]`, `high`.
- **R3.** `start --autopilot --scores 1,2,1` records both. `--autopilot` alone, or malformed `--scores`, exits 1 and makes no branch.
- **R4.** `retier` with `--scores` records them, at the same tier too. Lowering any score, or recording scores that are all below 3 when there are none, is refused without `--lower`. Without `--scores`, it clears them, and the same tier is refused.
- **R5.** `sdlc autopilot on` and `off` save the key and make no commit. `on` is refused at `done`. Both are refused on a branch with no ticket.
- **R6.** `next` prints the mode, and the session summary names it only when on.
- **R7.** With the mode on, scores below 3, a review line and no protected path named, `accept design --auto` makes the acceptance commit, moves the stage to `build` and records `by: autopilot`, at tiers 1 and 2.
- **R8.** `--auto` is refused with the mode off.
- **R9.** `--auto` is refused when a score is 3 or `scores` is `null`.
- **R10.** `--auto` is refused, naming the pattern, when the document names a protected path anywhere. Examples: `./hooks/gate.py` in batch 2, on a continuation line, in a comment or a fence, or as `Hooks/gate.py:10`. A listed symlink to one is refused too.
- **R11.** `--auto` is refused when the files can't be read for certain, or a path is one that reason 7 names. Examples: `hooks/gate.py` without backticks beside a path with them; two `**Files:**` entries in a batch.
- **R12.** `--auto` is refused at tier 1 without the review line. The author's acceptance at tier 1 still needs none.
- **R13.** `--auto` is refused for a design already accepted, changed or not, and for a legacy document.
- **R14.** A refusal changes nothing: `status.yaml`, `HEAD` and the stage are as they were. It gives every one of reasons 1 to 7 that holds, at once.
- **R15.** The author's `accept design` works with the mode on, and records no `by`. Accepting a changed design again removes `by: autopilot`.
- **R16.** The triage, design, build and ship skills each carry their autopilot rules and stops. The design skill still reviews only tier 2, and asks for acceptance, with the mode off. The autopilot skill can't be invoked by the model.
- **R18.** When the acceptance commit fails, `status.yaml` is put back, and accepting again works. An interrupt after the commit was made leaves it as accepted.
- **R17.** After an automatic acceptance, when `scores` become `null` or hold a 3, `next` prints `first:` and `ship` refuses. The author's `accept design` on the unchanged text clears both, without moving the stage. An author's acceptance is never affected.

## Plan

### Batch 1: the mode and the scores are recorded

- **Mark:** red-first
- **Files:** `sdlc/status.py`, `sdlc/cli.py`, `sdlc/session.py`, `sdlc/tiers.py`, `tests/test_status.py`, `tests/test_autopilot.py`
- **Tests:**
  - `tests/test_status.py::test_autopilot_and_scores_round_trip` (R1)
  - `tests/test_status.py::test_malformed_autopilot_or_scores_load_as_unset` (R2)
  - `tests/test_autopilot.py::test_start_records_the_mode_and_scores` (R3)
  - `tests/test_autopilot.py::test_start_refuses_autopilot_without_valid_scores` (R3)
  - `tests/test_autopilot.py::test_retier_sets_or_clears_the_scores` (R4)
  - `tests/test_autopilot.py::test_the_autopilot_command_saves_without_a_commit` (R5)
  - `tests/test_autopilot.py::test_the_autopilot_command_refusals` (R5)
  - `tests/test_autopilot.py::test_next_and_the_summary_name_the_mode` (R6)

### Batch 2: automatic acceptance

- **Mark:** red-first. The author's half of R12 and the first half of R15 hold today; their tests pass before the code and aren't given to `sdlc batch red`.
- **Files:** `sdlc/autopilot.py`, `sdlc/accept.py`, `sdlc/status.py`, `sdlc/cli.py`, `.claude/sdlc.yaml`, `tests/test_autopilot.py`
- **Tests:** in `tests/test_autopilot.py`
  - `test_auto_accept_records_autopilot`, over tiers 1 and 2 (R7)
  - `test_auto_accept_refuses_with_the_mode_off` (R8)
  - `test_auto_accept_refuses_a_score_of_three_or_none` (R9)
  - `test_auto_accept_refuses_a_protected_file` (R10)
  - `test_auto_accept_refuses_files_it_cannot_read` (R11)
  - `test_auto_accept_at_tier_one_needs_the_review` (R12)
  - `test_auto_accept_refuses_an_accepted_design` (R13)
  - `test_auto_accept_refuses_a_legacy_document` (R13)
  - `test_a_refused_auto_accept_changes_nothing_and_gives_every_reason` (R14)
  - `test_the_author_accepts_with_the_mode_on` (R12, R15); passes before the code
  - `test_accepting_again_removes_by_autopilot` (R15)
  - `test_a_risky_automatic_acceptance_goes_to_the_author` (R17)
  - added by the code review: `test_auto_accept_refuses_a_protected_file_in_disguise` (R10), `test_auto_accept_refuses_an_upward_path_anywhere` (R10), `test_auto_accept_refuses_unclear_paths` (R11), `test_mentions_finds_a_path_anywhere` (R10), `test_auto_accept_refuses_what_only_hidden_text_satisfies` (R11), `test_lowering_or_filling_in_a_score_is_the_authors` and `test_recording_a_three_needs_no_lower` (R4), `test_a_failed_acceptance_commit_puts_the_status_back` `test_a_refused_commit_message_leaves_nothing_staged` and `test_an_interrupt_after_the_commit_keeps_the_acceptance` (R18)

### Batch 3: the skills and the docs

- **Mark:** red-first
- **Files:** `skills/triage/SKILL.md`, `skills/next/SKILL.md`, `skills/design/SKILL.md`, `skills/build/SKILL.md`, `skills/ship/SKILL.md`, `skills/autopilot/SKILL.md`, `templates/design.md`, `templates/agents-block.md`, `agents/reviewer.md`, `docs/design.md`, `README.md`, `CLAUDE.md`, `tests/test_autopilot.py`
- **Tests:** in `tests/test_autopilot.py`
  - `test_each_stage_skill_names_its_autopilot_rules` (R16)
  - `test_the_design_skill_keeps_its_rules_with_the_mode_off` (R16)
  - `test_only_the_author_invokes_the_autopilot_skill` (R16)

## Risk and revert

A revert leaves `autopilot` and `scores` in existing status files. The reverted code ignores them and drops them at the next save. An acceptance with `by: autopilot` stays valid.

## Review

Reviewer: 9 findings (1 blockers, 5 majors, 3 nits), 2026-11-23
