# Spec: One grill record per document: split grill.md by stage

Issue #17. As of 2026-11-14. Answers [intent.md](intent.md).

## Summary

Each grill stage gets its own record file in the feature folder: `grill-spec.md` for the `grill-spec` stage and `grill-plan.md` for the `grill-plan` stage. Each file counts its own rounds, and its finding ids carry a prefix for the document grilled: `S1`, `S2`… in `grill-spec.md` and `P1`, `P2`… in `grill-plan.md`. A folder that already has the old single `grill.md` keeps using it, unchanged, for every grill on that ticket.

## Approach

**Terms.** A *record* is the Markdown file in which `sdlc grill` keeps one grill: a rounds table and a list of findings. A *finding* is called a *branch* in the code (`grill.Branch`); its id is a top-level id such as `P3`, or a child id such as `P3.1`. The *legacy record* is the old single `grill.md`.

**Which file a stage uses.** One function in `sdlc/grill.py`, `record_path(folder, stage)`, decides:

1. If `grill.md` exists in the folder, it is the record for both stages (legacy).
2. Otherwise the record is `grill-<document>.md`, where the document is the stage without its `grill-` prefix: `grill-spec` → `grill-spec.md`, `grill-plan` → `grill-plan.md`.

Every caller that today uses `grill.FILE` (`load`, `save`, `cmd_grill`, `grill apply`'s commit, `accept`'s commit and its settled-grill check) goes through this function, with the stage in hand. `accept` already knows the stage at which an artifact is grilled (`grill_stage`).

A legacy ticket keeps its whole history in one place and behaves exactly as today, including the shared round counter. Splitting a half-finished legacy record was set aside: rows and findings would have to be divided by round, which is the guesswork this change is meant to remove.

**Ids.** The prefix comes from the record: `S` for `grill-spec.md`, `P` for `grill-plan.md`, `G` for the legacy record. A new top-level finding gets the prefix and one more than the highest top-level number in that record. Child ids work as now (`P3.1`, `P3.2`). Because each file has its own letter, no two findings in one ticket share an id, and a `Grill: P3` footer names exactly one finding. Using one counter across both files was set aside, because an id would then not say which document it is about.

**Rounds.** Each record counts its own rounds, as the code already does per file. A plan grill therefore starts at round 1, and the three-round limit (`MAX_ROUNDS`) applies to each record separately. The rounds table keeps its Stage column, so the format of the table doesn't change.

**What the file says it grills.** A new record's first lines are its title, `# Grill: <slug>`, then a line naming what is grilled: `Grills spec.md.` for the spec grill, `Grills plan.md.` for the plan grill at tier 3, and `Grills plan.md and spec.md together.` at tier 2, where the plan grill covers the spec too. The reader ignores this line; it is for people.

**A closed spec grill.** Once the spec is accepted, nothing writes to `grill-spec.md`: every command at `grill-plan` reads and writes `grill-plan.md`.

**What doesn't change.** The reviewers per tier and stage (`REVIEWERS`), the round limit, the statuses, severities and stances, and the `status.yaml` shape: `grill.spec` and `grill.plan` already have their own entries, and their `round` value now comes from their own record. The session-start line reads `status.yaml` only, so it needs no change.

**Docs and skills.** `docs/design.md`, the `grill` and `ship` skills, `templates/agents-block.md`, `CLAUDE.md` and `REVIEW.md` name the records as `grill-spec.md` and `grill-plan.md` (or "the grill records"), and the ids as `S`/`P`. The skills and the template are under `breaking_paths`, so the commits that change them are marked breaking.

## Requirements

- **R1.** At stage `grill-spec`, in a folder with no `grill.md`, `sdlc grill` reads and writes `grill-spec.md` only.
- **R2.** At stage `grill-plan`, in a folder with no `grill.md`, `sdlc grill` reads and writes `grill-plan.md` only. It never changes `grill-spec.md`.
- **R3.** In a folder that has `grill.md`, `sdlc grill` reads and writes `grill.md` at both stages and creates neither `grill-spec.md` nor `grill-plan.md`.
- **R4.** The first round in `grill-plan.md` is round 1, whatever number of rounds `grill-spec.md` holds.
- **R5.** `sdlc grill round` refuses a fourth round without `--extra` by counting the rounds in the stage's own record only.
- **R6.** A new top-level finding in `grill-spec.md` gets the id `S<n>`, and in `grill-plan.md` the id `P<n>`, with `n` one more than the highest top-level number in that record (1 for the first).
- **R7.** A new top-level finding in the legacy `grill.md` gets the id `G<n>`, as today.
- **R8.** A child finding takes its parent's id plus `.<n>` (for example `P3.1`), in every record.
- **R9.** The reader accepts ids with the prefixes `S`, `P` and `G` in any record, so a legacy record and a new one both load.
- **R10.** A new record starts with `# Grill: <slug>`, then a line saying what it grills: `Grills spec.md.`, `Grills plan.md.` at tier 3, or `Grills plan.md and spec.md together.` at tier 2.
- **R11.** The first `sdlc accept spec` at tier 3 checks that the grill is settled in `grill-spec.md`, or in `grill.md` when that exists, and commits that record. A re-acceptance of a changed spec doesn't check a grill, and commits the record of the stage the ticket is at (none outside a grill stage).
- **R12.** The first `sdlc accept plan` at tier 2 or 3 checks that the grill is settled in `grill-plan.md`, or in `grill.md` when that exists, and commits that record. A re-acceptance follows the same rule as in R11.
- **R13.** `sdlc grill apply <id>` commits the document change together with the stage's record and `status.yaml`, with the footer `Grill: <id>`.
- **R14.** `sdlc grill` writes the stage's own counts into `status.yaml` under `grill.spec` or `grill.plan`, with `round` taken from that stage's record.
- **R15.** `docs/design.md`, the `grill` and `ship` skills, `templates/agents-block.md`, `CLAUDE.md` and `REVIEW.md` no longer name `grill.md` as the only record. They name the per-stage records, the `S`/`P` ids, and say that a legacy `grill.md` is still used where it exists.

## Failure handling

- **No record yet.** At the start of a grill the stage's file doesn't exist; `sdlc grill` starts a new one, as it does today for `grill.md`. `sdlc accept` with no record refuses with "the grill hasn't run", naming the expected file.
- **Malformed record.** A file the reader can't parse raises `GrillError`, and the message starts with the file's name, for example `grill-plan.md: line 12: not a row of the rounds table`. Today's message gives no file name. Nothing falls back to another file.
- **Both `grill.md` and a new record exist** (for example a hand-made file): `grill.md` wins, by R3. The other file is left alone, not read and not deleted.
- **A stage that has no grill** at the ticket's tier: refused as today by `stage_reviewers`.

## Testing

All in `tests/test_grill.py` and `tests/test_accept.py`, with temporary feature folders as the existing tests do:

- R1–R3: run the grill commands at each stage, with and without a `grill.md`, and check which files exist and changed.
- R4, R5: a `grill-spec.md` with three rounds, then a plan round starts at 1 and is allowed without `--extra`; a fourth plan round is refused.
- R6–R9: `add` in each record type, and a load of records holding `S`, `P` and `G` ids.
- R10: the text of a new record at each stage and tier.
- R11, R12: accept with an open blocker in the stage's record is refused, and accept with a settled record commits it; the same against a legacy `grill.md`.
- R13: `grill apply` in a git repo, then check the files in the commit and its footer.
- R14: `status.yaml` after a round in each record.
- R15 is checked by reading the diff in review; there is no automated test for prose.

## Out of scope

- Converting #11's `grill.md`, or any legacy record.
- `fix_commit` searching the whole repo history for `Grill: <id>`: ids from different tickets already collide there, and this change only makes ids unique within a ticket.
- Any change to reviewers, severities, stances or how findings are worked through.
