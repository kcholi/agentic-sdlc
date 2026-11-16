# Summary: start a ticket's branch from a fresh origin/main

Issue #32. As of 2026-11-16.

## What was built

- **Batch 1:** `sdlc start` fetches `origin/main` (or `origin/master`) and branches from it with `--no-track`, in the main checkout and in a worktree. With no remote it starts from local `main`/`master`; if the fetch fails or times out it does the same and warns. An explicit `--base` is used as given, with no fetch.
- **Review fixes (follow-up commit):** the fetch can't prompt or hang (`GIT_TERMINAL_PROMPT=0`, 30-second timeout); it uses an explicit refspec so `origin/main` is always updated; the warning carries git's whole error text; an existing branch is refused before any fetch; test assertions tightened and three tests added.

## What changed from the plan

The plan was edited after review and accepted again: the fetch uses an explicit refspec instead of `git fetch origin main`, has a prompt-off and a 30-second timeout, the whole error text goes in the warning, and the existing-branch check runs before the fetch. The "ref exists after fetch" check was dropped as the refspec makes it needless.

## Flags

None. No schema or breaking change, no bypasses, no grill branches (tier 1 has no grill).

## Evidence

```
$ uv run ruff check
All checks passed!
$ uv run ruff format --check
87 files already formatted
$ uv run pytest -q
605 passed
```
