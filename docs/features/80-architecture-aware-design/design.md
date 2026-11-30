# Check designs against a project's recorded architecture

Issue #80, tier 2.

## Why and what

[#80](https://github.com/kcholi/agentic-sdlc/issues/80). A ticket's `design.md` is written without the system's decomposition in view, so neither its author nor the reviewer can tell whether a change lands in the right component, adds a call the layering forbids, or edits a component where it should extend it. This adds one optional setting, `architecture:`, that names the project's architecture document. When it is set, the design skill reads it, a tier 2 design says where the change lands, and the reviewer checks the design against it, open-closed included, at the seams the document names.

The document's content is the project's. The plugin asks only that it name the components, the volatility each one encapsulates, and the rules for which may call which. IDesign's Managers, Engines, ResourceAccess and Utilities are the example the plugin gives, not a requirement.

Non-goals:

- No new section, and no new check, at tier 1. That includes a tier 1 design reviewed in autopilot: its brief doesn't name the architecture document.
- Nothing from IDesign's project design: critical path, staffing, estimation.
- No new tier rule kind in `tier_rules` or `sdlc tier` (D3).
- `sdlc accept` doesn't check for the note (D2).
- This repo doesn't set `architecture:` for itself.
- Without the setting, nothing changes: the design skill, the reviewer and triage behave as they do today.

## Design

**The setting.** `.claude/sdlc.yaml` gains one top-level key:

```yaml
# A document that records the project's components, the volatility each encapsulates, and the
# rules for which may call which. Designs at tier 2 are checked against it. Empty: none.
# Needs sdlc 0.7.0 or later everywhere: run `sdlc hooks install` (and `sdlc ci-workflow`) first.
architecture:
```

- In `sdlc/config.py`, `DEFAULTS["architecture"] = None`. It is not in `LISTS` or `NESTED`.
- `_validate` accepts `None`, or non-blank text that is a relative path with no `..` part. Anything else, including `''` and blank text, raises `ConfigError` with the message `` `architecture` must be a path inside the repo ``. An empty value (`architecture:` with nothing after it) reads as `None`, as `yamlish` already does.
- `config.load` doesn't check that the file exists. Every hook loads the config, and a missing document must not stop an edit or a commit. The design skill checks instead (R6).
- `templates/sdlc.yaml` gets the key with its comment, empty, after `models: {}`, so it still loads as `DEFAULTS`.

**The version.** A new settings key bumps the plugin's version in its PR ([docs/design.md](../../design.md), Releases). The hook config and the CI ticket check pin sdlc at `v<version>`, and a pinned sdlc older than this change refuses the key. So `.claude-plugin/plugin.json` and `sdlc/__init__.py` go from 0.6.0 to 0.7.0, and the tests that pin `v0.6.0` move with them. After the merge, the author pushes the tag `v0.7.0`.

**The design skill** (`skills/design/SKILL.md`):

- Section 2 reads the document named by `architecture`, if set, alongside the project's rules.
- At tier 2, when it is set, the `## Design` section holds a short note, **Where it lands**: the components the ticket changes or adds, the volatility each encapsulates, and each new call between components with the rule that allows it. A component the ticket adds is named as new. When the ticket adds another variant of a volatility the document names, the note says how it extends the component instead of editing it.
- If `architecture` names something that isn't a readable file (missing, or a directory), the skill tells the author in one line and goes on as if the setting were empty. In autopilot this is a line in the hand-over, not a stop.
- At tier 2, when the document is set and readable, section 4's brief gets one more line of its own, `The architecture: <path>`. At tier 1, in autopilot, the brief doesn't have it, so the reviewer makes no architecture check there. The brief still carries only facts and paths.

**The template** (`templates/design.md`). The `## Design` comment adds one sentence: when the project's settings name an architecture document, say where it lands, as above. No heading changes.

**The reviewer** (`agents/reviewer.md`):

- "What you are given" lists the brief's `The architecture:` line, when there is one.
- Question 1, "Does it match the code?", gains a bullet: when the brief has a `The architecture:` line, does each component the design touches exist there, or is it named as new; does every new call between components follow the document's rules; and where the design adds another variant of a volatility the document names, does it extend the component rather than edit it?
- Question 4, "Is anything over-built?", keeps "an abstraction with one user" as over-built, unless it encapsulates a volatility the architecture document names.

**Triage** (`skills/triage/SKILL.md`):

- Section 3 reads the document named by `architecture`, if set, with the settings. If it isn't a readable file, triage says so in one line and scores without it.
- Section 4 gains one sentence after the rubric table: when the project's settings name an architecture document, a ticket that adds a component, or a kind of call between components that the document doesn't have, is a decision about the architecture, and scores 3 for newness.

**Init** (`skills/init/SKILL.md`):

- Step 2 looks for a document that records the components and the rules for calls between them.
- Step 3 gets question 8, asked only if one was found: whether to name it as `architecture`. The question says that a project which sets the key needs the updated plugin everywhere, because an older plugin refuses the key.
- Step 4 writes question 8's answer to `architecture`, along with the answers to questions 2 to 4.
- The line "Don't ask about anything else" stays true: question 8 is listed.
- A refresh skips step 3 and doesn't ask question 8. A project that already uses the plugin sets the key by hand, from the template's comment, after the steps in Risk and revert.

**The plugin's design** (`docs/design.md`). Short additions under Skills (design), Design review (the reviewer's architecture check), Tiers (the newness rule), and Per-project settings (the key in the example). IDesign is credited as the source of the idea.

**How it fails:**

- The key holds a number, a list, an absolute path or a `..` part: every `sdlc` command stops with the `ConfigError` above, as for any other bad setting.
- The file is missing, or is a directory: the design skill and triage say so and go on without it (R6, R9). The hooks don't notice.
- An older plugin reads a project that sets the key: it refuses the unknown key by name, as it does today for any new key. That includes the git hooks and CI, which run sdlc at the pinned `rev`. See The version, and Risk and revert.
- The document is vague or out of date: the reviewer reports what it can't match as findings, and the author decides. The plugin doesn't judge the document.

## Decisions

- D1. A path to a document the project writes, over components and rules held in `sdlc.yaml`, because the settings file keeps a one-line-per-value form, and a decomposition needs prose that both the skill and the reviewer can read.
- D2. The note is checked by the reviewer, over a check in `sdlc accept`, because the note is only asked for at tier 2, where the reviewer always runs and its brief names the document, and a text check in `accept` couldn't tell a real note from a heading.
- D3. A new component or kind of call scores 3 for newness in the triage rubric, over a new `tier_rules` kind with an `sdlc tier` flag, because it is the same kind of judgment as `--needs-adr` and needs no code. A score of 3 also means autopilot can't accept the design, so the author still accepts any change to the architecture.
- D4. The note goes inside `## Design`, over a new heading, because only tier 2 designs in projects with the setting need it, and the template's headings stay the same for everyone else.
- D5. The setting is method-neutral, with IDesign as the example, over requiring IDesign's roles and layering rules, because the plugin is shared by projects that don't use IDesign.

## Behaviour

- **R1.** With no `architecture` key, or an empty one, `config.load` gives `architecture` as `None`.
- **R2.** `architecture: docs/architecture.md` loads as that text.
- **R3.** An `architecture` value that is not text, is blank text (`''`, `'  '`), is an absolute path, or has a `..` part is refused with a `ConfigError` that names `architecture`.
- **R4.** `templates/sdlc.yaml` has the `architecture:` key, empty, with a comment line above it, and still loads as `DEFAULTS`.
- **R5.** The design skill reads the architecture document when it is set and asks for the Where it lands note in a tier 2 design's `## Design` section. Only at tier 2 does the reviewer's brief get the line `The architecture: <path>`.
- **R6.** The design skill says that an architecture setting that isn't a readable file is reported to the author and the design goes on without it, and that in autopilot this is not a stop.
- **R7.** The design template's `## Design` comment asks for the note when the settings name an architecture document. Its headings are unchanged.
- **R8.** The reviewer's question 1 checks the components, the calls between them and open-closed against the architecture document when the brief has a `The architecture:` line. Its question 4 lets an abstraction with one user stand when it encapsulates a volatility the document names.
- **R9.** The triage skill reads the architecture document when it is set, says so and scores without it when it isn't a readable file, and scores newness 3 for a new component, or a new kind of call between components.
- **R10.** The init skill asks question 8, about the architecture document, only when it found a candidate, and writes the answer to `architecture` in step 4. The existing questions keep their numbers, and a refresh doesn't ask question 8.
- **R11.** The plugin's version is 0.7.0 in `.claude-plugin/plugin.json` and `sdlc/__init__.py`, so the hook config and the CI ticket check pin `v0.7.0`.

## Plan

### Batch 1: the setting and the version

- **Mark:** red-first
- **Files:** `sdlc/config.py`, `templates/sdlc.yaml`, `.claude-plugin/plugin.json`, `sdlc/__init__.py`, `tests/test_config_and_lookup.py`, `tests/test_githooks.py`, `tests/test_hooks.py`
- **Tests:**
  - `tests/test_config_and_lookup.py::test_architecture_defaults_to_none` (R1)
  - `tests/test_config_and_lookup.py::test_architecture_is_read_as_a_path` (R2)
  - `tests/test_config_and_lookup.py::test_a_bad_architecture_is_refused` (R3), parametrized over a number, a list, `''`, blank text, an absolute path and a `..` part
  - `tests/test_config_and_lookup.py::test_the_template_has_the_architecture_setting_with_a_comment` (R4); the existing `tests/test_templates.py::test_the_settings_template_reads_as_the_defaults` also covers R4
  - `tests/test_githooks.py::test_rev_and_repo_come_from_the_plugin_manifest` and the `stale` case in `tests/test_hooks.py`, moved to 0.7.0 (R11); the existing `tests/test_skeleton.py::test_plugin_manifest_names_the_plugin` keeps the two versions equal

`templates/**` and `.claude-plugin/**` are in `breaking_paths`, so this batch's commit is marked breaking.

### Batch 2: the skills, the reviewer and the docs

- **Mark:** red-first
- **Files:** `skills/design/SKILL.md`, `templates/design.md`, `agents/reviewer.md`, `skills/triage/SKILL.md`, `skills/init/SKILL.md`, `docs/design.md`, `tests/test_templates.py`, `tests/test_agents.py`
- **Tests:**
  - `tests/test_templates.py::test_the_design_skill_reads_the_architecture_and_asks_where_it_lands` (R5)
  - `tests/test_templates.py::test_the_design_skill_goes_on_without_a_missing_architecture` (R6)
  - `tests/test_templates.py::test_the_design_template_asks_where_it_lands` (R7); the existing `test_the_design_template_has_its_headings_and_no_review` pins the headings
  - `tests/test_agents.py::test_the_reviewer_checks_the_design_against_the_architecture` (R8)
  - `tests/test_templates.py::test_triage_reads_the_architecture_and_scores_a_new_component_as_new` (R9)
  - `tests/test_templates.py::test_init_asks_about_an_architecture_document_only_when_found` (R10), covering the step 4 write and the refresh; the existing `test_init_offers_the_ticket_check_without_overwriting` pins questions 6 and 7

These are shape tests on the text, like the ones that exist for triage and init: each looks for the rule's key phrase. `skills/**`, `agents/**` and `templates/**` are in `breaking_paths`, so this batch's commit is marked breaking.

## Risk and revert

A project that sets `architecture:` makes its `.claude/sdlc.yaml` unreadable to an older plugin, which refuses unknown keys. That includes its own git hooks and CI ticket check while they still pin an older `rev`: every commit, push and PR check would fail.

- **Release:** after the merge, the author pushes the tag `v0.7.0`. Until then, no config can pin it.
- **Adopting the key:** a project first updates the plugin, runs `sdlc hooks install` to move the hook `rev` to `v0.7.0`, and regenerates `.github/workflows/sdlc-ticket.yml` with `sdlc ci-workflow` if it has one. Only then does it set `architecture:`. Init's question 8 and the template's comment say so.
- **Reverting:** a revert of this change makes the key unknown again. Before reverting, or for anyone on an older plugin, remove the key from the project's settings.

## Review

Reviewer: 6 findings (1 blocker, 2 majors, 3 nits), 2026-11-30
