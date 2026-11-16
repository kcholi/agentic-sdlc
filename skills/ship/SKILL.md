---
name: ship
description: Close an sdlc ticket's work - write the summary (except at tier 0), fill in the pull request's description from the plan, or at tier 0 the issue, and the gate output, and mark the PR ready for the author to merge. Use at the review stage of an sdlc ticket, or when /sdlc:next hands over to it.
---

# Ship: summary, PR description, ready for the author

The build is done. This skill leaves the PR in a state the author can judge quickly: what was built, the evidence that it works, what could go wrong, and how to undo it.

The author merges. This skill never does.

## 1. Check

Run `sdlc status`. The stage must be `review`; otherwise tell the author to run `/sdlc:next`.

Until this plugin's review stage exists, no reviewer has read the diff. Say so to the author in one line, and suggest they run `/code-review` before merging anything above tier 1.

## 2. Write the summary

**Evidence, at every tier:** run the project's gate commands now and keep their output. Not "the tests pass": the output. It goes in the PR description, and at tiers 1 to 3 in the summary too.

**At tier 0** there is no `summary.md`. Don't write one: go to section 3.

**At tiers 1 to 3,** write `summary.md` in the ticket's folder, from `${CLAUDE_PLUGIN_ROOT}/templates/summary.md`:

- **What was built:** one or two lines for each batch.
- **What changed from the plan:** every departure and its reason. Compare the commits with `plan.md`; don't rely on memory.
- **Flags:** each schema or breaking change, each entry in `bypasses` in `status.yaml`, and each deferred branch in the grill records (`grill-spec.md`, `grill-plan.md`, or an old `grill.md`), by name.
- **Evidence:** paste the gate output from above.

## 3. Write the PR's description

Write it to a file outside the repo's tracked files, such as `.sdlc/pr-body.md`. Use the project's PR template if it has one (`.github/pull_request_template.md`); its headings are:

- **`Closes #<issue>`** on the first line.
- **What changed:** from the summary, or at tier 0 from the issue and `git log` of the branch.
- **Testing:** the gate commands that were run and their output, at every tier.
- **Risk:** the tier (tier 0 included), what could go wrong, and what no check covers. Be honest about what wasn't tested.
- **How to revert:** one step where possible. Take it from the plan's revert section at tier 3. Say so when a revert alone isn't enough.

## 4. Ship

```sh
sdlc ship --pr-body .sdlc/pr-body.md
```

It refuses, and says why, when a gate fails, when an accepted document has changed since it was accepted, or when the branch still holds a working commit. Fix the cause and run it again.

When it passes, it commits the summary, pushes, sets the PR's description, marks the PR ready and sets the ticket to done. If GitHub can't be reached it says so: the commit is made, and the PR can be marked ready by hand.

At tier 0 it commits `status.yaml`, and `summary.md` too if one is in the folder.

## 5. Hand over

Tell the author:

- the PR's link, and that it is ready for them to read and merge;
- what to look at first: the Risk section, and anything under Flags, or at tier 0 the Risk section alone, since there is no summary and so no Flags;
- if the work was done in a worktree, the command to remove it after the merge: `git worktree remove <path>`. Don't remove it yourself: this session is running inside it.
