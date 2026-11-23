# current_branch loses the ticket when a tag has the branch's name

Issue #46, tier 2.

## Why and what

The issue: `sdlc issue view 46`.

- **Observed:** on a branch `34-x` with a tag also named `34-x`, the ticket isn't found. The gate lets source edits through before the design is accepted.
- **Expected:** ticket #34 is found, whatever other refs share the branch's name.
- **Root cause:** `lookup.current_branch` runs `git rev-parse --abbrev-ref HEAD`, which prints the shortest *unambiguous* name: `heads/34-x` when a tag `34-x` exists. The ticket pattern is matched at the start of the name.

The fix alone would break two callers that hand the name back to git as a revision. Both work today only because `heads/34-x` is unambiguous (checked with git 2.54):

- `sdlc ship` runs `git push -q -u origin <branch>`. `git push origin 34-x` fails with `src refspec 34-x matches more than one`.
- `sdlc start`, with no `main` or `master`, starts from the current branch. `git switch -c new 34-x` fails with `ambiguous object name`.

**Non-goals:**

- A tag that shares a name elsewhere: the plain `git push -u origin <branch>` in the triage skill, or a tag `origin/main`.
- `current_ref` and the pre-push hook, which #44 fixed.

## Design

`current_branch(cwd) -> str | None` keeps its signature. It is None when `git rev-parse -q --verify HEAD` fails, which is outside a repo and on a branch with no commits. Otherwise it is `current_ref` without a leading `refs/heads/`, or `HEAD` when there is no such ref. So the three results stay: the plain name, `HEAD`, and None. `current_ref` reads the checkout's own `HEAD`, so a tag or branch named `HEAD` doesn't confuse it.

Two callers name the ref in full:

- `cmd_ship` pushes `refs/heads/<branch>`. The remote's branch and the upstream are the same as before.
- `worktree.create` and `worktree.create_branch` give git `refs/heads/<base>` when a local branch `<base>` exists and `refs/remotes/<base>` doesn't, and `<base>` as it is otherwise (`HEAD`, `origin/main`, a SHA, a tag). So a local branch named `origin/main` never stands in for the fetched one: git refuses the name as ambiguous, as today. `start` still prints `(from <base>)` with the plain name. `default_base` still returns the plain name, because `sdlc pr` passes it to `gh`. `git switch`'s error message names the ref that was used.

**How it fails:** if the first git call fails or times out, `current_branch` is None, as today. If only the second does, it is `HEAD`. Every caller finds no ticket in either, as it does now. A `HEAD` that points outside `refs/heads/` gives the full ref, which matches no ticket.

## Decisions

- **D1 (autopilot).** `current_ref` guarded by `rev-parse --verify HEAD`, over `rev-parse --symbolic-full-name HEAD` alone, because the latter prints nothing when a tag is named `HEAD`, and the gate would open. The guard is needed because `symbolic-ref` also succeeds on a branch with no commits, where the gate doesn't block today (`test_a_detached_head_and_a_repo_with_no_commits_are_not_blocked`).
- **D2 (autopilot).** Make the ambiguity safe in `ship` and `start` here, over a separate issue, because the fix would otherwise break `ship` on such a branch.
- **D3 (autopilot).** Resolve the base inside `create` and `create_branch`, over changing `default_base`, so the printed name and the name passed to `gh` don't change. A `--base` that names both a branch and a tag, which git refuses today, then means the branch, as its help says.

## Behaviour

In R1 to R7 the branch is `34-x` or the like, and a tag has the same name.

- **R1.** `current_branch` is the branch's plain name.
- **R2.** The gate finds the ticket: it blocks a source edit before the design is accepted.
- **R3.** `commit-msg` adds the `Refs: #34` footer.
- **R4.** `commit-check` with no `--branch` refuses a commit that names another ticket.
- **R5.** `tidy` adds the `Refs: #34` footer.
- **R6.** `worktree.decide` in `when-busy` mode sees the unfinished ticket and chooses a worktree.
- **R7.** `ship` pushes the branch to the remote's `refs/heads/<branch>`, sets its upstream, and finds the PR by the plain name.
- **R8.** With no `main` or `master`, `start` works from the current branch, in the checkout and in a worktree, when a tag at another commit has that branch's name. The new branch starts at the branch's tip, and the base is printed by its plain name.
- **R9.** A detached HEAD reads as `HEAD`, and outside a repo and on a branch with no commits the result is None, as today.
- **R10.** `sdlc pr` passes the plain branch name to `gh` as `--head`, when a tag shares it.
- **R11.** A tag named `HEAD` changes nothing: on a branch, `current_branch` is its plain name.
- **R12.** With `--base x`, or with local `main` and no remote, `start` uses the branch when a tag at another commit has its name. With a `--base` that names only a tag, it uses the tag, as today.
- **R13.** With a local branch named `origin/main`, `start` from the fetched `origin/main` is refused and makes no branch, as today.

## Plan

### Batch 1: the plain branch name

- **Mark:** red-first
- **Files:** `sdlc/lookup.py`, `sdlc/cli.py`, `sdlc/worktree.py`, `tests/test_config_and_lookup.py`, `tests/test_gate.py`, `tests/test_commits.py`, `tests/test_build.py`, `tests/test_worktree.py`, `tests/test_tracker.py`
- **Tests:**
  - `tests/test_config_and_lookup.py::test_the_branch_is_its_plain_name_when_a_tag_shares_it` (R1)
  - `tests/test_config_and_lookup.py::test_a_detached_head_and_a_branch_with_no_commits` (R9; passes before the change, as a guard; the existing `test_outside_a_repo_there_is_no_branch` covers the rest)
  - `tests/test_gate.py::test_a_tag_with_the_branchs_name_does_not_open_the_gate` (R2)
  - `tests/test_commits.py::test_commit_msg_finds_the_ticket_when_a_tag_shares_the_branchs_name` (R3)
  - `tests/test_commits.py::test_commit_check_finds_the_ticket_when_a_tag_shares_the_branchs_name` (R4)
  - `tests/test_build.py::test_tidy_finds_the_ticket_when_a_tag_shares_the_branchs_name` (R5)
  - `tests/test_worktree.py::test_when_busy_sees_the_ticket_when_a_tag_shares_the_branchs_name` (R6)
  - `tests/test_build.py::test_ship_pushes_the_branch_when_a_tag_shares_its_name` (R7)
  - `tests/test_worktree.py::test_start_from_a_branch_that_shares_its_name_with_a_tag`, in the checkout and in a worktree, with `main` renamed so that neither base exists (R8)
  - `tests/test_worktree.py::test_start_prefers_the_branch_when_a_tag_shares_the_bases_name`, with `--base`, and with local `main` and no remote (R12)
  - `tests/test_worktree.py::test_start_from_a_tag_still_works` (R12; a guard that passes before the change)
  - `tests/test_worktree.py::test_start_does_not_take_a_local_branch_for_origin_main` (R13; a guard that passes before the change)
  - `tests/test_config_and_lookup.py::test_a_tag_named_head_does_not_hide_the_branch` (R11)
  - `tests/test_tracker.py::test_pr_names_the_branch_plainly_when_a_tag_shares_its_name` (R10)

## Review

Reviewer: 3 findings (0 blockers, 2 majors, 1 nits), 2026-11-24
