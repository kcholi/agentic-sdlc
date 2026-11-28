# Summary: Which ticket a push is judged against

Issue #45. As of 2026-11-28.

## What was built

- **Batch 1 (`fix(pre-push)`):** a push to any remote branch whose name has no ticket, such as `release` or `wip`, is judged as a push to `main` is: for form, the breaking mark and working commits, with no `Refs:` footer. `main:34-x` stays judged against #34 under `require_ticket`. 25 new test cases pin every row of the rule, and `docs/design.md` states it as a table.
- **Batch 2 (`chore!`):** `worktrees.mode: always` for this repo, and version 0.5.0 in `plugin.json` and `sdlc.__version__`.
- **Code review fixes:** `main` and `master` stay shared as remote refs even when a loose `ticket_pattern` matches them. The remote's ticket is worked out once. New tests cover the prek path and the known cost below.

## What changed from the design

- **The `BASE_REFS` special case stays.** The design dropped it, since a name with no ticket covers `main`. But a `ticket_pattern` such as `[a-z]+` matches `main`, so without it a push to `main` would have been judged against a ticket called `main`. No R changes.

## Flags

- **Breaking:** `chore!` bumps the version. Tag `v0.5.0` on the merge commit after merging: until then, `sdlc hooks install` writes a `rev` that can't be installed.
- **Looser by design (D1):** a branch pushed under a name with no ticket (`34-x:wip`, `34-x:me/34-x`) has no footer checked. Those commits then count as known to the remote, so a later push to `34-x` doesn't judge them either. `commit-msg` and CI's check on the PR are what's left. A test pins this.
- **Bypasses:** none.
- **Design review:** 3 findings (1 blocker, 1 major, 1 nit), all fixed.
- **Declined from `/code-review high`:**
  - **Footers skipped after a push under a no-ticket name:** this is D1's accepted cost, above.
  - **Release branches that start with digits (`2-x`) read as ticket branches:** older than this branch (`lookup.lacks_ticket` does the same), and treating `exempt_branches` as shared is the option the author set aside.
  - **A pure helper for the rule:** more structure than one caller needs.
  - **The hardcoded versions in tests:** outside this ticket.
- **Declined from the re-review:** a loose `ticket_pattern` still reads `main` as a ticket on the local side, in `lacks_ticket`, and in `commit-msg`, `commit-check` and the gate. All of this is older than this branch, and the fix belongs in `lookup.ticket_from_branch`: a follow-up issue. Also declined: two new review tests that weren't seen to fail first (they are guards; the regression test was seen to fail) and a micro-optimisation. Fixed: the doc overstated the base-branch rule.
- **`/security-review`:** no findings.

## Evidence

```
$ prek run --all-files --hook-stage pre-commit && prek run --all-files --hook-stage pre-push
sdlc pre-push............................................................Passed
uv run ruff check........................................................Passed
uv run ruff format --check...............................................Passed
uv run pytest -q.........................................................Passed

$ uv run pytest -q
890 passed, 3 skipped in 52.16s
```
