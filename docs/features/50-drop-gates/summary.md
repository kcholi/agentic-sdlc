# Summary: Drop the gates setting: the hooks run the project's checks

Issue #50, the last part of #24's split. As of 2026-11-23.

## What was built

- **Batch 1 (`feat(build)!`):**
  - `gates` is gone. `sdlc batch green` and `sdlc ship` run the project's checks from `.pre-commit-config.yaml` through prek or pre-commit: `run --all-files --hook-stage pre-commit`, then `pre-push`.
  - A leftover `gates` key loads with a warning. `sdlc hooks install` moves it into a new config, or takes the checks as `--check`.
  - lefthook and husky projects are refused with a message.
  - This repo now runs on prek, with a hand-written config whose sdlc hooks run from this checkout.
  - The version is 0.4.0.
- **Batch 2 (`feat(skills)!`):** the skills, templates and docs say "checks". The init skill passes the author's checks to `install` as `--check`, and the ship skill names the commands whose output is the evidence.
- **Review fixes:**
  - `run_checks` leaves the index as it found it. It marks untracked files intent-to-add only for the run, passes the paths on stdin, and no longer stages the config.
  - It skips the tool runs when the config has only sdlc's hooks.
  - `install` names the `--check` commands it couldn't apply, and says the gates moved only once a config is written, even if no tool is then found.
  - `own_hooks_only` finds ids in any position.

## What changed from the design

- **`run_checks` order:** it looks for the config, and for a lefthook or husky setup, before it looks for the tool. The design looked for the tool first. The messages are the same.
- **The intent-to-add marks are taken off after the run.** The design left them for the batch's commit, which stages the files anyway. The code review showed they also leaked into `ship` and into failed runs.
- **The config isn't staged before the run.** Batch 1 recorded a departure that `run_checks` staged `.pre-commit-config.yaml`. That came from prek refusing an unstaged config in the push hook. It doesn't apply to `run --all-files`, and the review fixes removed it.
- **Departures recorded in the commits, still standing:**
  - `templates/sdlc.yaml` lost `gates` in batch 1, since a test checks that it loads as the defaults.
  - `legacy_gates` appears only when the file has `gates`.
  - The fake hook tool runs a `.fake-checks` file, so the old gate tests keep their meaning.
  - The R8 test's `files:` regex was fixed after red was recorded; its assertions are unchanged.
  - An unclosed `os.popen` in a test was replaced.
  - `templates/summary.md` and the build module's docstring say "checks" too, and the README needed no change.

## Flags

- **Breaking:**
  - The `gates` setting is gone.
  - `batch green` and `ship` need prek or pre-commit and a `.pre-commit-config.yaml`.
  - lefthook and husky projects can't pass them (D6).
  - The version is 0.4.0.
- **Tags, by hand after the merge:** neither `v0.3.0` (from #49) nor `v0.4.0` is on the remote. Configs written by `install` point at the tag and fail with "Could not find rev" until it exists.
- **This repo's hooks** were installed with `uvx prek@0.5.11`, so they point at uv's cache. Installing prek for good (`uv tool install prek`) and running `prek install --allow-missing-config` again makes them last.
- **Bypasses:** none.
- **The design review:** 11 findings (6 majors, 5 nits), all fixed. Decided without asking: lefthook and husky projects are refused (D6).
- **Declined from `/code-review high`:** hooks with no `stages:` run in both stages. That's a time cost, not a correctness bug, and the hooks sdlc writes name their stage.
- **`/security-review`:** nothing met its bar.
- **Declined from the re-review:** none. All 10 were fixed.

## Evidence

```
$ uv run ruff check
All checks passed!
$ uv run ruff format --check
96 files already formatted
$ uv run pytest -q          (with prek 0.5.11 and pre-commit 4.7.0 on the PATH, SDLC_REQUIRE_HOOK_TOOLS=1)
640 passed in 26.65s
```

Each batch's green step, and each push, ran these checks through prek, from this repo's own `.pre-commit-config.yaml`.
