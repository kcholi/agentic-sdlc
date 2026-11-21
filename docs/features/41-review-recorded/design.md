# Record the code review, and make ship refuse until it is done

Issue #41, tier 2.

## Why and what

The issue: `sdlc issue view 41`. Today the ship skill runs `/code-review` and, at tier 2, `/security-review`, but nothing records that they ran, and `sdlc ship` doesn't check. This ticket records what the review covered and makes `ship` refuse until the current diff has been reviewed.

Part of #41 already shipped with #40. The ship skill already:

- gives the effort per tier (medium at T1, high and `/security-review` at T2);
- states the one-re-review rule;
- puts declined findings in the summary and the PR.

What is left is the record and the refusal. `docs/design.md` already describes it, under "What review covers": the patch id of the branch's diff against the main branch, kept in `reviewed_patch` in `status.yaml`. That field exists and nothing writes it.

**Non-goals:**

- Nothing proves that a review ran. `sdlc review` records what the session says it reviewed, as `sdlc accept` records what the author accepted. The point is that a diff changed after the review is caught.
- No conformance agent, test review, mutation testing or PR brief (the rest of #20).
- Tier 0 is unchanged: `ship` asks for no review there.
- `sdlc status` and `sdlc next` don't report the review's state.
- `ship` doesn't start checking uncommitted changes. The review covers the committed diff, and `ship` commits only the summary and `status.yaml`.

## Design

**What is reviewed.** The diff from the merge base of `HEAD` and the base branch to `HEAD`, leaving out the ticket's own folder. The folder is left out because `ship` writes `summary.md` and `status.yaml` after the review, and recording the review itself changes `status.yaml`. `design.md` has its own content hash.

**The base branch.** For each name in `commits.BASE_BRANCHES`, in order, `refs/remotes/origin/<name>` is used if it exists, then `refs/heads/<name>`. If none exists, `refs/remotes/origin/HEAD` is used, the remote's default branch, which a clone sets. That covers a project whose base has another name. The remote branch comes first because it is what the PR is compared against. A fetch that moves `origin/main` doesn't move the merge base, so it doesn't change the id; only a rebase does.

**The patch id.** A new module, `sdlc/review.py`:

```python
class ReviewError(ValueError):
    """The review can't be recorded or checked: no base branch, or no shared history with it."""


def base(root: Path) -> str:
    """The base branch's ref, as above. Raises ReviewError when none of them exists."""


def patch_id(root: Path, folder: Path, ref: str | None = None) -> str | None:
    """The patch id of the branch's diff against its base `ref` (found with `base` when not
    given), leaving out `folder`.

    None when that diff is empty.
    """
```

`patch_id` runs:

- `git merge-base HEAD <base>`;
- then `git diff --binary --no-color --no-ext-diff --no-textconv --no-renames --src-prefix=a/ --dst-prefix=b/ --unified=3 --diff-algorithm=myers --no-indent-heuristic --inter-hunk-context=0 --submodule=short <merge base> HEAD -- . ':(exclude)<folder>'`, with `<folder>` relative to the repo's root;
- the output goes through `git patch-id --verbatim`, and the id is its first field. It must print exactly one line.

`--binary` puts a binary file's content in the diff, so a change to it counts whatever the git version does with binary hunks. `--verbatim` (git 2.39 and later) keeps whitespace in the id: `--stable` strips it, so a change of indentation alone, which changes what Python or YAML means, would keep the id. The other flags keep the user's diff settings, prefixes, context and algorithm included, out of the id.

The 3 lines of context stay in the id on purpose. A clean rebase onto a base that changed lines near the branch's changes therefore changes the id, and `ship` asks for the review again. That fails safe. Without context, a line inserted in another place would keep the id.

**Git's exit codes count.** A non-zero exit from `git merge-base`, `git diff` or `git patch-id` raises `ReviewError`. Only a `git diff` that succeeds and prints nothing means an empty diff. `review.py` doesn't use `commits._git` or `build._out`, which drop the exit code.

**The command.** `sdlc review`, with no arguments:

- It refuses unless the ticket is at the `review` stage.
- It refuses an empty diff: "the branch has no changes outside its folder to review".
- It refuses while there are uncommitted changes outside the ticket's folder, staged, unstaged or untracked, as `git status --porcelain` lists them. It names them and says to commit them first: the review covers the committed diff.
- Otherwise it writes the id to `reviewed_patch` in `status.yaml`, commits `status.yaml` alone as `docs: record the code review`, and prints:

  ```
  reviewed: <patch id>
  base: <base ref>
  ```

The commit is in the ticket's folder, so it doesn't change the id it records.

**`sdlc ship`.** At tiers 1 and 2, after the check for working commits and before the gates, `ship` computes the current patch id:

- **Empty diff outside the folder:** nothing to review, so there is no check.
- **`reviewed_patch` is empty:** it refuses with "the code review isn't recorded. Run `/code-review medium` on the branch's diff, then `sdlc review`." At T2 the command reads `/code-review high`, then `/security-review`.
- **`reviewed_patch` differs from the current id:** it refuses with "the diff changed since the code review was recorded. Review the change, then run `sdlc review` again."

**The ship skill.** Section 1a gains a step 4: after the last round, run `sdlc review`. Section 4 adds the two new refusals.

**`docs/design.md`.**

- The Workplan row for #41 is marked done.
- "What review covers" and the audit-trail row say that the ticket's folder is left out.
- "What review covers" names `sdlc review`.

**How it fails.**

- **No base:** no `main` or `master`, locally or on `origin`, and no `origin/HEAD`. `review` and `ship` (at T1 and T2) both refuse with "no base branch to diff against: main, master or origin/HEAD. If the remote has another default branch, run `git remote set-head origin --auto`." This is noted under Risk.
- **No shared history with the base**, such as an orphan branch: `git merge-base` exits 1 with nothing on stderr, and both refuse, naming the base and suggesting `git fetch --unshallow`, since a shallow clone looks the same. Any other failure of `git merge-base` refuses with git's own message. A git older than 2.39, without `patch-id --verbatim`, is refused by name.
- **`git diff` or `git patch-id` fails, or `git patch-id` prints other than one line for a non-empty diff:** a `ReviewError`, and both refuse. The check never passes silently.

## Decisions

- **D1.** Leave out the ticket's folder rather than only `summary.md` and `status.yaml`. Everything in the folder is either written by `sdlc` or has its own hash, and naming two files would break the day a third is added.
- **D2.** `sdlc review` commits the record, rather than leaving `status.yaml` changed for `ship`'s commit. Left uncommitted, it blocks a rebase after the review, `git checkout -- .` drops it without a word, and `git commit -a` mixes it into a code commit. An extra commit per round is the cost. Changed after the code review, at the author's word.
- **D3.** Prefer `origin/<name>` over the local branch. The alternative, local first, gives a wrong diff when local `main` has commits that aren't on the remote, and the PR is compared against the remote.
- **D4.** An empty diff outside the folder needs no review, rather than making `ship` refuse forever. A ticket that only changes its own folder has no code for `/code-review` to read.
- **D5.** A new module, `sdlc/review.py`, rather than adding to `commits.py`. `commits.py` is a protected path for the gate. The review check is part of `ship`, not of the gate.

## Behaviour

- **R1.** `sdlc review` at the `review` stage writes `reviewed_patch` to `status.yaml` and prints `reviewed: <id>` and `base: <ref>`. It commits `status.yaml` alone, as `docs: record the code review`. Run again on a diff that hasn't changed, it prints `already recorded` and makes no commit (`test_review_again_on_the_same_diff_makes_no_commit`).
- **R2.** The id leaves out the ticket's folder. Changing `summary.md` or `status.yaml`, or recording the review, doesn't change it.
- **R3.** The id changes when the diff outside the folder changes: a new commit, an amended commit, a changed binary file, a mode-only change (`chmod +x`), a binary change followed by a text change in the same diff, and a change of indentation alone.
- **R4.** The id is the same after a clean rebase onto a base that has moved, where the base's new commits touch other files.
- **R5.** The base is `origin/main` when it exists, else `main`, then `origin/master`, else `master`, else `origin/HEAD`. Example: local `main` is one commit ahead of `origin/main`, and the branch is made from local `main`. The diff then includes local `main`'s commit.
- **R6.** `sdlc review` refuses outside the `review` stage. It refuses on an empty diff outside the folder, when there is no base branch, when the branch shares no history with the base, and while there are uncommitted changes outside the folder, which it names. Each refusal exits 1 and leaves `status.yaml` unchanged.
- **R7.** `sdlc ship` at tiers 1 and 2 refuses when `reviewed_patch` is empty. The message names `sdlc review` and the effort: `/code-review medium` at T1, and `/code-review high` and `/security-review` at T2. It leaves the stage at `review`, makes no commit and doesn't contact GitHub.
- **R8.** `sdlc ship` refuses when `reviewed_patch` differs from the current id: a commit made after the review. The message says the diff changed and names `sdlc review`.
- **R9.** `sdlc ship` passes the review check when `reviewed_patch` matches, including after `summary.md` is written and after a clean rebase.
- **R10.** `sdlc ship` at tier 0 asks for no review. The existing tier-0 ship tests pass unchanged.
- **R11.** `sdlc ship` at tiers 1 and 2 asks for no review when the diff outside the folder is empty.
- **R12.** The ship skill tells the session to run `sdlc review` after the last review round.
- **R13.** When `git diff` fails, `sdlc review` and `sdlc ship` (at T1 and T2) refuse. Neither reads the failure as an empty diff.
- **R14.** The base `origin/HEAD` is used when there is no `main` or `master`. Example: the remote's default branch is `trunk`, and `origin/HEAD` points at `origin/trunk`.
- **R15.** The user's diff settings don't change the id: `diff.context`, `diff.algorithm`, `diff.noprefix`, `diff.suppressBlankEmpty` and `core.quotePath`, set between `sdlc review` and `sdlc ship`, leave it as it was.

## Plan

### Batch 1: record the review, and ship refuses without it

- **Mark:** red-first.
- **Files:**
  - `sdlc/review.py` (new);
  - `sdlc/cli.py` (`cmd_review`, the `review` parser entry, `ReviewError` in `ERRORS`, and the check in `cmd_ship`);
  - `tests/test_review.py` (new);
  - `tests/test_build.py`.
- **Red tests**, in `tests/test_review.py`:
  - `test_review_records_and_commits_the_patch_id` (R1)
  - `test_review_id_leaves_out_the_ticket_folder` (R2)
  - `test_review_id_changes_with_the_diff`, parametrized over a new commit, an amended commit, a changed binary file, a mode-only change, and a binary then a text change (R3)
  - `test_review_id_is_the_same_after_a_clean_rebase` (R4)
  - `test_review_diffs_against_origin_main_when_it_exists` (R5)
  - `test_review_refuses_outside_the_review_stage` (R6)
  - `test_review_refuses_an_empty_diff` (R6)
  - `test_review_refuses_without_a_base_branch` (R6)
  - `test_review_refuses_without_shared_history` (R6)
  - `test_review_and_ship_refuse_when_git_diff_fails` (R13). It makes the diff fail, for example with a `git` wrapper first on `PATH` that exits 1 for `diff`.
  - `test_review_falls_back_to_origin_head` (R14)
  - `test_ship_at_tier_zero_needs_no_review_for_a_code_change` (R10). The branch commits a file outside its folder, and no review is recorded.
  - `test_ship_refuses_without_a_recorded_review`, parametrized over tiers 1 and 2 (R7)
  - `test_ship_refuses_a_review_of_another_diff` (R8)
  - `test_ship_passes_after_a_clean_rebase` (R9)
- **Guards:**
  - `tests/test_review.py::test_ship_needs_no_review_when_only_the_folder_changed` (R11). It passes before the code, since `ship` checks nothing yet, so it isn't given to `sdlc red`. Its settings are committed on `main` before the branch is made, as `tier_zero()` in `tests/test_tier_zero.py` does, so that the branch changes only its folder. The `building()` helper can't be reused for it: it commits the settings on the branch.
  - The tier-0 ship tests in `tests/test_tier_zero.py` (R10). Their branches change only the folder, so they also take R11's path. The red test above is what proves R10.
  - The ship tests in `tests/test_build.py` (R9). Their helper `at_review` gains `reviewed: bool = True`, which runs `sdlc review` after its commit. Without it, those tests would refuse for want of a review. This is the one change to existing tests, and it is in the batch's file list.

### Batch 2: the ship skill and the design doc

- **Mark:** red-first.
- **Files:**
  - `skills/ship/SKILL.md` (section 1a step 4, and the refusals in section 4);
  - `docs/design.md`;
  - `tests/test_review.py`.
- **Red test:** `tests/test_review.py::test_the_ship_skill_records_the_review` (R12). It checks that section 1a of the ship skill names `sdlc review`.
- **Guard:** `tests/test_templates.py::test_a_skill_names_only_commands_that_exist`, which now finds `review` among the commands.
- **Commit:** `feat(ship)!:`, since `skills/**` is a breaking path. Batch 1's commit is `feat(ship)!:` too: `ship` now refuses what it used to let through.

## Risk and revert

`git revert` of the merge undoes it. A `reviewed_patch` already written stays in old tickets' `status.yaml`, and nothing reads it after the revert.

Two things the checks don't cover:

- **A project whose base branch isn't `main` or `master`, and that has no `origin/HEAD`** can't ship at T1 or T2: `review` and `ship` refuse. A clone has `origin/HEAD`. A repo made with `git init` gets one with `git remote set-head origin --auto`, and the refusal says so. A setting for the base branch would be a separate issue.
- **Tickets already at `review` when this lands** must run `sdlc review` before `ship`. The refusal says so.

## Review

Reviewer: 8 findings (0 blockers, 4 majors, 4 nits), 2026-11-20

After the build, `/code-review high` led to changes in R1, R3, R6, D2 and the new R15, at the author's word: the record is committed, a dirty tree is refused, whitespace counts, and the user's diff settings are pinned. Their tests: `test_review_refuses_uncommitted_changes` (R6), the `indentation` case of `test_review_id_changes_with_the_diff` (R3), and `test_review_id_ignores_the_users_diff_settings` (R15).
