# Which ticket a push is judged against

Issue #45, tier 2.

## Why and what

[Issue #45](https://github.com/kcholi/agentic-sdlc/issues/45): the pre-push hook has no stated rule for a push whose local and remote branch names differ in ways that PR #31 and #34 didn't cover.

- **`34-x:release`**, to a shared branch with no ticket.
  - **Observed:** the commits are judged against #34, so one for #12 is refused.
  - **Expected:** they are judged as a push to `main` is: for form and working commits, with no ticket.
  - **Root cause:** `cmd_pre_push` in `sdlc/cli.py` drops the local branch's ticket only when the remote ref is in `commits.BASE_REFS`. Any other branch with no ticket keeps it.
- **`main:34-x`**, to a ticket branch. The verdict today is kept. It is stated and pinned by a test.
- **A push to a base branch under `require_ticket: true`** gets the test that #29 deferred.

The ticket also turns worktrees on for this repo (`worktrees.mode: always` in `.claude/sdlc.yaml`), at the author's request. And, because the hook's behaviour changes, it bumps the plugin's version, as "Releases" in `docs/design.md` requires.

Non-goals:

- Which commits count as unpushed doesn't change (`commits.unpushed`, `commits.base_refs`).
- What is checked in a commit doesn't change, nor does the refusal of a push between two different tickets.
- The `commit-msg` hook and `sdlc commit-check` don't change.
- Spellings of the local ref other than `HEAD` are still not resolved (#34, D2).

## Design

`cmd_pre_push` chooses the ticket for each pushed line like this. "Local ticket" and "remote ticket" are the ids at the start of the branch names, as `lookup.ticket_from_branch` finds them. A side that isn't a branch has none. `HEAD` is resolved to the current branch first, as today.

| Remote ref | `require_ticket` off | `require_ticket` on |
| --- | --- | --- |
| A branch with no ticket, such as `main` or `release` | no ticket | no ticket; also refused by name unless it is in `exempt_branches` |
| A branch with a ticket, and no local ticket (`main:34-x`, a sha) | no ticket | the remote ticket |
| A branch with a ticket, and the same local ticket | that ticket | that ticket |
| A branch with a ticket, and a different local ticket (`34-x:12-y`) | the local ticket | refused: pushed under another ticket |
| Not a branch, such as `refs/for/main`, pushed from a branch | the local ticket | the local ticket |
| Not a branch, pushed from something that isn't one either, such as a tag to a tag | not judged | not judged |

A deletion isn't judged either.

Only the first row changes, and only for branches other than `main` and `master`. "No ticket" means that commits are judged for the conventional form, the breaking mark and working commits, but not for the `Refs:` footer.

The special case for `commits.BASE_REFS` in `cmd_pre_push` goes, since the first row covers it. `BASE_REFS` stays: `commits.base_refs` uses it.

No signature, command output or settings key changes.

**How it fails.** The rule reads only the names on the push line, so it adds no error path.

**The known cost.** A ticket branch pushed under a name with no ticket at its start, such as `34-x:wip` or `34-x:me/34-x`, no longer has its footers judged by the hook. The `commit-msg` hook checked each one when it was committed. CI's check on a PR whose branch has no ticket is for form only, as before. Such a push also leaves a remote-tracking ref, so a later push of the same commits to `34-x` doesn't judge them: `commits.unpushed` counts them as known. The checks left for their footers are `commit-msg` and, where the project has it, CI's check on the PR from `34-x`.

## Decisions

- **D1.** Every remote branch with no ticket is judged with no ticket, over keeping the local ticket for all but `main` and `master`, because a shared branch holds many tickets' commits. Also set aside: doing it only for `exempt_branches`, which would give that setting a second meaning. Decided by the author.
- **D2.** `main:34-x` under `require_ticket` is judged against #34, over judging it with no ticket, because the commits land in #34's branch. A commit for #12 there is rightly refused, as it is for `fix-wheels:11-foo`. Decided by the author.
- **D3.** The version goes from 0.4.0 to 0.5.0, over 0.4.1, because breaking commits since `v0.4.0` are also unreleased. The author pushes the tag after the merge.

## Behaviour

- **R1.** A ticket branch pushed to a branch with no ticket has no footer judged. Example: `34-x:release` with a commit whose footer is `Refs: #12`, or with no footer, passes with `require_ticket` off, and with it on when `exempt_branches` has `release`. `HEAD:release` from `34-x` gives the same verdicts.
- **R2.** On such a push, a commit outside the conventional form and a working commit are still refused.
- **R3.** With `require_ticket` on and `release` not exempt, `34-x:release` is refused because `release` has no ticket. The report has no footer problem.
- **R4.** `main:34-x` with `require_ticket` on judges local `main`'s unpushed commits against #34: one for #12 is refused as the wrong ticket, and one for #34 passes.
- **R5.** `main:34-x` with `require_ticket` off judges no footer: a commit for #12 passes, and one outside the form is refused.
- **R6.** With `require_ticket` on and the base branch exempt, `34-x:main` and `34-x:master` pass a commit for #12 and refuse one outside the form. With the base branch not exempt, the push is refused because the branch has no ticket.
- **R7.** A ticket branch pushed to a ref that isn't a branch keeps its ticket: `34-x` to `refs/for/main` with a commit for #12 is refused as the wrong ticket.
- **R8.** A remote name with a ticket anywhere but its start counts as having none: `34-x:me/34-x` with a commit for #12 passes with `require_ticket` off.
- **R9.** `docs/design.md` says how a push is judged, as the table above does.
- **R10.** `.claude/sdlc.yaml` has `worktrees.mode: always`.
- **R11.** The version is 0.5.0 in `.claude-plugin/plugin.json` and in `sdlc.__version__`.

## Plan

### Batch 1: one rule for the ticket a push is judged against

- **Mark:** red-first. Only the red tests are given to `sdlc batch red`. The guards pass before the code and are committed with them.
- **Files:**
  - `sdlc/cli.py`
  - `docs/design.md`
  - `tests/test_commits.py`
- **Red tests:**
  - `tests/test_commits.py::test_pre_push_of_a_branch_to_a_shared_branch_judges_no_footer` (R1), parametrized over the setting off, and on with `release` exempt; over `refs/heads/34-x` and `HEAD`; and over a footer for #12 and no footer
  - `tests/test_commits.py::test_pre_push_to_a_shared_branch_with_the_setting_on_is_refused_by_name_only` (R3)
  - `tests/test_commits.py::test_pre_push_to_a_name_with_a_ticket_past_its_start_judges_no_footer` (R8)
- **Guards:**
  - `tests/test_commits.py::test_pre_push_of_a_branch_to_a_shared_branch_still_judges_form` (R2), for a bad form and a working commit
  - `tests/test_commits.py::test_pre_push_of_main_to_a_ticket_branch_judges_its_ticket` (R4)
  - `tests/test_commits.py::test_pre_push_of_main_to_a_ticket_branch_with_the_setting_off_judges_form` (R5)
  - `tests/test_commits.py::test_pre_push_to_a_base_with_the_setting_on` (R6), for `main` and `master`, exempt and not
  - `tests/test_commits.py::test_pre_push_to_a_non_branch_ref_keeps_the_branchs_ticket` (R7)
  - the existing pre-push tests, unchanged, which pin the table's other rows
- **No test:** R9 is prose.

### Batch 2: turn worktrees on, and bump the version

- **Mark:** none. It changes settings and the version, and no code. The existing tests pin the version, and worktree modes are already tested.
- **Files:**
  - `.claude/sdlc.yaml`
  - `.claude-plugin/plugin.json`
  - `sdlc/__init__.py`
  - `tests/test_githooks.py` (the expected version)
  - `tests/test_hooks.py` (the expected version)
- **Tests:** existing, for R11: `tests/test_skeleton.py::test_plugin_manifest_names_the_plugin` and the tests in the two files above.
- **No test:** R10 is a setting's value.
- **Commit:** `.claude-plugin/**` is a breaking path, so the commit is marked breaking.

## Risk and revert

A revert of the merge undoes the code. Once `v0.5.0` is tagged, projects whose hook config pins it keep the new rule until a later version is tagged and their `rev` is updated. Until it is tagged, `sdlc hooks install` from a checkout at 0.5.0 writes a `rev` that can't be installed.

## Review

Reviewer: 3 findings (1 blocker, 1 major, 1 nit), 2026-11-24
