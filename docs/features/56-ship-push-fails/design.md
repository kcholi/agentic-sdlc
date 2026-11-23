# ship marks the PR ready after a failed push

Issue #56, tier 2.

## Why and what

The issue: `sdlc issue view 56`.

- **Observed:** when `git push` fails in `sdlc ship`, a warning goes to stderr, then the PR's description is set, the PR is marked ready, the labels are set, `shipped` is printed and the exit code is 0.
- **Expected:** a failed push stops the ship, and the author can run it again.
- **Root cause:** `cmd_ship` in `sdlc/cli.py` checks the push's return code only to print a warning, and goes on to the tracker steps.

**Non-goals:**

- An interruption (Ctrl-C) during the push. It leaves the ticket at `done`, as #57's R6 states for one after the commit. It doesn't mark the PR ready.
- A failed call to GitHub's API after the push. It is still only warned about, with exit 0.
- `--no-push` and the undo of a failed commit (#57) don't change.

## Design

Only the push step of `cmd_ship` changes. Terms: `head` is the commit before ship's own; `made` is `HEAD` just after it.

1. The push runs as now. If it passes, nothing changes.
2. If it fails, ship fetches the branch from the remote's push URL (`git remote get-url --push origin`, then `git fetch -q --no-tags <url> refs/heads/<branch>`). If `made` is `FETCH_HEAD` or an ancestor of it, the push landed although git reported a failure: ship notes it on stderr and goes on as for a push that passed.
3. Otherwise, a failed fetch included, ship undoes its commit, and only its own. `made`'s only parent must be `head`. It writes `status.yaml` back first, then runs `git update-ref HEAD <head> <made>`, which git refuses if `HEAD` has moved since, then unstages `status.yaml` and `summary.md`. If it is refused or interrupted while `HEAD` isn't at `head`, the `done` file is written again, so the file always agrees with the commit. `summary.md`'s content is never touched.
4. Either way it raises `UsageError`, so it exits 1 before any tracker step. Nothing is printed on stdout.

The messages, on stderr:

- Undone: `the push failed (<git's stderr>). The ship was undone: its commit is removed, the ticket is back at `review`, and the PR wasn't touched. Fix the cause, then run `sdlc ship` again.` When the fetch failed for any reason it adds: `Whether the remote has the commit couldn't be checked. If the next push is rejected as a non-fast-forward, look at the remote's branch first.`
- Not undone: `the push failed (<git's stderr>), and the ship's commit couldn't be undone (<why: HEAD isn't that commit on top of the one before it, or git's stderr>). The ticket is at `done` and the PR wasn't touched. Push the branch by hand, then set the PR's description and mark it ready.`
- Landed: `the push reported a failure (<git's stderr>), but the remote has the commit.`

**How it fails:**

- The push landed, but the fetch fails too. The commit is undone, and the next ship's push is rejected as a non-fast-forward. The remote's fetch then works, but its commit has another SHA, so that ship is undone as well. The author finishes by hand: move `summary.md` aside, take the remote's commit (the ticket is `done` there), set the PR's description and mark it ready. The skill says so.
- A hook or another session added a commit on top of ship's: the "not undone" message, and no commit is removed.
- Several push URLs: only the first is asked, so a push that reached some of them is judged by that one. Not handled.
- The unstaging fails, such as on a held `index.lock`: the two files stay staged, as in #57. Running `ship` again stages them afresh.

`docs/design.md` gains one bullet under `ship`: a failed push undoes ship's commit, and the PR isn't touched.

## Decisions

- **D1 (autopilot).** Back to `review`, over staying at `done` with the steps named, because a rejected push often needs a change: a pre-push hook's failure needs a code fix, and a rejected non-fast-forward needs a rebase. Both may need `sdlc review`, which only runs at `review`.
- **D2 (autopilot).** Remove ship's unpushed commit, over a second commit that sets `review` again, or over leaving `status.yaml` changed on top of it. The first leaves noise in the history, and the second blocks `git pull --rebase`. The commit holds only two files, whose contents are kept or restored.
- **D3 (autopilot).** Ask the remote before undoing, over trusting the exit code. Undoing a commit that was published would leave the branch diverged.

## Behaviour

- **R1.** When the push fails, `ship` exits 1 with git's message, doesn't print `shipped`, and calls no tracker command: the description, the ready mark and the labels are left alone.
- **R2.** After R1, `HEAD` is the commit before the ship, `status.yaml` is byte for byte as it was, `summary.md`'s content is kept, and neither is staged. The message names `sdlc ship` as the way to finish.
- **R3.** Once the cause is fixed, `ship` passes: the branch is pushed, the ticket is at `done` and the PR is marked ready.
- **R4.** At tier 0 with no `summary.md`, R1 to R3 hold.
- **R5.** When the push reports a failure but the remote's branch is at ship's commit, or past it, `ship` finishes as for a push that passed, with a note on stderr.
- **R6.** When `HEAD` isn't ship's commit directly on top of the one before it, the failed push removes no commit: `ship` exits 1, the ticket stays at `done`, no tracker command is called, and the message says to push and mark the PR ready by hand.
- **R7.** When the remote can't be reached at all, R1 and R2 hold.
- **R8.** With `--no-push`, and when only GitHub's API fails, `ship` behaves as today: exit 0 and the ticket at `done`.
- **R9.** The ship skill says what a failed push does and what to do next. In autopilot, a failing pre-push check is fixed, within the three attempts the skill already allows. Any other push failure (network, authentication, a non-fast-forward) is a stop: ask the author.
- **R10.** When the undo is interrupted or refused, `status.yaml` agrees with `HEAD`: `review` if ship's commit was removed, `done` if it wasn't.

## Plan

### Batch 1: a failed push stops the ship

- **Mark:** red-first. R8 holds today, so its tests aren't given to `sdlc batch red`. The commit is marked breaking, as `skills/**` is a breaking path.
- **Files:** `sdlc/cli.py`, `skills/ship/SKILL.md`, `docs/design.md`, `tests/test_build.py`, `tests/test_tier_zero.py`
- **Tests:**
  - `tests/test_build.py::test_ship_is_undone_when_its_push_fails` (R1, R2, R3): a bare `origin` whose `pre-receive` hook rejects, then allows
  - `tests/test_tier_zero.py::test_ship_at_tier_zero_is_undone_when_its_push_fails` (R4)
  - `tests/test_build.py::test_ship_goes_on_when_the_push_landed_despite_its_failure` (R5), for a remote at ship's commit and for one past it
  - `tests/test_build.py::test_ship_removes_no_commit_when_another_is_on_top_of_its_own` (R6, R10), once for a `post-commit` hook that adds a commit, which the parent check stops, and once for a `pre-push` hook that adds one and fails, which `update-ref`'s old value stops. Both check that the added commit is still there
  - `tests/test_build.py::test_ship_interrupted_in_its_undo_agrees_with_head` (R10), interrupted before and after `update-ref`
  - `tests/test_build.py::test_ship_is_undone_when_the_remote_cannot_be_reached` (R7)
  - `tests/test_build.py::test_ship_pushes_and_goes_on_when_only_github_fails` (R8), with `tests/test_build.py::test_ship_goes_on_when_github_is_unreachable`, which exists and covers `--no-push`
  - `tests/test_build.py::test_the_ship_skill_says_what_a_failed_push_does` (R9)

## Review

Reviewer: 7 findings (0 blockers, 4 majors, 3 nits), 2026-11-24
