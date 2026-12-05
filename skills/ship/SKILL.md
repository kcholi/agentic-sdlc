---
name: ship
description: Close an sdlc ticket's work - review the diff, write the summary (except at tier 0), fill in the pull request's description from the design, or at tier 0 the issue, and the output of the project's checks, and mark the PR ready for the author to merge. Use at the review stage of an sdlc ticket, or when /sdlc:next hands over to it.
---

# Ship: summary, PR description, ready for the author

The build is done. This skill leaves the PR in a state the author can judge quickly: what was built, the evidence that it works, what could go wrong, and how to undo it.

The author merges. This skill never does.

## 1. Check

Run `sdlc status`. The stage must be `review`; otherwise tell the author to run `/sdlc:next`.

## 1a. Review the diff

The real bugs are found here, in the code, not in the design. At tiers 1 and 2:

| Tier | Run on the branch's diff against its base |
| --- | --- |
| T1 | `/code-review medium` |
| T2 | `/code-review high`, then `/security-review` |

1. Check each finding against the code. Fix the ones that are right, as a commit in the conventional form. Decline the rest, each with its evidence.
2. If any fix changed code, run **one** re-review of the fix diff only (`git diff <the commit before the fixes>..HEAD`), at the same effort. Fixes introduce bugs of their own, and this round finds them.
3. Stop there. Run another round only if the re-review finds a blocker. In autopilot, if that round still finds a blocker, stop and ask the author.
4. Record the review, once the last round's fixes are committed:

   ```sh
   sdlc review
   ```

   It records the patch id of the branch's diff against its base, leaving out the ticket's folder, in `status.yaml`, and commits it. `sdlc ship` checks it. It refuses while changes outside the folder are uncommitted: commit the fixes first. A commit after this, outside the folder, makes the record stale: review that change, then run `sdlc review` again. A branch that changes only its own folder has nothing to review, and the command says so.

Keep each declined finding and its reason for the summary and the PR. At tier 0, skip this section unless the author asks.

## 2. Write the summary

**Evidence, at every tier:** run the project's checks now and keep their output. Not "the tests pass": the output. The checks are in `.pre-commit-config.yaml`; run them with `prek run --all-files --hook-stage pre-commit` and then `prek run --all-files --hook-stage pre-push`, or with `pre-commit` in place of `prek` when prek is missing. It goes in the PR description, and at tiers 1 and 2 in the summary too.

**At tier 0** there is no `summary.md`. Don't write one: go to section 3.

**At tiers 1 and 2,** write `summary.md` in the ticket's folder, from `${CLAUDE_PLUGIN_ROOT}/templates/summary.md`:

- **What was built:** one or two lines for each batch.
- **What changed from the design:** every departure and its reason. Collect them from the commits, not from memory: `git log --format=%B <base>..HEAD | grep '^Departure:'`.
- **Flags:** each schema or breaking change, each entry in `bypasses` in `status.yaml`, an automatic acceptance of the design (`by: autopilot` in `status.yaml`), each review finding that was declined, and each blocker or major that the design's review declined, by name.
- **Evidence:** paste the checks' output from above.

## 3. Write the PR's description

Write it to a file that git ignores, such as `.sdlc/pr-body.md`, or outside the repo: an untracked file makes `sdlc ship` refuse. Use the project's PR template if it has one (`.github/pull_request_template.md`); its headings are:

- **`Closes #<issue>`** on the first line.
- **`## Autopilot decisions`,** straight after it, for a ticket that ran in autopilot: each decision in `design.md` marked `(autopilot)`, with the alternative set aside, and who accepted the design (autopilot if its entry in `status.yaml` has `by: autopilot`, else the author). Leave it out at tier 0, and when autopilot was never on.
- **What changed:** from the summary, or at tier 0 from the issue and `git log` of the branch.
- **Testing:** the checks that were run and their output, at every tier, and the reviews that ran on the diff.
- **Risk:** the tier (tier 0 included), what could go wrong, and what no check covers. Be honest about what wasn't tested.
- **How to revert:** one step where possible. Take it from the design's Risk and revert section when it has one. Say so when a revert alone isn't enough.

## 4. Ship

```sh
sdlc ship --pr-body .sdlc/pr-body.md
```

It refuses, and says why, when:

- a check fails, or prek and pre-commit are both missing, or there is no `.pre-commit-config.yaml`;
- an accepted document has changed since it was accepted;
- autopilot accepted the design, and the scores are now missing or hold a 3: the author accepts it, with `sdlc accept design`;
- the branch still holds a working commit. `sdlc tidy` folds everything uncommitted in with it, so look at `git status` first and ask the author about anything that isn't the ticket's;
- at every tier, there are uncommitted changes outside the ticket's folder: staged, unstaged or untracked. Commit the ones that belong to the ticket. Ask the author about any this session didn't make, and never delete or revert them: the author may want them ignored, moved out of the repo or stashed. Ask too about files that the checks leave behind, which are usually best ignored. A submodule's changes are committed inside it first, then its new commit in this repo. At tiers 1 and 2, what you commit needs section 1a's review, then `sdlc review` again;
- the file given as `--pr-body` can't be read;
- at tiers 1 and 2, the code review isn't recorded, or the diff changed since it was. Run section 1a's review on what changed, then `sdlc review`.

Fix the cause and run it again.

In autopilot, a check that still fails after three attempts, and uncommitted changes outside the ticket's folder that this session didn't make, are stops: ask the author. So is an automatically accepted design whose scores now call for the author.

When it passes, it commits the summary, folds the branch, pushes, sets the PR's description, marks the PR ready and sets the ticket to done.

**The fold** (on unless `.claude/sdlc.yaml` has `ship_tidy: false`). Ship rebuilds the branch: each commit that changes something outside the ticket's folder is kept, with its message, author and date, and without its changes to the folder. The commits that change only the folder (triage, the acceptances, the review's record, the summary) are dropped, and one last commit, `docs: record the ticket's documents`, holds the folder as it now is. The code is unchanged, so the review's record still holds. It prints `tidied:` with the counts and the old tip, which stays in the reflog. Then it pushes with `--force-with-lease`. Before it writes anything, it refuses:

- a branch with a merge commit: rebase it onto the main branch first;
- a remote branch with commits this one lacks, which the forced push would overwrite: merge or rebase them first, then review what changed;
- a remote it can't read.

Without a base branch it skips the fold and says so. It skips it too when a hook has put another commit on top of ship's own, and when a commit on the branch, such as one made on GitHub, would fail the pre-push hook's message check once rebuilt. If the remote already holds a folded ship of the ticket, an earlier push landed: ship says to reset to it, not to merge it. With `--no-push`, it folds and prints the push to run, which is forced with a lease: a plain push of a folded branch is rejected. If the fold itself fails, ship undoes its commit, the ticket is back at `review` with `summary.md` kept, and nothing is pushed. If GitHub can't be reached it says so: the commit is made, and the PR can be marked ready by hand.

**If the push fails,** it exits non-zero and doesn't touch the PR. It removes its own commit, so the ticket is back at `review`, with `summary.md` kept. Fix the cause and run it again. If the fix changes the diff, it needs section 1a's review first, then `sdlc review` again. If git reports a failure but the remote has the commit, ship says so and goes on.

Two cases are finished by hand, so tell the author the steps:

- it says the commit couldn't be undone, because another commit is on top of it or the checkout is now on another branch. Run the push it names, which after a fold is forced with a lease, set the PR's description and mark it ready;
- an earlier push had landed but that couldn't be checked, so the next one is rejected and the remote's branch already holds ship's work. Move `summary.md` aside, then `git fetch origin` and `git reset --keep origin/<branch>` (the ticket is `done` there; don't pull, which would merge the unfolded history back in), set the PR's description and mark it ready.

In autopilot, fix a failing pre-push check, within the three attempts above. Any other push failure, such as the network, authentication or a non-fast-forward, is a stop: ask the author.

At tier 0 it commits `status.yaml`, and `summary.md` too if one is in the folder.

## 5. Hand over

Tell the author:

- the PR's link, and that it is ready for them to read and merge;
- what to look at first: the Risk section, and anything under Flags, or at tier 0 the Risk section alone, since there is no summary and so no Flags;
- if the work was done in a worktree, the command to remove it after the merge: `git worktree remove <path>`. Don't remove it yourself: this session is running inside it.
