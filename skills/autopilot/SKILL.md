---
name: autopilot
description: Switch autopilot on or off for the current sdlc ticket. Only the author runs this, by typing /sdlc:autopilot on or /sdlc:autopilot off.
disable-model-invocation: true
argument-hint: on | off
allowed-tools: Bash(sdlc autopilot:*)
---

# Switch autopilot for this ticket

The author asked for: **$ARGUMENTS**

1. If that isn't `on` or `off`, ask which, and stop.
2. Run `sdlc autopilot on` or `sdlc autopilot off`, and tell the author what it printed. If it failed, show its message and stop.

In autopilot, the stage skills run to a PR that is ready to merge without their routine questions, and stop only where a skill names a stop. The author still merges. Switching it doesn't change the tier or the stage, and it accepts nothing.

A ticket with no rubric scores recorded, such as one started before they were stored, still asks the author to accept its design. `sdlc retier` with `--scores` and `--lower` records them, on the author's word.

The change to `status.yaml` isn't committed: leave it in the working tree so that it goes into the next commit. Then carry on with `/sdlc:next`.
