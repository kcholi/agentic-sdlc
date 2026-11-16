# Intent: pre-push refuses commits already on main after a rebase

Issue #29. As of 2026-11-16.

## Problem

The `sdlc` pre-push hook (`cmd_pre_push` in `sdlc/cli.py`) checks each commit a push sends. A commit must be well formed, and its `Refs:` footer must name the branch's ticket. The hook is meant to judge only the branch's own commits.

It picks those commits in two ways:

- **First push of a branch** (the remote has no such branch yet): every commit on the local branch, except those reachable from a remote-tracking ref (`origin/*`) or from local `main` or `master` (`commits.base_refs`). Commits that came from `main` are left out.
- **Push to a branch already on the remote:** every commit between the remote's old tip and the new local tip (`<remote_sha>..<local_sha>`). Nothing else is left out.

The second way breaks when the branch has caught up with a newer `main`. After a rebase onto `main`, or a merge of `main` into the branch, that range holds `main`'s new commits too. Their footers name their own tickets, so the hook refuses them:

```
- bbd8e47 docs: summary of the work: the `Refs:` footer doesn't name this branch's ticket, #23
```

This happened twice on PR #28 (ticket #23). Each time, the branch was right, and the only way to push was `git push --no-verify`, which skips every check the hook makes. Any ticket that has to catch up with `main` hits it. Long tier 2 and tier 3 tickets are the most likely to.

## Proposed outcome

- A push to a branch that is already on the remote leaves out the same commits as a first push: anything reachable from a remote-tracking ref or from local `main` or `master`. One rule covers both cases.
- After a branch is rebased onto a fetched `main`, or has `main` merged into it, `git push --force-with-lease` (or a plain push, for a merge) passes the hook, provided the branch's own commits are well formed.
- A badly formed commit of the branch's own is still refused, whether or not the branch also caught up with `main`.
- When the local copy of `main` is stale (main moved on the remote and wasn't fetched), its new commits can't be told apart from the branch's own, so the hook still refuses them. If a refused commit's footer names a different ticket, the message also suggests running `git fetch` and pushing again.

## Affected users and systems

- Authors and Claude sessions that push a ticket branch after catching up with `main`.
- `cmd_pre_push` in `sdlc/cli.py`, and possibly `commits_in` and `base_refs` in `sdlc/commits.py`.
- The pre-push tests in `tests/test_commits.py`.

## Constraints

- What the hook checks in a commit doesn't change: the form of the message, the footer, working commits. Only which commits it checks changes.
- The hook makes no network calls. It judges with the refs the local repository already has.
- Pushes that pass today still pass, and the existing pre-push tests still hold. That includes a push of `main` itself, tags, deletions and the `require_ticket` checks on the branch name. One exception: when the old remote tip isn't a commit in the local repository, the hook today checks nothing and passes. After this change it judges the branch's own commits, so a badly formed one is refused.
- CI's `sdlc commit-check --range "origin/$BASE_REF..$HEAD_SHA"` already checks only the branch's own commits. It doesn't change.
- Out of scope: tier-0 routing in `sdlc next` and `sdlc ship` (#30), and fetching from inside the hook.

## Open questions

None.
