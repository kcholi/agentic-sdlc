## How work runs here (sdlc)

This repo uses the `sdlc` plugin. Work starts from a GitHub issue, never from a bare request.

- **Start:** `/sdlc:triage <issue number or a description>` gives the issue a tier (0, 1 or 2) and makes its branch and its folder, `docs/features/<issue>-<slug>/`.
- **Carry on:** `/sdlc:next` reads the folder's `status.yaml` and runs the current stage. The stages are design, build, review; tier 0 skips the design.
- **The design:** one `design.md` per ticket, drafted from the issue and the code, reviewed once by a fresh-context agent at tier 2 (and at tier 1 in autopilot), and accepted once.
- **Autopilot:** the author can choose it at triage, or with `/sdlc:autopilot on`. The stages then run to a ready PR without routine questions, and a low-risk design is accepted with `sdlc accept design --auto`; any other acceptance is the author's. Never switch it on for the author.
- **The gate:** until the design is accepted, a hook blocks edits outside the feature folder and `docs/`. Don't work around it. Only the author can open it, with `/sdlc:bypass <reason>`.
- **Tests first:** in the build stage, a batch's tests are written and seen to fail before its code. A departure from the design goes in the batch's commit as a `Departure:` line.
- **Commits:** conventional form with the ticket in a footer, `Refs: #<issue>`. A git hook adds the footer and checks the form. Tidy a batch's working commits into one before pushing.
- **`status.yaml`** is written by the `sdlc` command. Don't edit it by hand.

Settings are in `.claude/sdlc.yaml`.

## Changelog

A PR with a change a project sees, breaking or not, adds its line to `CHANGELOG.md` under `## Unreleased`: in `### Changed`, and in `### Upgrade` when the project must act. The PR that bumps `version` in `.claude-plugin/plugin.json` renames `## Unreleased` to `## <version>`. See **Changelog** in `docs/design.md`.
