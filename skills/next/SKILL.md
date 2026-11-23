---
name: next
description: Carry the current sdlc ticket on from wherever it stands. Reads the ticket's stage and runs the skill for it - triage, design, build or ship. Use when the author says to continue, carry on or pick up the work, at the start of a session on a ticket's branch, or after any sdlc stage finishes.
---

# Next: carry the ticket on

Run:

```sh
sdlc next
```

It reads the ticket's `status.yaml`, puts the issue's labels right, and prints the stage and the skill that handles it.

1. **If it prints a line that starts with `first:`,** an accepted document was changed without being accepted again. Deal with that before anything else: show the author what changed (`git diff` on the file), and on their word run the command it names. If they didn't mean the change, restore the file.

   When the line says that autopilot accepted the design and the scores now call for the author, the text didn't change: show the author `design.md` instead.

   At the build stage with a batch at `phase: red`, get the author's word now, but run the command only after `sdlc batch green`: an acceptance commit above the red commit stops the batch from being folded.
2. **Tell the author where the ticket stands** in one line: the issue, the tier and the stage. If it prints `autopilot: on`, say so too.
3. **Run the skill it names,** with the Skill tool:

   | It prints | Run |
   | --- | --- |
   | `skill: sdlc:triage` | `sdlc:triage`. The branch has no ticket yet; ask the author what the work is if they haven't said |
   | `skill: sdlc:design` | `sdlc:design` |
   | `skill: sdlc:build` | `sdlc:build` |
   | `skill: sdlc:ship` | `sdlc:ship` |
   | `skill: none` | Nothing. The ticket is done: its PR is ready for the author to merge |

In autopilot, a `first:` line is a stop like any other: ask the author, then carry on.

Don't do a stage's work here. Each stage's rules are in its own skill.

If `sdlc next` warns that the labels weren't synced, carry on. The file is the truth, and the labels are put right the next time GitHub can be reached.
