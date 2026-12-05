# Summary: Make the git helpers that cli.py borrows public

Issue #76. As of 2026-12-05.

## What was built

- **Batch 1:** `accept._head`, `accept._commit` and `build._git` are now public, as `accept.head`, `accept.commit` and `build.git`. `cli.py` calls them by those names. Its one call to `commits._git` now goes through `build.git`, so `commits.py` is unchanged. In `accept.accept`, the local `head` became `before_head`, so it no longer shadows the function. A layout test in `tests/test_skeleton.py` parses every `sdlc/*.py` file and fails if one names another package module's private attribute. A parametrized test proves the checker finds each form.
- **Review fix:** the checker also catches chained module attributes (`accept.commits._git`), `import sdlc as s`, `__x` names, the package's own private names and private submodules, and it reports the line of the name itself in a multi-line import.

## What changed from the design

The layout test counts more forms than the design as first accepted. The code review found the gaps. The design's "The layout test" section and R5 were updated to match, and the author accepted the changed design.

## Flags

- Declined in the code review:
  - Squashing the review-fix commit into batch 1: the ship stage commits review fixes on their own.
  - Private attributes of classes imported from another module: out of scope, and the design says so.
  - A false report when an imported name, such as the function `accept.accept`, shares a module's name: it fails loudly, never silently. The checker's docstring and the design note it.
- The design's review declined nothing.
- The design was accepted by the author, not by autopilot, because autopilot's acceptance was blocked.

## Evidence

```
sdlc pre-push............................................................Passed
uv run ruff check........................................................Passed
uv run ruff format --check...............................................Passed
uv run pytest -q.........................................................Passed
```

`uv run pytest -q`: 1190 passed and 3 skipped at batch 1, plus 25 cases in `tests/test_skeleton.py` after the review fix.
