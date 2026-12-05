# Summary: Tag a release when plugin.json's version changes on main

Issue #73. As of 2026-12-05.

## What was built

- **Batch 1:** `scripts/release_tag.py`, a standalone, standard-library script. It compares the version in `.claude-plugin/plugin.json` between a push's `before` and `after` commits. When the version changed and the remote has no `v<version>`, it pushes a lightweight tag at `after`. It never moves a tag and never forces the push. It covers R1 to R7, R10 and R11, with tests in `tests/test_release_tag.py` that run it against a temporary repo with a bare `origin`.
- **Batch 2:** `.github/workflows/release.yml` runs the script on every push to `main`, with `contents: write` in that file only (R8). The "Releases" paragraph in `docs/design.md` now names the workflow and keeps the manual command as the fallback (R9).
- **Code review fixes:**
  - A tag at an ancestor now passes only when `plugin.json` there has the same version (R4, R11).
  - `--after` is resolved to a full commit (R12), and an empty `--before` counts as unknown (R6).
  - Versions take ASCII digits only.
  - Six tests were added.

## What changed from the design

- R4, R11 and R12 changed in `design.md` after the code review, with the author's word: an ancestor tag must name the version, and `--after` must be a commit. R6 now names R11 among its outcomes, and R12 gives the wording for an empty `--after`. The design was accepted again both times.

## Flags

- **Declined code-review nit:** pin `actions/checkout` in `release.yml` to a commit SHA. Declined for two reasons:
  - `ci.yml` uses `actions/checkout@v4` too, and nothing in the repo (no Dependabot) would keep a SHA pin up to date.
  - The security review found no exploit path: after the checkout, only this repo's own script runs, from a commit already on `main`.
- **Declined code-review suggestion:** a `::warning::` when hook code changed between an ancestor tag and `--after`. It was declined as more than the issue asks. A version reused on new content after a revert still passes quietly (R11).
- The design review's findings were all fixed, and none were declined. The security review found nothing.
- No schema change, breaking change, gate bypass or automatic acceptance.

## Evidence

Run on `5363118`:

```text
$ prek run --all-files --hook-stage pre-commit
$ prek run --all-files --hook-stage pre-push
sdlc pre-push............................................................Passed
uv run ruff check........................................................Passed
uv run ruff format --check...............................................Passed
uv run pytest -q.........................................................Passed

$ uv run pytest -q
1175 passed, 3 skipped in 60.32s (0:01:00)

$ uv run pytest -q tests/test_release_tag.py
28 passed in 2.10s
```

The pre-commit stage has no hooks in this repo's `.pre-commit-config.yaml`, so it prints nothing.
