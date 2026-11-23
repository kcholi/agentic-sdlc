# Summary: Publish sdlc's hooks as a pre-commit manifest, and make pre-push work under prek and pre-commit

Issue #24, part 1 of 3: #49 and #50 hold the rest. As of 2026-11-23.

## What was built

- **Batch 1 (`fix(pre-push)`):** `sdlc pre-push` reads git's lines from stdin, and when stdin is empty builds the one push that prek and pre-commit describe in their `PRE_COMMIT_*` variables. Before, under either tool, it read nothing and passed every push.
- **Batch 2 (`feat(hooks)`):**
  - `.pre-commit-hooks.yaml` defines `sdlc-commit-msg` and `sdlc-pre-push`, run as scripts from the hook repo's `bin/sdlc`.
  - A smoke test runs both hooks under the real prek and pre-commit.
  - CI installs both tools, pinned to prek 0.5.11 and pre-commit 4.7.0.
- **Review fixes:**
  - The comment on `FROM_REF` is corrected.
  - The ref check reuses `commits._git`.
  - The manifest test catches a duplicated id.
  - The tests drop the git and hook variables a surrounding hook could export, through one helper in `conftest.py`.

## What changed from the design

- **`SDLC_REQUIRE_HOOK_TOOLS=1`** turns the smoke test's skip into a failure. CI sets it, so CI proves R9 rather than leaving it to be seen in the run.
- **The design was changed and accepted again, twice, during the review.** Its description of `FROM_REF` was corrected. A path for `pre-commit run --hook-stage pre-push --from-ref --to-ref`, which names no branches, was added after `/code-review high`. The re-review showed it judged nothing in a real CI checkout, so it was removed again. The design now says why: CI checks a PR's commits with `sdlc commit-check --range`.

## Flags

- **A new published interface:** the hook ids `sdlc-commit-msg` and `sdlc-pre-push`. No docs invite adoption yet; that comes with #49.
- **Known limits, accepted (D6):**
  - Under the tools, only the first ref of a multi-ref push is checked.
  - A push with no new commits isn't checked at all, so with `require_ticket` its branch name isn't judged.
  - Plain git, lefthook and husky have neither limit.
- **For #49 and #50:**
  - A tool-installed hook makes the session-start hook warn that the git hooks are missing.
  - The pinned `rev` and `.claude/sdlc.yaml` can drift apart, and an unknown setting then fails every hook.
- **Bypasses:** none.
- **The design review:** 6 findings (2 majors, 4 nits), all fixed.
- **Declined from `/code-review high`:** none.
- **`/security-review`:** nothing met its bar.
- **Declined from the re-review:**
  - **`commits._git` called from `cli.py`:** its one gap, a missing git binary, can't happen inside a git hook.
  - **The first round's CI-style finding:** after the re-review it is declined rather than fixed, for the reason above.

## Evidence

```
$ uv run ruff check
All checks passed!
$ uv run ruff format --check
90 files already formatted
$ uv run pytest -q
572 passed, 2 skipped in 21.77s
```

The 2 skips are the smoke test, whose tools aren't installed on this machine. With prek 0.5.11 and pre-commit 4.7.0 on the PATH through `uvx` and `SDLC_REQUIRE_HOOK_TOOLS=1`, the full suite gave `574 passed`. In CI, the batch 2 run gave `574 passed`, none skipped.
