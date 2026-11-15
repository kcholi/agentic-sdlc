## How work runs here (sdlc)

This repo uses the `sdlc` plugin. Work starts from a GitHub issue, never from a bare request.

- **Start:** `/sdlc:triage <issue number or a description>` gives the issue a tier and makes its branch and its folder, `docs/features/<issue>-<slug>/`.
- **Carry on:** `/sdlc:next` reads the folder's `status.yaml` and runs the current stage. The stages are intent, spec, plan, grill, build, review; a lower tier skips some.
- **The gate:** until the plan is accepted, a hook blocks edits outside the feature folder and `docs/`. Don't work around it. Only the author can open it, with `/sdlc:bypass <reason>`.
- **Tests first:** in the build stage, a batch's tests are written and seen to fail before its code.
- **Commits:** conventional form with the ticket in a footer, `Refs: #<issue>`. A git hook adds the footer and checks the form. Tidy a batch's working commits into one before pushing.
- **`status.yaml` and the grill records (`grill-*.md`)** are written by the `sdlc` command. Don't edit them by hand.

Settings are in `.claude/sdlc.yaml`.
