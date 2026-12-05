# Changelog

What changed in each release of the `sdlc` plugin, and what a project must do to upgrade to it. Newest first. A release is the tag `v<version>`; its date is the tag's.

Upgrading across several releases: read every section between the version you have and the one you are moving to, and follow each upgrade note, oldest first.

## 0.9.0

### Changed

- `sdlc ship` folds the ticket's bookkeeping commits (triage, acceptances, the review's record, the summary) into one last commit, `docs: record the ticket's documents`, and force-pushes the branch with a lease. The code commits are kept as they were (#90).
- `sdlc ship` refuses a branch with a merge commit, and a remote branch with commits the local one lacks (#90).
- A new settings key, `ship_tidy`: `false` turns the fold off (#90).

### Upgrade

- Run `sdlc hooks install` in each project, to move the hook `rev` to `v0.9.0`.
- If the project has the CI ticket check, rewrite it after updating the plugin: `sdlc ci-workflow > .github/workflows/sdlc-ticket.yml`, from the project's root. It pins the plugin at the version it was written for. Then use `git diff` on the file to add back any change made to it by hand, such as the token for a private copy of the plugin.
- A ticket's branch is now rewritten at ship. Rebase a branch onto the main branch instead of merging it in, or ship refuses it. Anyone else working on the same branch should fetch and reset to it after ship, not pull.
- To keep the old behaviour, set `ship_tidy: false`. It is a new key, so either every reader (the plugin, the hook `rev` and the CI ticket check) is at 0.9.0 first, or the settings also say `sdlc_version: 0.9.0`. That second route needs every reader at 0.8.0 or newer; an older reader then skips the key with a warning.

## 0.8.0

### Changed

- A settings file can name the sdlc version it was written for, as `sdlc_version`. An sdlc older than that leaves out the keys it doesn't know and names them, on stderr and at session start. A reader at that version or newer still refuses an unknown key (#86).
- The CI ticket-check template no longer falls back to the `SDLC_PLUGIN_TOKEN` secret to check out the plugin (#84).

### Upgrade

- Run `sdlc hooks install` in each project, to move the hook `rev` to `v0.8.0`.
- If the project has the CI ticket check, rewrite it after updating the plugin: `sdlc ci-workflow > .github/workflows/sdlc-ticket.yml`, from the project's root. It pins the plugin at the version it was written for. Then use `git diff` on the file to add back any change made to it by hand. The template no longer falls back to `SDLC_PLUGIN_TOKEN`: if the check points at a private copy of the plugin, add the token to the checkout step yourself.
- Before setting `sdlc_version`, move every reader to 0.8.0: the plugin, the hook `rev` (`sdlc hooks install`), and the CI ticket check, as above. sdlc 0.7.0 and older refuse the key itself.

## 0.7.0

### Changed

- A new settings key, `architecture`, names a document that records the project's components and the rules for which may call which. At tier 2 the design's reviewer checks the design against it (#80).
- `sdlc accept` and the PR check read Markdown prose as GitHub renders it, so a marker or keyword in code, a comment or raw HTML is no longer taken for text (#67).
- In autopilot, a ticket whose tier the design stage raises to 2 owes the tier 2 sections and a second review of the design, and its acceptance is left to the author (#80).

### Upgrade

- Run `sdlc hooks install` in each project, to move the hook `rev` to `v0.7.0`.
- If the project has the CI ticket check, rewrite it after updating the plugin: `sdlc ci-workflow > .github/workflows/sdlc-ticket.yml`, from the project's root. It pins the plugin at the version it was written for. Then use `git diff` on the file to add back any change made to it by hand, such as the token for a private copy of the plugin.
- Do both steps above before setting `architecture`: an older sdlc refuses the key, and refreshing the hooks doesn't change the CI workflow.

## 0.6.0

### Changed

- `/sdlc:init` offers a CI ticket check, which `sdlc ci-workflow` prints: a PR must come from a ticket's branch, name its issue and close it. Its questions 6 and 7 are renumbered: 6 is the CI check, 7 the exempt branches (#14).
- `/sdlc:triage --file-only` files an issue without starting it, after searching the open issues for one that covers the idea (#42).
- `sdlc issue create` needs `--title`, and checks its usage before reading the repo or the tracker. The triage skill searches the open issues with plain words (#42).

### Upgrade

- Run `sdlc hooks install` in each project, to move the hook `rev` to `v0.6.0`.
- To add the CI ticket check to a project set up earlier, run `sdlc ci-workflow > .github/workflows/sdlc-ticket.yml` from the project's root.
- A script that answers `/sdlc:init`'s questions by number must follow the new numbering.
- A script that calls `sdlc issue create` must pass `--title`.
