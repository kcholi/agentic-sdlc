# Plan: start a ticket's branch from a fresh `origin/main`

Issue #32. As of 2026-11-16.

`sdlc start` branches from local `main`, which only moves when someone pulls it, so a new ticket can start from an old `main`. The fix is to fetch and branch from `origin/main` with `--no-track`, falling back to local `main` or `master` when there is no remote or the fetch fails. One batch.

## What was found

- `sdlc start` (`cmd_start`, [sdlc/cli.py](../../../sdlc/cli.py)) takes `base = args.base or worktree.default_base(root)` and passes it to `worktree.create` (a worktree) or `worktree.create_branch` (the main checkout). Both run plain `git worktree add -b` / `git switch -c` with that base.
- `default_base` is also used by `cmd_pr` (`sdlc pr`) as the PR's **base branch name** on GitHub. That must stay a branch name (`main`), never `origin/main`, so `default_base` must not change. The fetched start point is a new, separate function.
- Git only sets an upstream automatically when the start point is a remote-tracking ref (`origin/main`). Without `--no-track` the new branch would track `origin/main`, and triage's first `git push -u origin <branch>` would be needed to fix that. `--no-track` leaves no upstream until that push.
- An explicit `--base <branch>` (used to carry an old branch's commits over) is the author's choice. It is not fetched or rewritten; it only gets `--no-track`.
- The triage skill describes `--base` but not where the default branch comes from, so it needs no change. (Changing a file under `skills/**` would also need a breaking-marked commit.)
- Tests: `repo` fixture in [tests/conftest.py](../../../tests/conftest.py) makes a repo with no remote. `tests/test_worktree.py` already has `sdlc(...)` for `start` and `git(...)`.

## Batches

### Batch 1: fetch and branch from `origin/main`

- **Mark:** red-first
- **Files:**
  - `sdlc/worktree.py`: add `start_point(root, base)`. Add `--no-track` to the `git worktree add` in `create` and to the `git switch -c` in `create_branch`. `default_base` is unchanged.
  - `sdlc/cli.py`: in `cmd_start`, when `--base` is not given, set `base` from `worktree.start_point(root)` and print its warning to stderr; when it is, use it as is. The `branch: ... (from {base})` line then shows the real start point.
  - `tests/test_worktree.py`: the tests below.
- **Tests** (all in `tests/test_worktree.py`):
  - `test_start_branches_from_the_fetched_origin_main` proves "the base is the freshly fetched `origin/main`": a bare remote, a clone whose local `main` is behind it (the remote has one more commit). After `sdlc start`, `git merge-base --is-ancestor` shows the new branch contains the remote's newest commit, and `HEAD` equals `origin/main`.
  - `test_start_leaves_no_upstream_until_the_first_push` proves "no upstream": in the same setup, `git rev-parse --abbrev-ref @{upstream}` fails on the new branch.
  - `test_start_in_a_worktree_also_branches_from_origin_main` proves both paths (`create` and `create_branch`) behave the same: the same setup with `worktrees.mode: always`.
  - `test_start_without_a_remote_branches_from_local_main` proves the no-remote fallback: the plain `repo` fixture; the branch starts at local `main`, with no warning.
  - `test_start_warns_and_uses_local_main_when_the_fetch_fails` proves the failed-fetch fallback: a remote that exists but whose URL is made invalid after cloning; `sdlc start` still succeeds from local `main` and stderr has a warning that names the failed fetch.
  - `test_start_with_an_explicit_base_does_not_fetch` proves `--base` is left alone: the branch starts at the named branch even when `origin/main` is ahead.
- **Steps:**
  1. In `worktree.py`, write `start_point(root: Path) -> tuple[str, str | None]`:
     - `name = default_base(root)`. If `name` is not `main` or `master`, or there is no `origin` remote (`git remote get-url origin` fails), return `(name, None)`.
     - Run `git fetch origin <name>`. If it fails, return `(name, "warning: could not fetch origin, so the branch starts from local `<name>`, which may be stale: <git's stderr, one line>")`.
     - If `origin/<name>` does not exist as a ref after the fetch (`rev-parse --verify --quiet refs/remotes/origin/<name>`), return `(name, None)`.
     - Otherwise return `(f"origin/{name}", None)`.
  2. Add `"--no-track"` to the two git commands, before the base argument.
  3. In `cmd_start`: `if args.base: base, warning = args.base, None; else: base, warning = worktree.start_point(root)`; print the warning to stderr when it is not `None`.
  4. Write the tests first and see them fail, then the code.

## The gate

From `.claude/sdlc.yaml`, in order: `uv run ruff check`, then `uv run pytest -q`. Nothing is added.

## Decisions

- **Fetch only `origin`, and only the one branch** (`git fetch origin +refs/heads/main:refs/remotes/origin/main`, with an explicit refspec, so `origin/main` is updated even in a single-branch clone or one with a custom fetch refspec). The alternative, fetching every remote, is slower and touches branches the work doesn't need.
- **The fetch can't prompt or hang**: `GIT_TERMINAL_PROMPT=0` and a 30-second timeout, and a timeout counts as a failed fetch. The warning carries all of git's error text.
- **The "branch already exists" check runs before the fetch**, so a start that must fail doesn't wait on the network.
- **A failed fetch warns and goes on**, as the issue says. The alternative, refusing to start, would block work offline.
- **`--no-track` is on for an explicit `--base` too**, so every branch `sdlc start` makes has no upstream until its first push.
- **No change to the triage skill**, for the reason under "What was found".
