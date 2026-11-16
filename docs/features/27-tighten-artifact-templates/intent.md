# Intent: Tighten the intent, spec and plan templates, and refuse acceptance with an open decision

Issue #27. As of 2026-11-16.

## Problem

Each ticket's intent, spec and plan are written from the templates in `templates/` (`intent.md`, `spec.md`, `plan.md`), by the `brainstorm` skill. An agent later builds from the spec and the plan, and reads them literally. Ticket #17, the second ticket to go through the full chain, and a comparison with a set of reference templates for the AI-native SDLC playbook showed gaps in these templates:

1. **Out-of-scope items have no place in the intent.** They end up inside Constraints, mixed with what must hold.
2. **The spec's Out of scope section has no guidance,** and nothing asks what must not change.
3. **Rejected alternatives are scattered through the spec's Approach,** so a later document or a grill finding can't cite one.
4. **Exact signatures and formats first appear in the plan,** after the spec is already accepted. The author accepts a spec without seeing the interfaces it changes.
5. **A tier 1 plan has two free sentences of context.** Its tests have no stated behaviour to prove.
6. **A departure from the plan during the build has no visible place in the plan.** The plan reads as if it was built as written.
7. **An unsettled question can pass acceptance.** The intent, a tier 1 plan and a tier 2 spec are accepted with no grill before them. Only the skill's advisory self-check looks for gaps, and nothing stops a document that still says "to be decided".
8. **No writing standard is stated** for the documents that an agent executes literally, so sentences can be long, passive, or name one thing two ways.

Every new ticket copies the templates, so each ticket written before the change carries the old shape.

## Proposed outcome

- **Intent:** a `Non-goals` section, apart from Constraints. Its guidance asks for numbers in constraints, and says that an intent longer than one screen means the issue should be split.
- **Spec:**
  - guidance for `Out of scope`: what is not built, and what must not change;
  - a numbered `Decisions` section, where each decision names the alternative it rejected;
  - an optional `Contracts` section that gives the exact form of each changed interface: signatures, file formats, command output;
  - requirements in "When X, the system shall Y" form, with their error cases, and an example wherever a requirement could be read two ways.
- **Plan:**
  - a short structured context at tier 1, in place of the two free sentences. For a bug: what was observed, what was expected, and the confirmed root cause. For a small change: the change, why, and one acceptance criterion;
  - a `Departures` log: one line per departure from the plan, added during the build in the same commit that makes the departure.
- **An open-decision marker, `[NEEDS DECISION]`,** that any of the three documents may hold while it is a draft. `sdlc accept` refuses a document that still holds it, and names the lines. A question left on purpose for a later document is written as deferred, without the marker.
- **A writing standard per document.** The plan, and the spec's Requirements, Contracts and Failure handling, follow the ASD-STE100 writing rules: short sentences, active voice, one instruction or behaviour per sentence, one name for each thing. The spec's Approach and Decisions follow looser descriptive rules. The intent is exempt.
- **The skills match:** `brainstorm` states the writing rules for each document and how to use the marker; `build` logs each departure in the plan; `ship` lists the departures in the summary.
- **The design matches:** `docs/design.md` describes the new sections. The template tests pin them, and a test proves the marker check.

## Affected users and systems

- **Authors and Claude sessions** that write an intent, a spec or a plan, at tiers 1 to 3. Tier 0 writes no documents and sees no change.
- **The builder,** human or agent, who reads the plan and the spec, and logs departures.
- **Reviewers and grill agents,** who can now cite a decision by number and read the contracts before the plan.
- **Every project that runs the plugin:** this repo, brick-set-generator, `familycfo` and `splitproof`. Each picks up the new templates and the marker check on its next plugin update.
- **The plugin's surface:** `templates/intent.md`, `templates/spec.md`, `templates/plan.md`, and the `brainstorm`, `build` and `ship` skills.
- **The plugin's code:** `sdlc/accept.py`, which gains the marker check.
- **Tests and docs:** `tests/test_accept.py`, `tests/test_templates.py` (it pins the intent's five headings today), and `docs/design.md` (it says the intent has "the playbook's five sections").

## Constraints

- **Old documents stay as they are.** Intents, specs and plans written in the old shape, accepted or not, in this repo or another project, stay valid. Nothing checks them against the new sections, and nothing migrates them. A ticket in flight writes its next document from the new template. The marker check applies only at a future `sdlc accept`.
- **Acceptance works as before,** except for the marker check, and one guard added by the spec's grill: a later acceptance waits until the batch in progress has its green commit. The content hash, the `Accepted:` footer, and the grill check before acceptance don't change.
- **The STE dictionary is not adopted,** and no document claims STE compliance. Only the writing rules listed above apply.
- **The templates and skills are under `breaking_paths`,** so the commits that change them are marked breaking.
- **The documents stay short.** A new section has a one- or two-line comment as guidance, not a page of rules.
- **Out of scope** (this template has no Non-goals section yet): the reference templates' metadata tables, gate sections, Part A / Part B split, iDesign sections (volatilities, decomposition, call chains, layer invariants), verification map table, escalation checklist and parallel groups; a grill reviewer that checks the writing rules; changes to the grill records, the summary template beyond the departures, or the PR template.

## Open questions

- **How the marker check tells the marker apart from a mention of it.** This ticket's own spec and the `brainstorm` skill must name `[NEEDS DECISION]` without being refused, for example by ignoring it inside a code span. The spec decides.
- **Whether `sdlc advance` also refuses a draft that holds the marker,** or only `sdlc accept` does. At tier 3 a spec goes to its grill through `sdlc advance`, and is accepted after the grill. The spec decides.
- **Where the ADR for this ticket goes.** A tier 3 spec names an ADR, and this repo has no ADR folder yet (issue #15). The spec decides, with the author.
- **How the build skill shows a departure that changes a requirement,** not only a step. The spec decides whether the log is enough or the spec must change too.
