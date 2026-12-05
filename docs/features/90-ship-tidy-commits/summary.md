# Summary: Ship folds the ticket's bookkeeping into one commit

Issue #90. As of 2026-12-05.

## What was built

- **Batch 1, the fold:** a new module, `sdlc/history.py`, rebuilds the branch's own commits with git plumbing and never touches the working tree or the index. Each commit that changes code keeps its message, author and date, without its changes to the ticket's folder. Commits that change only the folder are dropped, and one last `docs: record the ticket's documents` commit holds the folder, with an `Accepted:` footer for each accepted artifact. The new tip's tree is the old one's, so the review's patch id is unchanged. The branch moves in one `update-ref` that refuses if the branch moved meanwhile.
- **Batch 2, ship:**
  - `sdlc ship` folds the branch after its summary commit and pushes it with `--force-with-lease`, taking the lease sha from `ls-remote`.
  - Before writing anything, it refuses a merge commit in the range, and a remote branch with commits that the local branch lacks.
  - A failed fold or push undoes ship's commit. The undo only moves the branch from ship's own tip back to the tip before ship.
  - A new setting, `ship_tidy`, is true by default; set it to false to keep the old behaviour.
- **Batch 3, documents:** the ship skill, `docs/design.md` (the rule on rewriting pushed commits, the audit trail and the settings), the build module's docstring, and version 0.9.0.
- **Review fixes (two commits):**
  - `--no-push` checks its lease too, and works offline.
  - When an earlier ship's push did land, ship recognises it and says to reset to it.
  - The fold is skipped when a rebuilt commit would fail the pre-push hook.
  - An interrupt during the fold undoes ship, or, if it can't, says what to run.
  - Commit messages and author names are copied as bytes, with their encoding.

## What changed from the design

- **R2:** rebuilt commits always name their encoding, the original's or UTF-8, and copy the message and author as bytes.
- **R4:** `history.docs_message` builds the docs commit's message from `status.yaml`, so ship and the tests share one wording. The design named only `fold`'s `message` parameter.
- **R5:** the ship-level test's first branch touched the folder in its code commit, so folding it was right. The test now starts from a folder that came with the base. It passes without the code, as a guard of today's push, so it was left out of the red step.
- **R8:** a remote that moves during the push is refused by the server with or without a lease. So the test checks that the refused push was of the folded branch, not that the lease caused the refusal.
- **R10:** the "old tip" printed is the tip with ship's own commit, before the fold. The red test compared it with the tip before ship, and was corrected.
- **R12:** the red test expected `docs: ship the tier-0 work`, but its fixture writes `summary.md`, so ship's commit is `docs: summary of the work`. Corrected.
- **R13:** the fold is also skipped, with a note, when a commit it keeps would fail the pre-push hook's message check once rebuilt, such as one made on GitHub. The design said the hook's verdicts stay the same, which holds only for commits the hook already judged.
- **R14, with `--no-push`:** the lease is the tracking ref, or origin's tip when there is none, and it is checked against HEAD as on a push. An unreadable origin is a note there, not a refusal.
- **R14, an earlier ship:** a remote tip that is this ticket's earlier folded ship, with the same code as HEAD, is named as such, with the reset to run, instead of "merge or rebase".
- The fold check runs before the review check, which would otherwise report a merge as a changed diff.
- When a hook puts a commit on top of ship's own, ship skips both the fold and the undo, so another's commit is never dropped. Ship already skipped the undo in that case.
- `tests/test_hooks.py` and `tests/test_githooks.py` name the plugin's version, so they move to 0.9.0 with it.

## Flags

- **Breaking:** `sdlc ship` now rewrites the ticket's pushed branch and force-pushes it with a lease, unless `ship_tidy: false`. Anyone else with the branch checked out must reset to the remote's after a ship. Opting out needs sdlc 0.9.0 wherever the settings are read, or `sdlc_version: 0.9.0` in the file. The ship skill's text changed.
- **The design's review:** 9 findings (5 majors, 4 nits), all accepted and folded into the design before acceptance.
- **Declined in the code review:** the nit "check only when the sdlc pre-push hook is installed". The skip is conservative: a project without the hook would usually still be refused by its CI's commit check, so skipping the fold there costs only bookkeeping commits.
- **Not followed:** the re-review's nit that the design's text and `fold`'s guard disagree. `fold` returns None when the last commit is the only folder-only one, as the design's R5 example describes. The function's docstring now says so, and the design's wording is left as accepted.
- **Security review:** no findings.
- **This PR is not shipped with its own fold:** the `sdlc` running this ship is the main checkout's, at 0.8.0, which doesn't fold. So this branch keeps its bookkeeping commits.
- No bypasses, and no automatic acceptance.

## Evidence

On the final commit, before this summary:

```text
$ prek run --all-files --hook-stage pre-commit
(no checks at this stage)
$ prek run --all-files --hook-stage pre-push
sdlc pre-push............................................................Passed
uv run ruff check........................................................Passed
uv run ruff format --check...............................................Passed
uv run pytest -q.........................................................Passed
$ uv run pytest -q
1257 passed, 3 skipped in 66.69s (0:01:06)
```
