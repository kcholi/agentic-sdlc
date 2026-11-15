# Intent: One grill record per document: split grill.md by stage

Issue #17. As of 2026-11-14.

## Problem

A grill is the stage where fresh-context reviewers test a spec or a plan before it is accepted. Its record is `grill.md` in the ticket's feature folder. The record holds a rounds table (which reviewer ran in which round, and at which stage) and a list of findings numbered G1, G2 and so on. Today a ticket has a single `grill.md`, whatever was grilled.

At tier 3 both the spec and the plan are grilled, so both grills share that one file. At tier 2 only the plan is grilled, so the problem doesn't arise there. Ticket #11, the first tier 3 ticket, showed two problems:

1. **The round counter is shared.** A grill allows three rounds (`MAX_ROUNDS` in `sdlc/grill.py`), and the round number is counted across the whole file. #11's spec grill used rounds 1 to 3, so its plan grill started at round 4. That is already past the limit, and its first round needed `--extra`.
2. **You can't see which document a finding is about.** G1 to G38 are one list. A finding's round links it to a stage through the rounds table, but nothing at a glance says whether a finding was about the spec or about the plan.

## Proposed outcome

- Each grilled document has its own record in the feature folder. The spec's grill and the plan's grill are separate files, and each file says which document it grills.
- Each record counts its own rounds. A plan grill starts at round 1 however many rounds the spec grill used, and the three-round limit applies to each grill separately.
- A finished spec grill is closed history. The plan grill never rewrites it.
- Finding ids are unique within a ticket. A `Grill: <id>` commit footer points at exactly one finding, and the commit for a finding can still be found from its id.
- An old single `grill.md`, such as #11's, is still read correctly. Old records aren't migrated.
- The commands, the grill skill, the acceptance check, the session-start line and `docs/design.md` all use the new layout.

## Affected users and systems

- Authors and Claude sessions that run a grill, mostly at tier 3. Tier 2 sees only a new file name.
- The plugin's code: `sdlc/grill.py` (the record's format, round counting and finding ids), `sdlc/accept.py` (the check that a grill is settled before acceptance, and the files it commits), the `grill` commands in `sdlc/cli.py`, and `sdlc/session.py` (the session-start line).
- The plugin's surface: the `grill` and `ship` skills, and `templates/agents-block.md`, which names `grill.md`.
- `status.yaml` already keeps `grill.spec` and `grill.plan` apart. Its round values become per-record.
- Projects that already hold `grill.md` records in their feature folders.

## Constraints

- Existing records keep working. A ticket with an old `grill.md` can still be read, and its acceptance check still passes or fails as it did before.
- Ids must not collide: no two findings in one ticket share an id, so footers stay unambiguous.
- The record stays a plain Markdown file that the `sdlc` command writes. Nobody edits it by hand.
- What reviewers run at each tier and stage (`REVIEWERS`), and the round limit itself, don't change.
- The skills and the template are under `breaking_paths`, so commits that change them are marked breaking.
- Out of scope: migrating #11's record, and any change to how findings are triaged or fixed.

## Open questions

- The id scheme: a prefix per document (`S1`, `P1`) or one counter shared by both files. The spec decides.
- The file names: `grill-spec.md` and `grill-plan.md`, which match the stage names, or `spec-grill.md` and `plan-grill.md`, which sort beside the document they grill. The spec decides.
- How an old `grill.md` is recognised and read next to the new files, for example when the reader falls back to it. The spec decides, once the reader code has been read closely.
