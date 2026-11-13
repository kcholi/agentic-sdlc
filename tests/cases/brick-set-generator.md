# Tier cases: brick-set-generator, PRs #19 to #32

Labelled by the author on 2026-11-14, as the tier each piece of work should have had. The rubric column is a fresh agent's score from the same day, made from each PR's title, body and file list without seeing the author's labels, with the hard rules "a path under `packages/**/schemas/**` is tier 3" and "needs an ADR is tier 3".

The author said the labels are a best judgment, not certain. Milestone 4 turns this table into an eval.

| PR | Work | Author | Rubric | Scores (blast, new, reverse) | Note |
| --- | --- | --- | --- | --- | --- |
| 19 | Building techniques: curves, tapers, big rounds, skins (ADR 17) | T3 | T3 | 3, 3, 3 | |
| 20 | Building techniques batch 6: detail parts, textures, railings | T3 | T3 | 3, 2, 3 | A later batch of #19's work |
| 21 | Building techniques batch 7: Technic panels, long rails | T3 | T3 | 3, 2, 3 | A later batch of #19's work |
| 22 | Building techniques batch 8: shaping prompt, three fixtures | T2 | T2 | 2, 2, 2 | |
| 23 | Vehicle proportions: wheel size and wheelbase rules | T2 | T2 | 2, 2, 2 | The author first said T1, then T2: a close call takes the higher tier, as the rubric says |
| 24 | Pick a Brick: newest element IDs, an avoid list, spares | T2 | T2 | 2, 2, 2 | |
| 25 | CI: the full suite on every pull request | T0 | T2 | 2, 2, 1 | Miss by two. Tooling only: the product runs the same |
| 26 | MCP surface: engine API, MCP server, viewer | T3 | T3 | 3, 3, 3 | |
| 27 | CI time cuts, and build.empty for a design with no parts | T1 | T2 | 2, 2, 1 | Miss by one. The author first said T0, then T1: the new blocking diagnostic is a change of behaviour. The rest is tooling |
| 28 | MCP batch 4: reaching claude.ai through a tunnel | T3 | T3 | 3, 3, 2 | |
| 29 | The manual starts from the model's front | T1 | T3 | 3, 2, 2 | Miss by two. Three packages touched lightly; the schema rule fired on a two-line change |
| 30 | Round shapes: inverted curves, round corners (ADR 18) | T3 | T3 | 3, 3, 3 | |
| 31 | Angled joints and concentric round tiles (ADR 19) | T3 | T3 | 3, 3, 3 | |
| 32 | Stamp the joint parts and ring tiles; accept ADR 19 | T3 | T1 | 1, 1, 1 | Miss by two. The closing step of #31's work, not a piece of work of its own |

Agreement: 10 of 14 after the author's second look at #23 and #27, 9 of 14 before it. The misses have three causes, and the rubric was changed for each on 2026-11-14:

1. **Tooling had no row** (#25, #27). CI, build scripts and test plumbing that leave the product's behaviour alone now score 0 for blast.
2. **Blast was counted in packages** (#29). It is now scored by what others see change, so a small coordinated change across packages is a 2.
3. **Continuation work was scored alone** (#32, and #20 and #21 by luck agreed). Triage now asks first whether the work continues an open ticket; if it does, it is a batch of that ticket and gets no tier of its own.

Left open with the author: whether any touch of a schema path should force tier 3 in that project's settings (#29).

## Second run, after the rubric changes

A second fresh agent scored the same PRs on 2026-11-14 with the revised rubric, the continuation check, and the schema path rule set to "at least tier 2". It saw neither the author's labels nor the first run.

| PR | Author | Run 1 | Run 2 | Continues | Result |
| --- | --- | --- | --- | --- | --- |
| 19 | T3 | T3 | T3 | - | Agrees |
| 20 | T3 | T3 | T3 | #19 | Agrees |
| 21 | T3 | T3 | T3 | #19 | Agrees |
| 22 | T2 | T2 | T2 | #19 | Agrees alone. As a batch of #19 it has no tier of its own |
| 23 | T2 | T2 | T2 | #19, through #22 | Agrees |
| 24 | T2 | T2 | T2 | - | Agrees |
| 25 | T0 | T2 | T0 | - | Fixed by the tooling row |
| 26 | T3 | T3 | T3 | - | Agrees |
| 27 | T1 | T2 | T2 | - | One high. A design that read as buildable is now blocked, and both prompts change |
| 28 | T3 | T3 | T3 | #26 | Agrees |
| 29 | T1 | T3 | T2 | - | One high, down from two. Matches the "shared convention" example |
| 30 | T3 | T3 | T3 | - | Agrees |
| 31 | T3 | T3 | T3 | - | Agrees |
| 32 | T3 | T1 | T1 | #31 | Fixed by the continuation check: it belongs to #31's tier 3 ticket |

Twelve of 14 now agree, counting #32 as its parent's tier. No case that agreed in the first run changed. The two that remain, #27 and #29, are each one tier above the author's label, which is the direction the rubric is meant to err in.
