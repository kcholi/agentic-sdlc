# Ship folds the ticket's bookkeeping into one commit

Issue #90, tier 2.

## Why and what

See #90. A ticket's branch collects a commit for each step the process records: triage, each acceptance of the design, the review record, the summary. Each build batch's commit also carries a line of `status.yaml`. A tier-2 ticket such as #86 lands 10 commits, 5 of them bookkeeping only, and every code commit's diff shows a stray `status.yaml` hunk.

Outcome: when `sdlc ship` passes, the branch holds the code commits as they were, without the ticket folder's changes, and one `docs:` commit with the ticket's folder in its final form. The branch is then pushed with `--force-with-lease`.

Non-goals:

- Code commits are not merged together, reordered or reworded. The build's tidy already makes each batch one commit.
- No change to how the author merges the PR.
- No change to `sdlc tidy` or `batch green`. They still never rewrite pushed commits.
- A branch stacked on another ticket's branch is out of scope. Its range would hold the other ticket's commits.

## Design

### The rewrite

A new module, `sdlc/history.py`, stdlib only, works with git plumbing and never touches the working tree or the index:

```python
@dataclass(frozen=True)
class Folded:
    old: str  # the branch's tip before the rewrite
    new: str  # its tip after
    kept: int  # code commits rebuilt
    dropped: int  # bookkeeping commits folded into the docs commit


class HistoryError(RuntimeError):
    """The branch can't be folded, or the fold failed and the branch is as it was."""


def check(root: Path, base: str) -> None:
    """Raise HistoryError when the branch can't be folded: a detached HEAD, or a merge in the range."""


def fold(root: Path, folder: Path, base: str, message: str) -> Folded | None:
    """Rebuild the branch's own commits with the folder's changes in one last commit.

    None when there is nothing to fold.
    """
```

**The range** is `git rev-list --reverse HEAD --not <base> <each local base branch>`, with the local base branches from `commits.base_refs`. So commits that a local `main` holds and `origin/main` doesn't are left alone. The oldest commit's parent is the starting point.

For each commit in the range, oldest first:

1. Its new tree is its own tree with the ticket's folder replaced by the folder as it is at the starting point, which is usually absent. That uses a temporary index file (`GIT_INDEX_FILE`), with `read-tree`, then `rm --cached -r` of the folder and `read-tree --prefix` of the starting point's folder, then `write-tree`.
2. If every change the commit made is inside the folder, it is dropped.
3. Otherwise it is rebuilt with `commit-tree` on the new parent. Its message, author name, email and date are copied, so `Departure:` lines and `Refs:` footers are kept. The committer is the current user, as in a rebase. When `commit.gpgsign` is true, `-S` is passed.

Last comes one commit whose tree is the old tip's own tree, with `message`. So the new tip's tree is the old tip's tree, byte for byte. Then the diff against the base, the review's patch id and the working tree are all unchanged. `fold` checks that the two trees are equal before it moves the branch.

The branch moves with `git update-ref refs/heads/<branch> <new> <old>`, which refuses if the branch moved meanwhile. Before that, nothing has changed, because the new commits are only loose objects. The old tip stays in the branch's reflog.

`fold` returns None, without changing anything, when no commit but the last touches the folder and none is folder-only. That is a guard: a branch made by triage always has a folder-only commit.

It raises `HistoryError` for what `check` refuses, and when a git step fails. On every refusal, the branch is as it was.

### The docs commit's message

`docs: record the ticket's documents`, then one `Accepted: <artifact>` footer for each artifact in `status.yaml`'s `accepted`, then the `Refs:` footer. So `git log --grep '^Accepted: design$'` (`accept.acceptance_commit`) still finds it, as `docs/design.md`'s audit trail requires.

### Ship

When `ship_tidy` is true (D1), `cmd_ship` checks all of the following before it writes anything, after its existing checks. Each refusal leaves the ticket at `review` with nothing written.

- `review.base` finds a base. Without one, the fold is skipped with a note on stderr, and ship goes on as today (R12).
- `history.check` passes (R6).
- Unless `--no-push`: the remote's tip of the branch, read with `git ls-remote` as `_landed` does, is absent or an ancestor of `HEAD`. A remote with commits the branch lacks is refused: "the remote's branch has commits this one doesn't: merge or rebase them first" (R14). If `ls-remote` fails, ship refuses with its error. That sha is kept as the lease.

Then ship makes its summary commit as today, and runs `history.fold`. It prints one line:

```
tidied: <kept> code commit(s) kept, <dropped> bookkeeping commit(s) folded into one; the old tip is <sha>
```

**A fold that fails** after the summary commit goes through `_undo_ship`. This is the undo that `_settle_failed_push` does today, split out:

- put `status.yaml`'s bytes back;
- move the branch from `made` back to `head` with `update-ref`;
- unstage ship's files.

Its message names the fold, not a push. Ship then exits non-zero at `review`, with `summary.md` kept (R13).

**The push.** When fold returned None, or the remote has no branch, the push is a plain push as today. When it folded and the remote has the branch:

```
git push -q -u --force-with-lease=refs/heads/<branch>:<lease sha> origin refs/heads/<branch>
```

The `sdlc pre-push` hook judges the rebuilt commits as unpushed ones: the same messages and the same paths outside the folder, so the same verdicts. It has no fast-forward check.

**A failed push** goes through `_settle_failed_push` as today, with the undo from `_undo_ship`. It undoes in two cases:

- the branch is still at `made`;
- the branch is already at `head`, because a hook removed ship's work.

Otherwise it can't undo. Its message then gives the push the author runs by hand. After a fold, that is the `--force-with-lease` command above with the lease sha, not a plain push (R15).

**`--no-push`** still folds, locally. After a fold it prints that push command too, since a plain push of the folded branch would be rejected.

### The setting

`ship_tidy` is a new key in `config.DEFAULTS`, true by default. `config.load` refuses a value that isn't a bool, as for `require_ticket`. In `templates/sdlc.yaml` it is a commented-out line with a comment. Opting out, `ship_tidy: false`, needs sdlc 0.9.0 everywhere the settings are read, or `sdlc_version: 0.9.0` in the file so that older readers ignore it. The template's own `sdlc_version` hint stays as it is.

### Documents

- `docs/design.md`, Commits: pushed commits are rewritten in two places, the rebase onto main and ship's fold. Both push with a lease. The audit-trail section says the acceptance footers live on the docs commit after ship.
- `sdlc/build.py`'s docstring: "pushed commits are never rewritten" becomes "the build never rewrites pushed commits".
- `skills/ship/SKILL.md`, section 4, covers:
  - what the fold does, and its refusals (a merge in the range, a remote with commits the branch lacks);
  - the forced manual push;
  - the case where an earlier push landed: reset the branch to the remote's tip (`git reset --keep origin/<branch>`) after moving `summary.md` aside, instead of pulling, which would merge the unfolded history back in.
- `.claude-plugin/plugin.json` and `sdlc/__init__.py`: version 0.9.0, because ship's behaviour and a settings key change.

## Decisions

- **D1.** Fold by default, with an opt-out setting `ship_tidy`, over folding with no setting. Folding force-pushes a branch that others may have checked out, and a project may not want that. The author chose this.
- **D2.** Refuse a branch that holds a merge commit, over rebuilding it as a linear history. Rebuilding a merge's tree as one commit would put main's changes into the branch's diff. The author rebases onto main first, which the process already allows.
- **D3.** Rebuild with plumbing (`commit-tree` and a temporary index) over `git rebase -i` with a scripted todo list. The plumbing never touches the working tree, can't stop halfway on a conflict, and needs no editor.
- **D4.** Put the docs commit last, over first. Its content includes the summary, which describes code that comes before it. Last also makes the tree check exact: the new tip's tree is the old tip's.
- **D5.** Fold every tier's folder, tier 0 included, over tiers 1 and 2 only. A tier-0 branch also has a triage commit.
- **D6.** Take the lease from `ls-remote` and require it to be an ancestor of `HEAD`, over the remote-tracking ref alone. A background fetch can move the tracking ref onto a collaborator's commit, and a lease on it would then overwrite that commit.
- **D7.** Check what can be refused before ship's commit, over refusing after it and undoing. Most refusals then leave nothing to undo.

## Behaviour

- **R1.** After `sdlc ship`, the branch's own range holds each commit that changed something outside the ticket's folder, in order, followed by one `docs:` commit. No other commit is in the range.
- **R2.** Each kept commit has its original message, author name, email and date, and the same changes outside the folder. It changes nothing inside the folder.
- **R3.** The new tip's tree equals the old tip's tree. The working tree, the index and the recorded review patch id are unchanged, so `_check_review` still passes after the fold.
- **R4.** The docs commit's message is `docs: record the ticket's documents`, with one `Accepted: <artifact>` footer for each accepted artifact and the `Refs:` footer. `accept.acceptance_commit(root, "design")` finds it.
- **R5.** A branch with nothing to fold, meaning no folder-only commit and no folder change before the last commit, is left as it is, and ship pushes it without force. This is a guard: triage never makes such a branch.
- **R6.** A range with a merge commit, or a detached `HEAD`, is refused with a message that names the cause. Ship refuses before it writes anything: the ticket stays at `review`, and the branch is unchanged.
- **R7.** When the branch moves between the start of the fold and its `update-ref`, the fold fails and the branch stays where the other writer put it.
- **R8.** After a fold, ship pushes with `--force-with-lease`, giving the sha read from `ls-remote`. A remote that moved after that read refuses the push, and ship undoes itself: the branch is back at its pre-ship tip, `status.yaml` is back at `review`, and `summary.md` is kept.
- **R9.** With `ship_tidy: false`, ship makes its commit and pushes as before, with no fold and no forced push. A `ship_tidy` that isn't true or false is refused by `config.load`.
- **R10.** Ship prints the `tidied:` line with the counts and the old tip's sha after a fold.
- **R11.** A commit that changes both code and the folder keeps its code changes and loses its folder changes. The folder's final content is in the docs commit.
- **R12.** When `review.base` finds no base branch, ship skips the fold with a note on stderr and pushes as before.
- **R13.** When the fold fails after ship's commit (a git step fails, or R7), ship undoes its commit as on a failed push, says the fold failed, and exits non-zero at `review` with `summary.md` kept.
- **R14.** When the remote's branch holds a commit that `HEAD` doesn't, ship refuses before it writes anything and says to merge or rebase it first. This holds even when the remote-tracking ref has already fetched that commit.
- **R15.** When a failed push can't be undone after a fold, and after `--no-push` with a fold, ship's message gives the `--force-with-lease` push with the lease sha.
- **R16.** Commits that a local base branch holds are outside the range and are not rebuilt.

## Plan

### Batch 1: the fold

- **Mark:** red-first
- **Files:** `sdlc/history.py`, `tests/test_history.py`
- **Tests:**
  - `tests/test_history.py::test_fold_keeps_code_commits_and_folds_bookkeeping` (R1)
  - `tests/test_history.py::test_kept_commits_keep_message_author_and_date` (R2)
  - `tests/test_history.py::test_tip_tree_and_patch_id_are_unchanged` (R3)
  - `tests/test_history.py::test_docs_commit_carries_acceptance_footers` (R4)
  - `tests/test_history.py::test_nothing_to_fold_returns_none` (R5)
  - `tests/test_history.py::test_merge_commit_is_refused` (R6)
  - `tests/test_history.py::test_detached_head_is_refused` (R6)
  - `tests/test_history.py::test_branch_moved_meanwhile_is_left_alone` (R7)
  - `tests/test_history.py::test_mixed_commit_loses_only_its_folder_changes` (R11)
  - `tests/test_history.py::test_local_base_commits_are_not_rebuilt` (R16)

### Batch 2: ship folds and pushes with a lease

- **Mark:** red-first
- **Files:** `sdlc/cli.py`, `sdlc/config.py`, `templates/sdlc.yaml`, `tests/test_ship_fold.py`, `tests/test_config_and_lookup.py`, `tests/test_build.py`, `tests/test_review.py`, `tests/test_tier_zero.py`
- **Existing tests:** the ship tests in `tests/test_build.py` (`at_review` and the tests on it), `tests/test_review.py` and `tests/test_tier_zero.py` pin the unfolded path, including the hook-driven undo cases. Their fixtures write `ship_tidy: false`, so they keep pinning it unchanged. The folded path gets its own tests below.
- **Tests:**
  - `tests/test_ship_fold.py::test_ship_folds_the_branch` (R1, R10)
  - `tests/test_ship_fold.py::test_ship_review_check_holds_after_fold` (R3)
  - `tests/test_ship_fold.py::test_ship_refuses_a_merge_before_writing` (R6)
  - `tests/test_ship_fold.py::test_forced_push_refused_by_a_moved_remote_undoes_ship` (R8)
  - `tests/test_ship_fold.py::test_plain_push_when_nothing_folded` (R5)
  - `tests/test_ship_fold.py::test_setting_off_keeps_the_history` (R9)
  - `tests/test_ship_fold.py::test_no_base_skips_the_fold` (R12)
  - `tests/test_ship_fold.py::test_failed_fold_undoes_ship` (R13)
  - `tests/test_ship_fold.py::test_fetched_collaborator_commit_is_refused` (R14)
  - `tests/test_ship_fold.py::test_manual_push_after_fold_is_forced_with_lease` (R15)
  - `tests/test_config_and_lookup.py::test_ship_tidy_defaults_to_true_and_must_be_bool` (R9)

### Batch 3: documents and version

- **Mark:** none. Prose and a version number; the existing template and version tests cover them.
- **Files:** `docs/design.md`, `sdlc/build.py`, `skills/ship/SKILL.md`, `.claude-plugin/plugin.json`, `sdlc/__init__.py`

## Risk and revert

A fold rewrites a pushed branch. Anyone else with that branch checked out must reset to the remote's. The old tip stays in the reflog of the checkout that shipped: `git update-ref refs/heads/<branch> <old tip>`, then a push with lease, restores it. Reverting this ticket stops future folds but doesn't restore branches that were already folded. They need nothing, as their content is the same.

## Review

Reviewer: 9 findings (0 blockers, 5 majors, 4 nits), 2026-12-05
