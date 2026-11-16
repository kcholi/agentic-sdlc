# Spec: pre-push refuses commits already on main after a rebase

Issue #29. As of 2026-11-16. Answers [intent.md](intent.md).

## Summary

The pre-push hook uses one rule to pick the commits it judges, for every pushed branch: the commits on the new local tip that aren't already known. A commit is known when it is reachable from a remote-tracking ref, from local `main` or `master`, or, for a branch already on the remote, from the old remote tip. A push straight to `main` or `master` is judged as a push of that branch, with no ticket. Today a branch already on the remote uses only the old tip, so `main`'s commits slip in after a rebase or a merge. When a refused commit's footer names another ticket, the hook adds a hint: fetch and push again if the commit isn't the author's, or fix its footer if it is.

## Approach

### Terms

- **Pushed branch:** a line of git's pre-push input whose local ref is under `refs/heads/`. Git gives four fields per line: local ref, local tip, remote ref and old remote tip. The old remote tip is forty zeros when the remote has no such branch yet (a first push).
- **Known commit:** a commit the push doesn't answer for, because it is already reachable from one of the known refs below.
- **Own commit:** a commit reachable from the local tip that isn't a known commit. The hook judges only own commits, as it does today, with `commits.check_commit`.

### The known refs

For each pushed branch, `cmd_pre_push` in `sdlc/cli.py` builds one list of known refs:

1. `--remotes`: every remote-tracking ref, such as `origin/main` and `origin/<branch>`.
2. The local base branches from `commits.base_refs`: `refs/heads/main` and `refs/heads/master` if they exist, except a ref the push touches. That is the local ref being pushed, and the remote ref it is pushed to: on `git push origin 34-x:main`, local `main` is not a known ref, because its unpushed commits are about to reach the remote `main`.
3. The old remote tip, when it is not forty zeros and is a commit in the local repository.

The own commits are then `commits_in(root, local_tip, "--not", *known)`. This replaces the separate `<old tip>..<local tip>` range. Items 1 and 2 are exactly what a first push uses today, so a first push doesn't change.

Set aside:

- **A range from the merge-base with `main`:** it needs the default branch's name, and it doesn't leave out commits from another remote branch that this branch merged.
- **Skipping commits whose footer names another ticket:** it would let a branch push its own wrongly ticketed commit.

### The old remote tip is not in the local repository

This happens after a force-push over commits that were pushed from somewhere else and never fetched. `git rev-list` fails on an unknown commit, `commits._git` turns the failure into empty output, and today the hook checks nothing and passes. With this change, the hook leaves the unknown tip out of the known refs and still judges the own commits against items 1 and 2. It does so by passing the old tip to `git rev-list` after `--ignore-missing`.

### A push to a base branch

When the remote ref is `refs/heads/main` or `refs/heads/master`, the hook judges the own commits with no ticket, whatever the local branch is called. This is how `git push origin main` is already judged: a base branch holds commits for many tickets. Without it, `git push origin 34-x:main` would refuse local `main`'s commits for other tickets against #34. The form of each commit is still checked.

Accepted: on this push form, an own commit of the ticket branch with a missing or wrong `Refs:` footer passes.

### The fetch hint

The refusal for a footer that names the wrong ticket comes from `commits.check` and reads "the `Refs:` footer doesn't name this branch's ticket". When at least one problem in the hook's report is of that kind, the report ends with one more line: if a commit that names another ticket isn't the author's, run `git fetch` and push again, and if it is, fix its footer. The hook can't tell the two cases apart, so the hint covers both. The hint is a separate line after the list of problems, not indented, and not a problem itself. Only `pre-push` adds it. `commit-check`'s output doesn't change.

## Requirements

- **R1.** For a push to a branch already on the remote, the hook judges only the commits reachable from the new local tip and not reachable from the old remote tip, from any remote-tracking ref, or from local `main` or `master` (unless that is the ref being pushed or the remote ref it is pushed to).
- **R2.** A branch already on the remote, rebased onto a newer `main` whose commits are on `origin/main` and name other tickets, passes the hook when its own commits are well formed.
- **R3.** A branch already on the remote, with a newer `main` merged into it, passes the hook when its own commits are well formed. `main`'s commits are on `origin/main` and name other tickets.
- **R4.** In the cases of R2 and R3, an own commit that is badly formed or names the wrong ticket is still refused, and the commits from `main` aren't named in the report.
- **R5.** When the old remote tip is not a commit in the local repository, the hook judges the commits reachable from the new local tip and not reachable from any remote-tracking ref or from local `main` or `master`. It doesn't pass by checking nothing.
- **R6.** When the hook refuses at least one commit because its `Refs:` footer doesn't name the branch's ticket, its report ends with a line, not indented, that suggests running `git fetch` and pushing again, or fixing the footer of an own commit.
- **R7.** When no refused commit has that problem, the report has no fetch hint.
- **R8.** A first push (old remote tip forty zeros) of a branch under its own name judges the same commits as before this change.
- **R9.** A push of a ticket branch to `main` or `master` judges the commits that only local `main` or `master` has.
- **R10.** A push to `main` or `master` is judged with no ticket, whatever the local branch is called. No commit in it is refused for its `Refs:` footer.

## Failure handling

- **Stale local `main`:** `main`'s new commits aren't known, so they are judged as own commits and refused for their footers. When a refused commit's footer names another ticket, R6 adds the fetch hint. A stale commit with no `Refs:` footer is refused as "no ticket" and gets no hint. This is accepted: the intent asks for the hint only when a footer names a different ticket. The hook doesn't fetch.
- **Unknown old remote tip:** R5.
- **No remote-tracking refs and no local `main` or `master`:** the known refs are only the old remote tip, if it is known, so the hook behaves as it does today.
- **`git rev-list` fails for another reason:** unchanged. `commits_in` returns no commits, and the hook passes having checked nothing. One such reason is a remote-tracking ref that points at a missing object, as can happen after a gc in a partial clone. Today only a first push reads remote-tracking refs. After this change every push does, so that case now reaches every push. This is accepted: it needs a broken repository, and the fix, treating a failed `rev-list` as a refusal, is outside this ticket.

## Testing

All tests are in `tests/test_commits.py` and drive `sdlc pre-push` with a hand-written input line, as the existing pre-push tests do. Remote-tracking refs are made with `git update-ref refs/remotes/origin/<name> <sha>`. No real remote is needed.

- **R1, R2:** a ticket branch whose old tip is pushed, then `main` gains a commit for another ticket that is also on `origin/main`, then the branch is rebased onto it. The hook passes.
- **R1:** the same rebase with no `origin/main` ref, so only local `main` knows `main`'s commit. The hook passes. A second test merges a commit that only a remote-tracking ref of another ticket's branch knows. The hook passes.
- **R3:** the same, with `main` merged into the branch instead of a rebase.
- **R4:** R2's setup with one more own commit that is badly formed, and R3's setup with one more own commit that names another ticket. The hook refuses each, and the report doesn't name `main`'s commit.
- **R5:** an old remote tip that is forty hex digits but not a commit, with one badly formed own commit. The hook refuses it.
- **R6:** a pushed branch that holds a commit for another ticket, which no remote-tracking ref and no local `main` or `master` reaches. This is how a stale fetch looks to the hook. The hook refuses that commit, and the report ends with the fetch hint, which isn't indented and names the footer fix.
- **R7:** a badly formed own commit with a correct footer. The report has no fetch hint.
- **R1, pushed ref:** a push of `main` itself, from a known old tip, still judges its new commits: local `main` is not a known ref for that push.
- **R8:** the existing first-push tests stay unchanged and pass.
- **R9:** `origin/main` at the first commit, a badly formed commit on local `main`, and branch `34-x` on top. A push of `34-x` to `refs/heads/main` refuses the badly formed commit.
- **R10:** the same with a well-formed commit for #12 on local `main`: the push passes. A second test pushes to a `main` the remote doesn't have, with commits on local `main` that name another ticket and no ticket: the push passes. A third, for `main` and for `master` already on the remote, pushes a ticket branch whose own commit names another ticket: the push passes. With one more own commit that is badly formed, the push is refused for that commit only.

## Out of scope

- Tier-0 routing in `sdlc next` and `sdlc ship` (#30).
- Fetching from inside the hook.
- `sdlc commit-check` and CI's range. They already judge only a branch's own commits.
- What `check_commit` checks in a commit.
- A push whose local ref isn't a branch name, such as `git push origin HEAD:main`: none of its commits are judged, as before (#35).
- Which ticket a push is judged against when the local and remote names differ in other ways, such as a push to another shared branch with no ticket, or of `main` to a ticket branch (#35).
