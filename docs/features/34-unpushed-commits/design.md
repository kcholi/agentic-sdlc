# One rule for unpushed commits, and pre-push judges every push to a branch

Issue #34, tier 2. It also covers #35.

## Why and what

The two issues are about the same piece of code: how the pre-push hook and the build stage find "this branch's commits that the remote doesn't have yet".

- **#34:** that rule is written out three times:
  - in `sdlc/build.py`, `working_run`;
  - in `sdlc/build.py`, `has_working_commits`;
  - in `sdlc/cli.py`, `cmd_pre_push`.

  The copies have started to drift: since PR #31, the hook leaves a base branch out of the known refs when the push targets it. This ticket puts the rule in one helper. Behaviour is unchanged.

  It also takes the two items that #29 deferred to #34 (`docs/features/29-pre-push-rebase/summary.md`):
  - one shared list of base branch names, which `sdlc/worktree.py` hard-codes apart from `commits.BASE_REFS`;
  - `base_refs`'s two `git rev-parse` calls.
- **#35, a bug.**
  - **Observed:** `git push origin HEAD:main`, a push from a detached HEAD and a push of a bare sha all reach `cmd_pre_push` with a local ref that isn't under `refs/heads/`. Git passes the local ref as it was written on the command line. The hook then reaches `continue` at `sdlc/cli.py:223`, so none of the pushed commits is judged: not their form, not their ticket footer, and not whether they are working commits. Only the check on the remote branch's name runs.
  - **Expected:** a push to a branch has its commits judged whatever the local ref is spelled as. `HEAD:main` is judged exactly like `34-x:main`.
  - **Root cause:** the hook decides whether to judge a line from the local ref alone.

**Non-goals:**

- What counts as a known commit doesn't change: remote-tracking refs, local base branches that aren't part of the push, and the old remote tip.
- The ticket rules from PR #31 don't change. #29 also deferred some ticket questions to #35, about branch pushes whose two names differ in other ways, such as `34-x:release` or `main:34-x`, and the base-branch push test under `require_ticket`. Those are now #45.
- Pushes to tags stay unjudged, and so do deletions.
- The build stage doesn't learn about push targets.

## Design

**The base branches**, in `sdlc/commits.py`:

- `BASE_BRANCHES = ("main", "master")` is the one list.
- `BASE_REFS` is derived from it: `refs/heads/<name>` for each.
- `sdlc/worktree.py`, in `default_base` and `start_point`, uses `commits.BASE_BRANCHES` in place of its own `("main", "master")`.
- `base_refs(root, *pushed)` keeps its signature and its result. It finds which base refs exist with one `git for-each-ref` call over `BASE_REFS`, in place of one `rev-parse` call per ref. It keeps only exact matches, since for-each-ref also matches refs below a pattern, such as `refs/heads/main/x`.

**The helper**, in `sdlc/commits.py`:

```python
def unpushed(root: Path, tip: str, *pushed: str, old_tip: str | None = None) -> list[str]:
    """The commits reachable from `tip` that the remote isn't known to have, oldest first.

    Known: every remote-tracking ref, each local base branch that isn't among `pushed`, and
    `old_tip`, the remote's old tip, which may be missing locally. A zero sha counts as no old tip.
    """
```

It runs `commits_in(root, tip, "--not", "--remotes", *base_refs(root, *pushed), ...)`. When `old_tip` is given and isn't `ZERO`, it adds `--ignore-missing <old_tip>`. `commits_in` stays as it is.

**The call sites:**

- **`sdlc/build.py`:**
  - `working_run` and `has_working_commits` call `commits.unpushed(root, "HEAD", *current)`. `current` is HEAD's full branch ref, such as `refs/heads/main`, or nothing when HEAD is detached.
  - `_bases` is removed.
- **`sdlc/cli.py`, `cmd_pre_push`:** the commits come from `commits.unpushed(root, local_sha, local_ref, remote_ref, old_tip=remote_sha)`, with `local_ref` resolved as in step 1 below.

**Which push lines are judged** (`cmd_pre_push`). A line whose local sha is `ZERO` (a deletion) is skipped, as now. For the rest:

1. **Resolve the local ref.** Only the literal `HEAD` is resolved: it is replaced with what `git symbolic-ref -q HEAD` gives, the current branch's ref. On a detached HEAD it stays `HEAD`. Other spellings that git passes through as typed, such as `@` or `HEAD~0`, are not resolved. They are judged like a sha push.
2. **Decide whether to judge.** The line's commits are judged when the resolved local ref or the remote ref is under `refs/heads/`. Before, only a local ref under `refs/heads/` counted. So:
   - a sha, a detached HEAD or a tag pushed to a branch is now judged;
   - a branch pushed to a non-branch ref, such as `refs/for/main`, is still judged;
   - a tag or a sha pushed to a tag still isn't.
3. **Choose the ticket to judge against.** The local name is the resolved local ref without `refs/heads/`, or nothing when the ref isn't a branch. Then the rules from PR #31 apply unchanged:
   - The ticket comes from the local name.
   - With `require_ticket` on and a remote branch, a missing local ticket is taken from the remote name. With the setting off, a push with no local name is judged with no ticket: for form and working commits only.
   - With `require_ticket` on, a push whose local and remote names name different tickets is refused as "pushed under another ticket".
   - A push to `refs/heads/main` or `refs/heads/master` is judged with no ticket.

**How it fails.** When `git symbolic-ref` fails or prints nothing, the ref stays `HEAD`, and the line is judged like any other non-branch local ref. When `git for-each-ref` or `git rev-list` fails, the result is empty, as it is today, so the call degrades to fewer known refs or no commits. No new error paths are added.

## Decisions

- **D1.** The helper takes the refs the push touches (`*pushed`) rather than a remote ref of its own. `base_refs` already takes that form, and the build stage then passes only HEAD's ref.
- **D2.** `HEAD` is resolved to the current branch before anything else, rather than treated as "no local name". `git push origin HEAD:12-y` from branch `34-x` then gets the same "pushed under another ticket" refusal as `34-x:12-y`. It is also judged as a push of `34-x` for the base-branch rule.
- **D3.** A line is judged when either side is a branch. The alternative, "the remote side is a branch", is set aside. It would stop judging `refs/heads/x` pushed to `refs/for/main`, which is judged today.
- **D4.** One ticket covers both issues, with #34's refactor first. #35's fix then changes one call site, not three.
- **D5.** The ticket questions that #29 deferred, and that #35's own text doesn't raise, go to #45, not here. This keeps the ticket to what both issues describe. Decided with the author.

## Behaviour

- **R1.** `commits.unpushed(root, tip, *pushed)` returns the commits reachable from `tip`, oldest first, minus those reachable from any remote-tracking ref.
- **R2.** It also leaves out the commits of local `main` or `master`, unless that ref is among `pushed`. Example: a local `main` one commit ahead of `origin/main`, then `unpushed(root, "HEAD", "refs/heads/34-x")` on branch `34-x` off it: `main`'s commit is left out. With `"refs/heads/main"` among `pushed`, it is included.
- **R3.** `old_tip` leaves out the commits reachable from it. An `old_tip` that is missing from the repository, or is `ZERO`, leaves nothing out and raises no error.
- **R4.** The build stage's working-commit checks give the same results as before:
  - On `main` with an unpushed working commit, `has_working_commits` is true and `working_run` counts the commit.
  - On a branch off a local `main` that is ahead of the remote with a working commit, `main`'s commit isn't counted.
  - The existing tests in `tests/test_build.py`, `tests/test_worktree.py` and `tests/test_tier_zero.py` pass unchanged.
- **R5.** The pre-push hook gives the same results as before for every push whose local ref is a branch. The existing pre-push tests in `tests/test_commits.py` pass unchanged.
- **R6.** `git push origin HEAD:main` from branch `34-x` is judged as `34-x` pushed to `main`. Local `main`'s unpushed commits are judged for form, and commits for any ticket pass.
- **R7.** `git push origin HEAD:<branch>` from a branch has its commits judged against the branch's ticket. With `require_ticket` on, `HEAD:12-y` from `34-x` is refused as pushed under another ticket. It names `34-x`, `12-y`, `#34` and `#12`.
- **R8.** A detached HEAD or a bare sha pushed to a branch has its commits judged:
  - a commit outside the conventional form is refused;
  - a working commit is refused;
  - pushed to `11-x` with `require_ticket` on, a commit whose footer names another ticket is refused for the wrong ticket;
  - pushed to `11-x` with `require_ticket` off, the footer isn't judged;
  - pushed to `main`, commits are judged for form with no ticket.
- **R9.** A tag pushed to a tag, and a sha pushed to a tag, are still not judged. A deletion is still skipped.
- **R10.** A branch pushed to a ref outside `refs/heads/`, such as `refs/for/main`, still has its commits judged, and its bad commit is refused. A tag pushed to a branch has its commits judged.
- **R11.** `sdlc/worktree.py` and `sdlc/commits.py` take the base branch names from `commits.BASE_BRANCHES`. `base_refs` returns what it returned before, including when a branch below a base name exists, such as `main/x`.

## Plan

### Batch 1: one helper and one list for unpushed commits (#34)

- **Mark:** red-first. The red tests are the helper's: they fail before it exists. The tests for R4, R5 and R11 pass before the code, so they are guards. They are committed with the red tests but aren't given to `sdlc red`.
- **Files:**
  - `sdlc/commits.py` (`BASE_BRANCHES`, `unpushed`, and `base_refs` with one git call);
  - `sdlc/build.py` (use `unpushed`, and remove `_bases`);
  - `sdlc/cli.py` (`cmd_pre_push` uses `unpushed`);
  - `sdlc/worktree.py` (use `BASE_BRANCHES`);
  - `tests/test_commits.py`;
  - `tests/test_build.py`.
- **Red tests:**
  - `tests/test_commits.py::test_unpushed_leaves_out_what_a_remote_has` (R1)
  - `tests/test_commits.py::test_unpushed_leaves_out_a_local_base_unless_it_is_pushed` (R2)
  - `tests/test_commits.py::test_unpushed_leaves_out_the_old_tip_and_tolerates_a_missing_or_zero_one` (R3)
- **Guards:**
  - `tests/test_build.py::test_working_commits_on_main_count_as_unpushed` (R4)
  - `tests/test_build.py::test_a_local_mains_working_commit_is_not_the_branchs` (R4)
  - `tests/test_commits.py::test_base_refs_ignores_a_branch_below_a_base_name` (R11)
  - the existing tests in `tests/test_build.py`, `tests/test_worktree.py` and `tests/test_tier_zero.py` (R4)
  - the existing pre-push tests in `tests/test_commits.py` (R5)

### Batch 2: pre-push judges every push to a branch (#35)

- **Mark:** red-first, since it is a bug fix. Only the tests that fail before the fix are given to `sdlc red`. The guards are committed with them.
- **Files:**
  - `sdlc/cli.py` (`cmd_pre_push`);
  - `tests/test_commits.py`.
- **Red tests:**
  - `tests/test_commits.py::test_pre_push_of_head_to_main_judges_local_mains_unpushed_commits` (R6)
  - `tests/test_commits.py::test_pre_push_of_head_judges_footers_against_the_branchs_ticket` (R7)
  - `tests/test_commits.py::test_pre_push_of_head_under_another_ticket_is_refused` (R7)
  - `tests/test_commits.py::test_pre_push_judges_the_commits_of_a_sha_or_detached_head` (R8). It is parametrized over a bad form, a working commit and, with `require_ticket` on, a wrong footer, and over a sha and a detached `HEAD`.
  - `tests/test_commits.py::test_pre_push_of_a_sha_to_main_refuses_a_bad_form` (R8)
  - `tests/test_commits.py::test_pre_push_judges_a_tag_pushed_to_a_branch` (R10)
- **Guards:**
  - `tests/test_commits.py::test_pre_push_of_head_to_main_passes_commits_for_any_ticket` (R6)
  - `tests/test_commits.py::test_pre_push_of_a_sha_to_main_asks_for_no_ticket` (R8)
  - `tests/test_commits.py::test_pre_push_of_a_sha_with_the_setting_off_does_not_judge_footers` (R8)
  - `tests/test_commits.py::test_pre_push_does_not_judge_tag_pushes_or_deletions` (R9). It is a new test on a branch whose commit is outside the form: a tag pushed to a tag, a sha pushed to a tag and a deletion all pass.
  - `tests/test_commits.py::test_pre_push_judges_a_branch_pushed_to_a_non_branch_ref` (R10)
- **Unchanged on purpose:**
  - `test_pre_push_does_not_judge_tags_or_other_refs_or_deletions`: its commit is good, so its `refs/for/main` line passes whether it is judged or not.
  - The `HEAD` case of `test_pre_push_judges_a_sha_pushed_to_a_branch`: it runs on branch `11-x`, so after the fix it tests a branch push, which is how D2 means `HEAD` to be read. R8's detached-HEAD case covers a `HEAD` that isn't a branch.

## Review

Reviewer: 8 findings (0 blockers, 4 majors, 4 nits), 2026-11-20
