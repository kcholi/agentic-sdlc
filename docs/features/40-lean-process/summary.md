# Summary: Lean the process: one design document, one review pass, tiers 0 to 2

Issue #40. As of 2026-11-19.

## What was built

- **Batch 1, the process (`feat!`).**
  - Stages are now `triage, design, build, review, done`; there are tiers 0 to 2; the only document is `design.md`.
  - `sdlc accept design`:
    - refuses an open `[NEEDS DECISION]` outside code, naming its lines;
    - at T2, refuses a design without a `## Review` section that holds a `Reviewer:` line.
  - `sdlc advance`, `sdlc grill` and `sdlc/grill.py` are removed.
  - The brainstorm and grill skills become one `design` skill.
  - One read-only `reviewer` agent replaces the four grill reviewers.
  - The build skill records departures as `Departure:` lines in commits. The ship skill states the review rule.
  - Old status files load in the new form, and an accepted legacy `plan` counts as the design.
- **Batch 2, the docs and settings (`docs!`).**
  - `docs/design.md`, the README, `CLAUDE.md` and the agents block are rewritten.
  - This repo's tier floors now cover only real risk.
  - The version goes to 0.2.0.
- **Review fixes (two `fix!` commits):**
  - the marker scan handles comments and fences as CommonMark does;
  - a label sync creates the new stage labels when a project made by 0.1.0 lacks them;
  - the build skill re-accepts a changed design after the batch, not in its middle;
  - one rule decides what a ticket owes.

## What changed from the design

- **Protected paths:** the design listed `hooks/**`, `.github/workflows/**`, `sdlc/status.py`, `sdlc/commits.py`, `sdlc/githooks.py` and `sdlc/gate.py`. The code review asked for every module the gate depends on, so `sdlc/bypass.py`, `sdlc/lookup.py`, `sdlc/paths.py`, `sdlc/config.py` and `sdlc/yamlish.py` are added.
- **`githooks/`:** the empty, untracked `githooks/` folder is left alone. Only the setting that pointed at it changed.
- **How this ticket ran:**
  - Batch 1 was committed by hand under `/sdlc:bypass`, as the design's last section says.
  - The red tests were run and seen to fail before the code (101 failing).
  - The acceptance was recorded with the new `sdlc accept design` right after batch 1.

## Flags

- **Breaking:** the status format, the stages, the CLI (`advance` and `grill` are removed) and tier 3 all change. Installed copies update with 0.2.0. Old tickets load in the new form.
- **Bypass:** "we are redesigning the whole flow", recorded at stage `intent`.
- **After the merge, by hand:** delete the GitHub labels `tier:3`, `stage:intent`, `stage:spec`, `stage:grill-spec`, `stage:plan` and `stage:grill-plan`, then run `sdlc labels ensure`.
- **Review findings declined:** none.
  - The first `/code-review high` found 8. Seven were fixed. For the rubric finding, the skill text was clarified rather than the code changed.
  - `/security-review` found nothing that met its bar.
  - The re-review of the fixes found 7, none a blocker, and all were fixed. No further round was run.

## Evidence

```
$ uv run ruff check
All checks passed!
$ uv run ruff format --check
81 files already formatted
$ uv run pytest -q
507 passed
```
