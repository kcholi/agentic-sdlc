# Keep a changelog with upgrade notes for each release

Issue #74, tier 2.

## Why and what

[#74](https://github.com/kcholi/agentic-sdlc/issues/74): breaking commits land often, and the steps a project must take to upgrade are spread over commit bodies and `docs/design.md`. This ticket adds a `CHANGELOG.md` at the repo root, with one section per release from 0.6.0 on, each with an upgrade note. It also sets down who writes the entry and when, and adds a test that fails when a version bump has no entry.

Non-goals:

- No change to the plugin's skills, hooks, commands or settings. `/sdlc:ship` does not write changelog entries, in this repo or in the projects that use the plugin.
- No changelog generated from the commits, and no GitHub Release objects.
- No entries before 0.6.0.
- The plugin's version doesn't change: nothing a project runs is touched.

## Design

**`CHANGELOG.md`**, at the repo root, newest first:

```markdown
# Changelog

What changed in each release of the `sdlc` plugin, and what a project must do to upgrade to it.

## Unreleased

### Changed

- <a change a project sees, with its issue number>

## 0.9.0

### Changed

- `sdlc ship` folds the ticket's bookkeeping commits into one and force-pushes the branch with a lease (#90).

### Upgrade

- Run `sdlc hooks install` in each project.
- ...
```

- A release section's heading is `## <major>.<minor>.<patch>`, the version in `.claude-plugin/plugin.json` that shipped it. The release tag `v<version>` carries the date, so the heading has none: the PR that bumps the version can't know when the tag will be pushed.
- `## Unreleased` is optional, and only above every release section. It holds `### Changed`, and `### Upgrade` only once a change asks something of a project.
- Every release section has `### Upgrade`. Every version bump needs `sdlc hooks install`, so each release's note lists at least that step, and can be followed alone.
- `### Changed` lists what a project sees change: each breaking change, and the features and fixes worth knowing, each with its issue number. A commit marked breaking only because it touches a `breaking_paths` entry, and changes nothing a project sees (such as the license field in 0.7.0), is left out of the upgrade note.

The four releases' notes come from the commits between the tags (`git log v0.5.0..v0.6.0` and so on, and `v0.8.0..v0.9.0` for 0.9.0) and from `docs/design.md`. At least these:

| Release | Upgrade note must cover |
| --- | --- |
| 0.6.0 | `/sdlc:init` asks about the CI ticket check (`sdlc ci-workflow`), and its questions 6 and 7 are renumbered; `sdlc issue` checks the title and usage first, and its search takes plain words |
| 0.7.0 | the `architecture` setting: before setting it, move the hooks with `sdlc hooks install` and replace an existing CI ticket check with `sdlc ci-workflow`'s output |
| 0.8.0 | the CI ticket-check template no longer falls back to `SDLC_PLUGIN_TOKEN`: a project whose workflow checks out a private plugin repo adds the token itself; a project that sets `sdlc_version` can't be read by sdlc older than 0.8.0, so the hooks and CI check move first |
| 0.9.0 | `sdlc ship` rewrites the ticket's branch and force-pushes it with a lease; a branch with a merge commit is refused; `ship_tidy: false` turns the fold off. It is a new key: either every reader (plugin, hook `rev`, CI check) is at 0.9.0, or the settings set `sdlc_version: 0.9.0`, which needs every reader at 0.8.0 or newer; older readers then skip the key with a warning |

**Who writes it, and when.** In this repo, by the ticket that makes the change, in its own PR:

- A PR with a change a project sees, breaking or not, adds its line under `## Unreleased` (`### Changed`, and `### Upgrade` when the project must act).
- The PR that bumps `version` in `.claude-plugin/plugin.json` renames `## Unreleased` to `## <version>`, or writes that section if there was no `Unreleased`.

This goes in `docs/design.md` as a new **Changelog** paragraph straight after the **Releases** paragraph, which stays as it is: `tests/test_release_tag.py::test_the_design_doc_names_the_release_workflow` reads that paragraph up to its first blank line and checks three of its phrases. The README's **Update** section links `CHANGELOG.md` and says to read the notes between the installed version and the new one before updating.

**`tests/test_changelog.py`**, standard library only, reads `CHANGELOG.md` and `.claude-plugin/plugin.json` from the repo root. It splits the file at its `## ` headings. A failure names what is wrong: the missing version, the section out of order, the section with no upgrade note.

How it fails: a missing `CHANGELOG.md` fails the tests, with the path named. A heading that is neither `Unreleased` nor `N.N.N` fails R2. The checks are functions over the file's text, so the tests also feed them small made-up changelogs to see each failure.

## Decisions

- D1 (autopilot). The ticket that makes a change writes its entry under `Unreleased`, and the bump renames it, over a step in `/sdlc:ship`, because ship runs in every project that uses the plugin, and their changelogs, if they keep one, are theirs. It also needs no change to a skill, a breaking path.
- D2 (autopilot). Notes written by hand over notes generated from the commit subjects, because a subject says what changed, not what a project must do; the `BREAKING CHANGE:` footers are a source for the note, not the note.
- D3 (autopilot). A test that the current version has a section, over a check in the release workflow, because the test fails in the bump's own PR, before the merge, where the release workflow runs only after it.
- D4 (autopilot). No date in a release heading, over a `## 0.9.0 - <date>` form, because the date is the tag's, set after the merge.
- D5 (autopilot). No test that each breaking commit has a note, because telling a commit that changes what a project sees from one marked breaking only by its path needs judgement; the code review of the bump's PR checks it.

## Behaviour

- **R1.** The newest release section (the first heading that isn't `Unreleased`) is exactly `## <version>`, the version in `.claude-plugin/plugin.json`. A missing section fails and names the version; so does a newer one, such as `## 0.10.0` written before the bump.
- **R2.** Every `## ` heading is `Unreleased` or `N.N.N`. `Unreleased` appears at most once and only first; the release sections are in strictly descending version order, compared as numbers (0.10.0 above 0.9.0), with no version twice.
- **R3.** Every release section has a `### Upgrade` subsection with at least one non-blank line before the next heading, other than a bare `...` or `- ...` placeholder. `Unreleased` may leave `### Upgrade` out.
- **R4.** The oldest release section is 0.6.0, and 0.6.0, 0.7.0, 0.8.0 and 0.9.0 are all present.
- **R5.** The 0.6.0 to 0.9.0 upgrade notes cover the items in the table under Design. Checked by the code review against `git log` of each range, not by a test.
- **R6.** `docs/design.md`'s new **Changelog** paragraph says who writes the entry and when, as under Design, and the **Releases** paragraph before it is unchanged; the README's **Update** section links `CHANGELOG.md`. Checked by the code review, not by a test.

## Plan

### Batch 1: the changelog and its test

- **Mark:** red-first
- **Files:** `tests/test_changelog.py`, `CHANGELOG.md`, `docs/design.md`, `README.md`
- **Tests:**
  - `tests/test_changelog.py::test_current_version_has_a_section` (R1)
  - `tests/test_changelog.py::test_a_section_newer_than_the_version_fails` (R1)
  - `tests/test_changelog.py::test_headings_are_unreleased_or_versions_in_order` (R2)
  - `tests/test_changelog.py::test_every_section_has_an_upgrade_note` (R3)
  - `tests/test_changelog.py::test_a_placeholder_upgrade_note_fails` (R3)
  - `tests/test_changelog.py::test_covers_each_release_from_0_6_0` (R4)
  - `tests/test_release_tag.py::test_the_design_doc_names_the_release_workflow` still passes (R6)

The tests are written and seen to fail with no `CHANGELOG.md`, then the file and the two doc paragraphs are written.

## Review

Reviewer: 6 findings (0 blockers, 2 majors, 4 nits), 2026-12-05
