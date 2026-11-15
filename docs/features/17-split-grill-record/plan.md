# Plan: One grill record per document: split grill.md by stage

Issue #17. As of 2026-11-15. Builds [spec.md](spec.md).

## What was found

- `sdlc/grill.py` names the record once, in `FILE = "grill.md"`, and uses it only in `load(folder)` and `save(folder, doc)`. The format code (`loads`, `dumps`) takes text and doesn't know the file name.
- Ids are made in `grill.add`: a top-level id is `f"G{1 + max(tops)}"`, where `tops = [int(b.id[1:]) …]`. That already works for any one-letter prefix. The reader's `BRANCH` pattern is `^### (G\d+(?:\.\d+)*) (.+)$`, so it accepts `G` only.
- Rounds are counted per `Doc` (`Doc.round` is the highest round in its own table), so a separate file per stage gets its own count with no change to the counting code.
- Callers of the file name: `sdlc/cli.py` `cmd_grill` (`folder / grill.FILE`, `grill.load`, `grill.save`, and `grill.FILE` in `apply`'s commit), and `sdlc/accept.py` `accept` (`grill.load(folder)` in the settled-grill check, and the literal `"grill.md"` in its commit list). `accept._commit` skips names that don't exist, so listing a record that isn't there is safe.
- `grill.sync` already writes under `data["grill"][<spec|plan>]` from the stage, so R14 holds once each stage has its own `Doc`.
- `sdlc/session.py` reads `status.yaml` only: no change, as the spec says.
- `grill.fix_commit` is used only by a test. It keeps its repo-wide search (out of scope).
- Tests touched: `tests/test_grill.py` (command tests that expect `G1` and `grill.md`, and `grill.load(feature)` with no stage) and `tests/test_accept.py` (`put` calls `grill.save(folder, doc)`). The pure unit tests build `grill.Doc(title=…)` and expect `G` ids. They keep passing because a `Doc`'s prefix defaults to `G`.
- `CLAUDE.md` is this repo's copy of `templates/agents-block.md`. Both carry the same line about `grill.md`.

## Batches

### Batch 1: one record per grill stage

- **Mark:** red-first
- **Files:**
  - `sdlc/grill.py`:
    - `LEGACY = "grill.md"` replaces `FILE`.
    - `PREFIXES = {"grill-spec.md": "S", "grill-plan.md": "P", LEGACY: "G"}`.
    - `BRANCH` accepts `[GSP]` as the first letter.
    - `Doc` gets two fields with defaults: `prefix: str = "G"` and `grills: str = ""`.
    - New functions `record_path`, `grills_line` and `new`.
    - `loads` takes the prefix and keeps the `Grills …` line, `dumps` writes that line back, and `load`/`save` take the stage.
    - `add` uses `doc.prefix`.
  - `sdlc/cli.py` `cmd_grill`: uses `grill.record_path` and `grill.new`, passes the stage to `load` and `save`, and `apply` commits the record by its own name.
  - `sdlc/accept.py` `accept`: the settled-grill check loads the record of `grill_stage(tier, artifact)`. The commit list names the current stage's record in place of `"grill.md"`.
  - `tests/test_grill.py`: new tests below, plus updates to existing command tests (`G1` becomes `S1` or `P1`, `grill.md` becomes the stage's file, and `grill.load(feature)` becomes `grill.load(feature, "<stage>")`).
  - `tests/test_accept.py`: at a grill stage, `put` builds its record with `grill.new(folder, data)` in place of `grill.Doc(title="build mode")`, so the record has the stage's prefix and Grills line, and saves it with `grill.save(folder, doc, stage)`. Plus the new tests below.
- **Tests** (all new, in `tests/test_grill.py` unless named otherwise):
  - `test_the_spec_grill_writes_only_its_own_record` proves R1: T3 at `grill-spec`, run `grill round` and `grill add`. `grill-spec.md` exists and `grill-plan.md` and `grill.md` don't.
  - `test_the_plan_grill_never_touches_the_spec_record` proves R2: T3 at `grill-plan`, with a committed `grill-spec.md` from an earlier spec grill. Run a round and a finding. `grill-plan.md` exists and `git status --porcelain` shows no change to `grill-spec.md`.
  - `test_a_legacy_record_is_used_at_both_stages_spec` and `_plan` prove R3 and R7, one case each. Like the other legacy tests (`test_apply_commits_a_legacy_record`, `test_legacy_record_wins_over_a_new_one`), they pass before the change: they guard today's behaviour, and are committed with the red tests but not run as red:
    - At T3 `grill-spec`, with a committed `grill.md` holding one settled round and a finding `G1`: `grill round` and `grill add` give `G2`, `grill.md` changed, and neither new file exists.
    - At T3 `grill-plan`, with a committed `grill.md` holding three finished spec rounds (every reviewer row `ran`) and a finding `G1`: `grill round` without `--extra` is refused, and its stderr contains `three rounds have run` (the old shared count). With `--extra`, `grill add` gives `G2`, `grill.md` changed, and neither new file exists.
  - `test_a_plan_grill_counts_its_own_rounds` proves R4 and R5: a `grill-spec.md` with rounds 1 to 3. At `grill-plan`, `grill round` prints `round 1 of grill-plan`, and `grill.load(feature, "grill-plan").round == 1`. After three settled plan rounds, a fourth is refused without `--extra`.
  - `test_ids_carry_the_records_prefix` proves R6 and R8: a `Doc` from `grill.new` for `grill-spec` gives `S1`, `S2` and child `S1.1`, and one for `grill-plan` gives `P1` and `P1.1`.
  - `test_the_reader_takes_every_prefix` proves R9: `loads` of a text holding `### S1`, `### P2`, `### G3` and `### G3.1` (parent `G3`), each with a valid status and severity, returns those four ids. A `### X1` heading after `### G3.1`, with `- status: rejected` and `- severity: nit` under it, is not read as a branch, and `G3.1` keeps its own status and severity.
  - `test_a_new_record_says_what_it_grills` proves R10, parametrised over (3, `grill-spec`, `Grills spec.md.`), (3, `grill-plan`, `Grills plan.md.`) and (2, `grill-plan`, `Grills plan.md and spec.md together.`). After `grill round`, the record's first line is `# Grill: build-mode` and its third line is the expected text. `grill.loads(grill.dumps(doc), prefix=doc.prefix) == doc` keeps the line.
  - `tests/test_accept.py::test_accepting_checks_the_stages_own_record` proves R11 and R12, parametrised over (3, `grill-spec`, `spec`, `grill-spec.md`), (3, `grill-plan`, `plan`, `grill-plan.md`) and (2, `grill-plan`, `plan`, `grill-plan.md`):
    These steps run in order in one folder:
    1. After `put`, write the artifact and add an open major to the stage's record with `grill.add` and `grill.save`. Accept is refused, naming that major's id (`S1` or `P1`).
    2. Resolve that major with `grill.resolve` and save the record, which leaves it changed and uncommitted. Then write the *other* record (`grill-plan.md` at `grill-spec`, `grill-spec.md` at `grill-plan`) with an open major in it.
    3. Accept succeeds. `git show --name-only HEAD` lists the stage's record and not the other record.
  - `tests/test_accept.py::test_accepting_against_a_legacy_record` proves R11 and R12 for a legacy record, parametrised over (3, `grill-spec`, `spec`) and (3, `grill-plan`, `plan`). After `put`, delete the stage's new record, then commit a `grill.md` holding a finished round and an open `G1` major. Accept is refused naming `G1`. Once `G1` is resolved (the record changed and uncommitted), accept succeeds, the commit holds `grill.md`, and neither `grill-spec.md` nor `grill-plan.md` exists afterwards.
  - `test_apply_commits_a_legacy_record` proves R13 for a legacy record: T3 at `grill-plan`, with a committed `grill.md` and a committed `plan.md`. After `grill round`, `grill add` (giving `G1`), a plan edit and `grill apply G1`, the commit holds `plan.md`, `grill.md` and `status.yaml`, `git status --porcelain` is empty, and `grill-plan.md` doesn't exist.
  - `tests/test_accept.py::test_accept_with_no_record_names_the_expected_file` proves the spec's "No record yet" case: after `put(feature, 3, "grill-spec", accepted=["intent"])`, write `spec.md` and delete `grill-spec.md`, so the folder has no record. `sdlc accept spec` exits 1, and its stderr contains `grill-spec.md` and `the grill hasn't run`.
  - `test_legacy_record_wins_over_a_new_one` proves the spec's "Both `grill.md` and a new record exist" case: T2 at `grill-plan`, with a committed `grill.md` and a committed `grill-plan.md`. After `grill round` and `grill add`, `git status --porcelain` shows `grill.md` changed and `grill-plan.md` unchanged.
  - `test_a_broken_record_is_named_in_the_error` proves the spec's "Malformed record" case: T2 at `grill-plan`, with a `grill-plan.md` whose rounds table has a bad row. `sdlc grill next` exits 1, and its stderr contains `grill-plan.md: line`.
  - `test_apply_commits_the_stages_record` proves R13: T3 at `grill-plan`, apply `P1` after a plan edit. The commit's files are `plan.md`, `grill-plan.md` and `status.yaml`, and the footer is `Grill: P1`.
  - `test_status_takes_each_stages_own_round` proves R14: a `grill-spec.md` with three rounds and `status.yaml` `grill.spec.round == 3`. One plan round creates `grill-plan.md` and gives `grill.plan.round == 1`, and `grill.spec` is unchanged.
  - The existing `test_acceptance_waits_for_the_grill`, `test_the_next_command_says_where_to_resume`, `test_a_fix_commit_carries_the_branch_in_a_footer`, `test_applying_with_nothing_changed_is_refused` (its `grill apply G1` becomes `grill apply S1`) and `test_the_duplicate_command` are updated to expect `S`/`P` ids and the stage's file, and go on proving what they proved.
- **Steps:**
  1. Write the new tests and update the existing ones, then run `uv run pytest -q tests/test_grill.py tests/test_accept.py` and see the new ones fail.
  2. In `sdlc/grill.py`:
     - `record_path(folder: Path, stage: str) -> Path` returns `folder / LEGACY` if that file exists, else `folder / f"grill-{stage.removeprefix('grill-')}.md"`.
     - `grills_line(tier: int, stage: str) -> str` returns `"Grills spec.md."` for `grill-spec`, `"Grills plan.md."` for `grill-plan` at tier 3, and `"Grills plan.md and spec.md together."` for `grill-plan` at tier 2.
     - `new(folder: Path, data: dict) -> Doc` returns `Doc(title=data["slug"], prefix=PREFIXES[record_path(folder, data["stage"]).name], grills=grills_line(data["tier"], data["stage"]))`.
  3. `loads(text, prefix="G")` sets `doc.prefix`. A line that starts with `Grills ` before the first `## ` heading is kept, whole, in `doc.grills`. In the Branches section, a `### ` line that doesn't match `BRANCH` sets `current = None`, so the field lines under it attach to no branch.
  4. When `doc.grills` is not empty, `dumps` starts the file with these lines: `# Grill: <title>`, a blank line, `doc.grills`, a blank line, then `## Rounds`. A legacy record (empty `grills`) is written exactly as today.
  5. `load(folder, stage)` reads `record_path(folder, stage)` with `prefix=PREFIXES[path.name]`. When the file is missing, it raises `GrillError` naming that file: `there is no grill-plan.md in 34-build-mode/: the grill hasn't run`. A `GrillError` raised by `loads` is raised again with the file's name in front: `grill-plan.md: line 12: not a row of the rounds table`. `save(folder, doc, stage)` writes to the same path.
  6. In `add`, the new top-level id is `f"{doc.prefix}{n}"`.
  7. In `cmd_grill`:
     - `path = grill.record_path(folder, data["stage"])`.
     - `doc = grill.load(folder, data["stage"]) if path.is_file() else grill.new(folder, data)`.
     - Every `grill.save(folder, doc)` becomes `grill.save(folder, doc, data["stage"])`.
     - In `apply`, `grill.FILE` becomes `path.name`.
  8. In `accept.accept`:
     - The check calls `grill.load(folder, grill_stage(tier, artifact))`.
     - Before `set_stage`, compute `record = grill.record_path(folder, data["stage"]).name if data["stage"].startswith("grill-") else None`.
     - The commit list is `[f"{artifact}.md", status.FILE] + ([record] if record else [])`.
  9. Update two strings:
     - The `id` help text of the `grill` command in `sdlc/cli.py` becomes `"a branch id such as P3.1, or a reviewer's name"`.
     - The module docstring of `sdlc/grill.py` begins: "The grill records (`grill-spec.md`, `grill-plan.md`, or a legacy `grill.md`): each a tree of findings and a table of who reviewed."
  10. Run the gate.
  11. Commit as `feat(grill): one record per grilled document`. It carries no breaking marker: it touches no path under `breaking_paths`, and the breaking change is announced in batch 2's commit, together with the skills that describe it.

### Batch 2: say so in the docs and skills

- **Mark:** none. This batch changes prose only, which no test reads. The existing `tests/test_templates.py` checks that the skills still name only real commands.
- **Files:**
  - `skills/grill/SKILL.md`:
    - In the frontmatter description (line 3), "records every finding in grill.md" becomes "records every finding in the stage's grill record".
    - The intro paragraph on line 10 becomes: "Everything is recorded in the stage's grill record in the ticket's folder, through the `sdlc grill` command: `grill-spec.md` at `grill-spec`, with findings `S1`, `S2`…, and `grill-plan.md` at `grill-plan`, with findings `P1`, `P2`…. A ticket that already has an old `grill.md` keeps using it, with `G` ids. Never write a grill record or `status.yaml` by hand. Because the record is complete, this skill can stop at any point and resume later."
  - `skills/ship/SKILL.md` line 24: "each deferred branch in `grill.md`" becomes "each deferred branch in the grill records (`grill-spec.md`, `grill-plan.md`, or an old `grill.md`)".
  - `templates/agents-block.md` and `CLAUDE.md`: "`status.yaml` and `grill.md`" becomes "`status.yaml` and the grill records (`grill-*.md`)".
  - `REVIEW.md`: "`status.yaml` or `grill.md` state" becomes "`status.yaml` or grill-record state".
  - `docs/design.md`:
    - The folder listing (line 70) shows `grill-spec.md  T3` and `grill-plan.md  T2, T3`.
    - The example branch (lines 195–206) uses `P3` and `P3.1`, and its footer reads `Grill: P3.1`.
    - The footer table row (line 102) reads `Grill: P3.1`.
    - The other mentions on lines 18, 174, 209, 211, 327, 399, 400 and 417 say "the grill record".
    - One new paragraph after line 211 covers four things: one record per grilled document, rounds counted per record, the `S`/`P`/`G` prefixes, and that an old `grill.md` is still used where it exists.
- **Tests:** none new. This batch proves R15, checked in review by reading the diff.
- **Steps:**
  1. Make the edits above.
  2. Run the gate.
  3. Commit as `docs!: one grill record per grilled document`, with a `BREAKING CHANGE:` footer saying that new tickets write `grill-spec.md` and `grill-plan.md` with `S`/`P` ids, and that an existing `grill.md` is still used. The skills and the template are under `breaking_paths`.

## The gate

From `.claude/sdlc.yaml`: `uv run ruff check`, then `uv run pytest -q`. Nothing is added.

## Decisions

- **The `Grills …` line is kept on load** (`Doc.grills`), so a record written back is unchanged. The alternative was to rebuild it from the tier on every save, which means `dumps` would need the tier.
- **A record's prefix comes from its file name and is never stored in the file.** `load` passes it to `loads`, and a round trip in a test passes it too: `loads(dumps(doc), prefix=doc.prefix)`. `Doc.prefix` stays an ordinary field, compared like the others. The alternative was to write the prefix into the file, which would be a second source of truth beside the name.
- **`accept` commits the current stage's record only.** The alternative was to list all three record names, which `_commit` would skip when missing, but that could sweep a stray change into an acceptance commit. At tier 2, re-accepting the spec during `grill-plan` commits `grill-plan.md`, as it committed `grill.md` before.
- **`FILE` is renamed to `LEGACY`,** so that a missed caller fails loudly instead of quietly using the old file. The alternative was to keep `FILE` as an alias.
- **The numbering of a new top-level id takes the highest number of any prefix in the record.** It only matters for a hand-mixed record, which R9 allows the reader to load.
