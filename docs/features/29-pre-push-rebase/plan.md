# Plan: pre-push refuses commits already on main after a rebase

Issue #29. As of 2026-11-16. Builds [spec.md](spec.md).

## What was found

- `cmd_pre_push` in `sdlc/cli.py` picks the commits to judge in its last `if`/`else`. For a branch already on the remote it uses `commits.commits_in(root, f"{remote_sha}..{local_sha}")`. For a first push it uses `commits.commits_in(root, local_sha, "--not", "--remotes", *commits.base_refs(root, local_ref))`.
- `commits.commits_in` runs `git rev-list --no-merges --reverse`. Merge commits are never judged, so a merge of `main` into the branch adds no merge commit to the report.
- `commits._git` returns `""` when git fails. A `rev-list` over an unknown commit fails, so `commits_in` returns `[]`. That is why an unknown old remote tip checks nothing today.
- `commits.base_refs(root, pushed)` already tests a ref with `git rev-parse --verify --quiet`. The same call, on `<sha>^{commit}`, tells whether the old remote tip is a commit in the local repository.
- The wrong-ticket problem is one f-string in `commits.check`: ``f"the `Refs:` footer doesn't name this branch's ticket, {wanted}"``. `check_commit` prefixes each problem with the short SHA and the first line, so the fixed text stays a substring of every report line of that kind.
- `_report(problems)` in `sdlc/cli.py` prints the problems and returns 1. `cmd_commit_check` uses it too, so the hint can't go inside `_report` without reaching `commit-check` (the spec says only `pre-push` adds it).
- The pre-push tests in `tests/test_commits.py` drive `sdlc pre-push` with `push_line(local, sha, remote, remote_sha)`. They build branches with `branch_with_commit` and commits with `commit(repo, message, name="a.txt")`. `commit` appends to the named file, so a commit on `main` and one on the branch must use different files, or a rebase conflicts. The `repo` fixture turns the machine's hooks off, so `git rebase` and `git merge` run without them.
- No existing test gives an old remote tip on a branch that also caught up with `main`, so the existing tests pass unchanged under the new rule (R8). `test_pre_push_checks_only_what_the_remote_lacks` still passes: its old bad commit is the old remote tip, which stays in the known refs.

## Batches

### Batch 1: one rule for the known refs, and the fetch hint

- **Mark:** red-first
- **Files:**
  - `sdlc/commits.py`:
    - New constant ``WRONG_TICKET = "the `Refs:` footer doesn't name this branch's ticket"``. `check` builds its problem as `f"{WRONG_TICKET}, {wanted}"`, so the text doesn't change.
    - New function `is_commit(root: Path, sha: str) -> bool`: true when `_git(root, "rev-parse", "--verify", "--quiet", f"{sha}^{{commit}}")` is not empty.
  - `sdlc/cli.py`:
    - New constant `FETCH_HINT`, one string inside parentheses, as `ruff format` leaves it. Inside the parentheses the line fits in ruff's 120-character limit. (Departure from the grilled plan: P1 split it into two literals, but `ruff format` joins them back, so the build keeps ruff's form.)

      ```python
      FETCH_HINT = (
          "  Commits that name another ticket may come from a branch that isn't fetched. Run `git fetch`, then push again."
      )
      ```

    - `cmd_pre_push`: the `if remote_sha != commits.ZERO: … else: …` block is replaced by one list: `known = ["--remotes", *commits.base_refs(root, local_ref)]`, then `if remote_sha != commits.ZERO and commits.is_commit(root, remote_sha): known.append(remote_sha)`, then `shas = commits.commits_in(root, local_sha, "--not", *known)`.
    - `cmd_pre_push`'s last line: `code = _report(problems)`. If `code` is not 0 and any problem contains `commits.WRONG_TICKET`, print `FETCH_HINT` to stderr. Return `code`.
  - `tests/test_commits.py`: the new tests below, and a helper `remote(repo, name, sha)` that runs `git update-ref refs/remotes/origin/<name> <sha>`.
- **Tests** (all new, in `tests/test_commits.py`; each uses the `repo` fixture with no `.claude/sdlc.yaml`, so `require_ticket` is off and the ticket comes from the branch name `34-x`):
  - `test_pre_push_after_a_rebase_onto_main_passes` proves R1 and R2:
    1. `old = branch_with_commit(repo, "34-x", "feat: a thing\n\nRefs: #34")`.
    2. Switch to `main`. `m = commit(repo, "feat: other\n\nRefs: #12", "m.txt")`. `remote(repo, "main", m)`.
    3. Switch to `34-x`. `git rebase -q main`. `new = git rev-parse HEAD`.
    4. `sdlc pre-push` with `push_line("refs/heads/34-x", new, "refs/heads/34-x", old)` returns 0.
  - `test_pre_push_after_merging_main_passes` proves R3: steps 1 and 2 as above, then on `34-x` `git merge -q --no-edit main`, and the push from `old` to the merge's `HEAD` returns 0.
  - `test_pre_push_after_a_rebase_onto_an_unfetched_local_main_passes` proves R1's local `main` part: the rebase test's steps 1 to 4, without the `remote(repo, "main", m)` call. No `origin/main` ref exists, so only local `main` knows `m`. The push returns 0.
  - `test_pre_push_leaves_out_a_commit_only_a_remote_branch_has` proves R1's remote-tracking part:
    1. `old = branch_with_commit(repo, "34-x", "feat: a thing\n\nRefs: #34")`.
    2. `git switch -q -c 12-y main`, then `o = commit(repo, "feat: other\n\nRefs: #12", "o.txt")`, then `remote(repo, "12-y", o)`. Local `main` doesn't hold `o`.
    3. Switch to `34-x`. `git merge -q --no-edit 12-y`. Delete the local branch with `git branch -q -D 12-y`, so only `origin/12-y` knows `o`.
    4. The push from `old` to `HEAD` returns 0.
  - `test_pre_push_after_a_rebase_still_refuses_an_own_bad_commit` proves R4: the rebase test's steps 1 to 3, then `commit(repo, "not conventional\n\nRefs: #34")`. The push from `old` to `HEAD` returns 1, its stderr contains `not conventional`, and it doesn't contain `m[:7]`.
  - `test_pre_push_after_a_merge_still_refuses_an_own_wrong_ticket_commit` proves R4 for a merge and for a wrong ticket: the merge test's setup, then `w = commit(repo, "feat: misfiled\n\nRefs: #12")` on `34-x`. The push from `old` to `HEAD` returns 1. Its stderr contains `w[:7]`, doesn't contain `m[:7]`, and its last line contains `git fetch`.
  - `test_pre_push_judges_own_commits_when_the_old_tip_is_unknown` proves R5: `branch_with_commit(repo, "34-x", "not conventional\n\nRefs: #34")`, and a push with old remote tip `"1234567890" * 4`, which is no commit. It returns 1 and its stderr contains `not conventional`.
  - `test_pre_push_suggests_a_fetch_for_another_tickets_commit` proves R6: `old = branch_with_commit(repo, "34-x", "feat: a thing\n\nRefs: #34")`, then `commit(repo, "feat: other\n\nRefs: #12")` on the same branch. No remote-tracking ref or local `main` reaches it. The push from `old` to `HEAD` returns 1, and the last line of its stderr contains `git fetch`.
  - `test_pre_push_gives_no_fetch_hint_for_other_problems` proves R7: `old = branch_with_commit(repo, "34-x", "feat: a thing\n\nRefs: #34")`, then `commit(repo, "not conventional\n\nRefs: #34")`. The push from `old` to `HEAD` returns 1, and its stderr doesn't contain `git fetch`. This test passes before the change: it guards against the hint showing too often. It is committed with the red tests but not run as red.
  - `test_pre_push_of_main_still_judges_its_new_commits` proves R1's "unless that is the ref being pushed": on `main`, `old = git rev-parse HEAD` and `remote(repo, "main", old)`, then `commit(repo, "not conventional")`. The push of `refs/heads/main` from `old` to `HEAD` returns 1, and its stderr contains `not conventional`. This test passes before the change: it guards against `base_refs` no longer leaving out the pushed ref. It is committed with the red tests but not run as red.
  - R8 is proven by the existing first-push tests (`test_pre_push_rejects_a_working_commit`, `test_pre_push_passes_tidy_commits`, and those with `ZERO` as the old tip). They stay unchanged.
- **Steps:**
  1. Add the `remote` helper and the ten tests to `tests/test_commits.py`.
  2. Record the red state with the eight tests that prove R1 to R6. They fail today: the six rebase and merge tests because `main`'s or `12-y`'s commit is refused or named, R5 because nothing is checked, and R6 because there is no hint.
  3. Add `WRONG_TICKET` and `is_commit` to `sdlc/commits.py`, and use `WRONG_TICKET` in `check`.
  4. In `sdlc/cli.py`, add `FETCH_HINT` and change `cmd_pre_push` as described in Files.
  5. Run the gate.
  6. Commit message: `fix(pre-push): leave out commits already on main or a remote branch`.

## Changes after the code review

Three rounds of `/code-review` on PR #31 changed what batch 1 built. Batch 1 above is left as it was built. These changes are built too, in three commits, each with its tests seen to fail first where it changed the hook.

- **`fix(pre-push): judge local main's commits on a push to main`:**
  - `sdlc/commits.py`: `base_refs(root, *pushed)` takes every ref the push touches and leaves out a base branch among them. `is_commit` is removed.
  - `sdlc/cli.py`, `cmd_pre_push`: `known = ["--remotes", *commits.base_refs(root, local_ref, remote_ref)]`, then `if remote_sha != commits.ZERO: known += ["--ignore-missing", remote_sha]`. `--ignore-missing` makes `git rev-list` drop an old tip the local repository doesn't have, which is what `is_commit` was for.
  - `sdlc/cli.py`, `FETCH_HINT`: not indented, and reworded to cover an own commit:

    ```python
    FETCH_HINT = (
        "If a commit that names another ticket isn't yours, run `git fetch` and push again. If it is yours, fix its footer."
    )
    ```

  - Test `test_pre_push_of_a_branch_to_main_judges_local_mains_unpushed_commits` proves R9: `old = git rev-parse HEAD` on `main`, `remote(repo, "main", old)`, `commit(repo, "not conventional", "m.txt")`, then `head = branch_with_commit(repo, "34-x", "feat: a thing\n\nRefs: #34")`. The push of `refs/heads/34-x` to `refs/heads/main` from `old` returns 1, and its stderr contains `not conventional`.
- **`fix(pre-push): judge a push to main as a push of main`:**
  - `sdlc/commits.py`: new constant `BASE_REFS = ("refs/heads/main", "refs/heads/master")`, which `base_refs` loops over.
  - `sdlc/cli.py`, `cmd_pre_push`: after the ticket is worked out, `if remote_ref in commits.BASE_REFS: ticket = None`.
  - Tests that prove R10: `test_pre_push_of_a_branch_to_main_passes_commits_for_any_ticket` (the R9 setup with `feat: other\n\nRefs: #12` on local `main`; returns 0) and `test_pre_push_of_a_branch_to_a_new_main_asks_for_no_ticket` (no `origin/main` and a zero old tip, with a `Refs: #12` commit and a commit with no footer on local `main`; returns 0).
  - `test_pre_push_suggests_a_fetch_for_another_tickets_commit` also asserts that the hint doesn't start with a space and contains `fix its footer` (R6).
- **`test(pre-push): pin how a push to a base branch is judged`:**
  - `test_pre_push_of_a_branch_to_a_base_judges_form_but_no_ticket`, run for `main` and `master`, proves R10 and its accepted trade-off. `old = git rev-parse HEAD` and `remote(repo, base, old)`, so the remote has the base branch. `34-x` with one commit `feat: misfiled\n\nRefs: #12`, pushed to `refs/heads/<base>` from `old`, returns 0. With one more commit `not conventional`, the same push returns 1, and its stderr contains `not conventional` and doesn't contain `misfiled`. (A later commit, `test(pre-push): show a push to a base branch is still judged`, gave the test this form.)

## The gate

From `.claude/sdlc.yaml`, in order: `uv run ruff check`, then `uv run pytest -q`. CI also runs `uv run ruff format --check`: run it before the commit too.

## Decisions

- **Recognising the wrong-ticket problem:** **a constant `WRONG_TICKET` in `commits`, shared by `check` and `cmd_pre_push`.** The alternative is to have `check_commit` return structured problems (a kind and a text), which changes every caller for one hint.
- **Where the hint is printed:** **in `cmd_pre_push`, after `_report`.** The alternative, a `hint` argument on `_report`, is a wider change for one caller.
- **The unknown old tip:** **`git rev-list --ignore-missing`, not a separate `is_commit` check.** Batch 1 built `is_commit`. The review showed the option does the same in one git call.
- **A push to a base branch:** **judged with no ticket, by the remote ref's name (`main` or `master`).** The alternative, keeping the local branch's ticket, refuses local `main`'s commits for other tickets on `34-x:main`. A general rule that takes the ticket from the destination for any shared branch is left to #35.
- **One batch:** **the known-refs rule and the hint go in one commit.** They are small, touch the same function, and share the tests' setup. Splitting them would give two commits that each change `cmd_pre_push`.
