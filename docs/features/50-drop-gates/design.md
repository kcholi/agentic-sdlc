# Drop the gates setting: the hooks run the project's checks

Issue #50, tier 2. It is part 3 of #24's split: #24 published the hook manifest, and #49 made `sdlc hooks install` write the hook config.

## Why and what

The issue: `sdlc issue view 50`. Since #49, the project's checks are listed twice:

- in `gates` in `.claude/sdlc.yaml`, which `sdlc batch green` and `sdlc ship` run through a shell;
- in `.pre-commit-config.yaml`, where `sdlc hooks install` copied them as local `pre-push` hooks.

The two lists can drift. After this ticket, the hook config is the only list:

- `gates` goes from the settings;
- `sdlc batch green` and `sdlc ship` run the checks through the hook tool;
- `sdlc hooks install` takes the commands as `--check` flags, which the init skill asks the author for.

**Non-goals:**

- The checks stay at the `pre-push` stage, as #49 put them. `sdlc batch red` keeps committing through the hooks, and no `--no-verify` is needed.
- CI is unchanged. It runs `ruff` and `pytest` itself.
- A config sdlc wrote under #49 keeps its gate hooks. Running `install` again still updates only `rev:`.

## Design

**The settings.**

- `gates` is removed from `config.DEFAULTS`, from the keys `config.load` knows, and from `templates/sdlc.yaml`.
- A settings file that still has `gates` loads. `config.load` keeps its value as `cfg["legacy_gates"]`, for the migration below, and reads it nowhere else. It prints one warning to stderr per process, which depends on whether `.pre-commit-config.yaml` exists at the repo's root:
  - **With no config:** "`gates` in .claude/sdlc.yaml is no longer read: run `sdlc hooks install`, which moves them into .pre-commit-config.yaml, then remove the key."
  - **With one:** "`gates` in .claude/sdlc.yaml is no longer read: the checks run from .pre-commit-config.yaml. Add any that are missing there as `repo: local` hooks, then remove the key."
- It doesn't refuse, because the hooks run `sdlc` at a pinned tag. An error would refuse every commit in a project whose settings still have the key.

**Running the checks: `build.run_checks(root) -> list[str]`**, which replaces `run_gates`:

1. **lefthook or husky, with no pre-commit config:** BuildError: "`batch green` and `ship` run the checks from a .pre-commit-config.yaml, and this project uses lefthook or husky. Add a pre-commit config with the checks (`sdlc hooks install --check ...` writes one once the lefthook or husky setup is removed), or run them by hand." This is breaking for such projects; see Risk.
2. **Find the tool** with `githooks.find_tool()`, the first of `prek` and `pre-commit` on the PATH. It is factored out of `install`. With neither, it raises BuildError: "the checks run through prek or pre-commit, and neither is on the PATH. Install prek (`uv tool install prek`)."
3. **The config:** with no `.pre-commit-config.yaml` at the repo's root, it raises BuildError: "there is no .pre-commit-config.yaml, so there are no checks to run. Run `sdlc hooks install --check "<command>"`."
4. **New files:** `git add --intent-to-add` marks the untracked, not-ignored files. `--all-files` lists tracked files only, and a batch's new sources are untracked until its commit, so without this a hook that takes file names wouldn't see them. Nothing else in the index changes, and the batch's commit stages them anyway.
5. **Run each stage in turn,** with stdin closed: `<tool> run --all-files --hook-stage pre-commit`, then `<tool> run --all-files --hook-stage pre-push`.
   - The tool's exit code decides. A failure raises BuildError with the stage and the last 3000 characters of the tool's output, as `run_gates` did.
   - The pre-push run includes `sdlc-pre-push`. Run this way it gets neither stdin nor the branch variables, so it judges nothing, by #24's R7.
   - `--all-files` runs on the working tree, the uncommitted batch included. Tested on 2026-11-23: neither prek 0.5.11 nor pre-commit 4.7.0 stashes staged or unstaged changes when given `--all-files`, and a stage with no hooks exits 0.
6. **Notes:** when the config has no hooks besides `sdlc-commit-msg` and `sdlc-pre-push`, it returns the note "sdlc: .pre-commit-config.yaml has no checks besides sdlc's own, so none were run." This takes the place of the old "no gate commands" note.

`sdlc batch green` and `sdlc ship` call `run_checks` where they called `run_gates`. Their messages say "the checks pass" in place of "the gates pass".

**`sdlc hooks install --check "<command>"`**, repeatable:

- `githooks.install(root, checks)` takes the list, named `checks` in place of `gates`, and writes each one as #49 wrote a gate.
- The local hooks' ids become `check-<n>`.
- A config that already exists isn't changed by `--check`, as #49's D3 says. The report adds: "the config exists, so --check was not applied; add the command to it by hand".
- **Migration:** when no `--check` is given, there is no config yet and the settings still have `gates`, those entries are the checks, and the report says so: "checks: taken from `gates` in .claude/sdlc.yaml; remove the key now".
- `cmd_hooks` reads `args.check`, and `cfg["legacy_gates"]` for the migration.

**This repo.**

- `.claude/sdlc.yaml` loses its `gates`.
- It gains a hand-written `.pre-commit-config.yaml`, without the sdlc marker, so `install` leaves it alone. Its shape:

  ```yaml
  default_install_hook_types: [pre-commit, commit-msg, pre-push]
  repos:
    - repo: local
      hooks:
        - id: sdlc-commit-msg
          name: sdlc commit message
          entry: bin/sdlc commit-msg
          language: script
          stages: [commit-msg]
        - id: sdlc-pre-push
          name: sdlc pre-push
          entry: bin/sdlc pre-push
          language: script
          stages: [pre-push]
          pass_filenames: false
          always_run: true
        - id: ruff-check        # then ruff-format and pytest, the same way
          name: uv run ruff check
          entry: uv run ruff check
          language: system
          stages: [pre-push]
          pass_filenames: false
          always_run: true
  ```

  The ids match the manifest's, so `sdlc hooks status` reads `installed`.
- The old hook scripts in `.git/hooks` are removed, then `prek install --allow-missing-config` runs. Otherwise prek would keep them as `.legacy` and run both.
- This is in batch 1, because batch 1's own `sdlc batch green` runs the new code.

**The version** goes to `0.4.0`, since a settings key is removed (#49's release rule). The tag `v0.4.0` is pushed after the merge.

**Skills, template and docs.**

- `skills/build/SKILL.md` and `skills/ship/SKILL.md`: "the project's checks, run through the hook tool" in place of "the project's gate commands". For the evidence, the ship skill names the commands to run and keep the output of: `prek run --all-files --hook-stage pre-commit` and then `--hook-stage pre-push`, with `pre-commit` in place of `prek` when prek is missing.
- `skills/init/SKILL.md`:
  - it asks for the lint and test commands;
  - it passes them as `--check` to `sdlc hooks install`;
  - it no longer writes `gates`.
- `skills/design/SKILL.md` and `templates/design.md`: "the checks" in place of "the gates", where they say a batch passes the gates.
- `templates/sdlc.yaml`: the `gates` block goes.
- `docs/design.md`: the settings list, the build and ship stages, "How the hooks are installed", and the Testing section.
- `README.md`, where it mentions gates.

**How it fails.**

- **No tool, or no config, or a lefthook or husky project:** `batch green` and `ship` refuse with the messages above, and change nothing. The batch stays red, or the ticket stays at review.
- **The tool's first run needs to clone sdlc's hook repo:** with no network, the run fails, and its output says so. This is the same failure the hooks themselves have.
- **A check fails:** the refusal names the stage and shows the tool's output.

## Decisions

- **D1.** `batch green` and `ship` run the hook tool, rather than relying on the hooks to fire at commit and push. The checks then still run before the batch's commit, wherever the hooks are or aren't installed. `batch red` keeps working without `--no-verify`. Decided with the author.
- **D2.** The commands come to `install` as `--check` flags from the init skill, rather than the author adding them to the config by hand. A new project starts with its checks in place. Decided with the author.
- **D3.** A leftover `gates` key is warned about, not refused. The hooks run `sdlc` at a pinned tag, and a refusal would block every commit until the settings are edited.
- **D4.** Both stages are run, `pre-commit` and then `pre-push`. The checks sdlc writes are at `pre-push`, and hooks a project adds usually sit at `pre-commit`. Running both covers both.
- **D5.** This repo's own config runs sdlc's hooks as local scripts, rather than from the release tag. The repo is sdlc itself, and a tag would always be one release behind the code being built.
- **D6.** A lefthook or husky project is refused by `batch green` and `ship`, rather than given its own way to run the checks. Running each tool's checks is a feature of its own for projects that may not exist, and the refusal says what to do.

## Behaviour

- **R1.** `config.load` no longer returns `gates`. A settings file with `gates` loads, keeps it only as `legacy_gates`, and prints the warning once per process on stderr: one text with no config and another with one.
- **R2.** `build.run_checks` runs `<tool> run --all-files --hook-stage pre-commit`, then `--hook-stage pre-push`, with prek preferred to pre-commit. Both passing gives no error.
- **R3.** A failing stage raises BuildError naming the stage, with the tool's output, and the second stage doesn't run after a failed first.
- **R4.** With no tool, `run_checks` refuses and names prek. With no config, it refuses and names `sdlc hooks install --check`. With a lefthook or husky setup and no config, it refuses and says so. With a config that has only sdlc's hooks, it passes with the note.
- **R5.** `sdlc batch green` passes when the checks pass, and refuses, changing nothing, when they fail. Its message says "the checks pass".
- **R6.** `sdlc ship` runs the checks the same way, and refuses before committing or contacting GitHub when they fail.
- **R7.** `sdlc hooks install --check A --check B` writes local hooks `check-1` and `check-2` running `sh -c A` and `sh -c B` at `pre-push`. With no `--check` and no `gates` left, there is no local repo block. With no `--check`, no config and `gates` left in the settings, those gates are the checks. With an existing config, `--check` isn't applied, and the report says so.
- **R8.** Under prek and pre-commit (skipped when not on the PATH, failing under `SDLC_REQUIRE_HOOK_TOOLS=1`), with `run_checks` run in a subprocess with the Sandbox's environment, so an outer hook's `PRE_COMMIT_*` variables don't reach it. The config is `githooks.render([...])`, with only the repo URL replaced by the local copy, so the empty `pre-commit` stage runs too.
  - A check that tests for an uncommitted change to a tracked file passes. Neither tool stashes it.
  - A local hook that takes file names (`pass_filenames: true`, `files: \.py$`) sees a new, untracked `.py` file.
  - A check fails when its file is missing, and the refusal shows the tool's output.
- **R9.** `sdlc batch red` still records a red batch whose tests fail, with the checks at `pre-push`. The existing red tests pass. The tests that run with hooks switched off can't show that a red commit passes installed hooks; the guard for that is `test_githooks.py`'s check that every gate hook is at `stages: [pre-push]`.

## Plan

### Batch 1: the checks run through the hook tool, and `gates` goes

- **Mark:** red-first.
- **Files:**
  - `sdlc/config.py`;
  - `sdlc/build.py` (`run_checks`);
  - `sdlc/cli.py` (`cmd_batch`, `cmd_ship`, `cmd_hooks` and the `hooks` parser);
  - `sdlc/githooks.py` (`find_tool`, `checks`, `check-<n>`);
  - `.claude-plugin/plugin.json` and `sdlc/__init__.py` (0.4.0);
  - `.claude/sdlc.yaml`;
  - `.pre-commit-config.yaml` (new).
  - Tests:
    - `tests/conftest.py`: a `hook_tool` fixture puts a fake `prek` on the PATH that logs its arguments and fails when asked, and a helper writes a minimal `.pre-commit-config.yaml`.
    - `tests/test_build.py` and `tests/test_tier_zero.py`: their helpers use that fixture and config in place of `gates`. A test that set a failing gate sets a failing fake tool. `test_ship_goes_on_when_github_is_unreachable` puts the fake tool in its own bin folder, since it builds its own PATH. `test_green_with_no_gates_says_so_and_goes_on` becomes the case of a config with only sdlc's hooks (R4).
    - `tests/test_review.py`: `settings()` commits the config on `main` beside the settings, so that the branch's diff doesn't include it (R11 of #41 needs that), and its ship tests use the fake tool.
    - `tests/test_gate.py`, `tests/test_config_and_lookup.py` and `tests/test_yamlish.py`: their `gates` lines go, or test the warning.
    - `tests/test_githooks.py`: `gates` becomes `checks`.
    - `tests/test_checks.py` (new).
    - `tests/test_hook_tools.py`.
- **Red tests:**
  - `tests/test_checks.py::test_gates_in_the_settings_is_ignored_with_a_warning` (R1)
  - `tests/test_checks.py::test_run_checks_runs_both_stages_with_the_tool`, parametrized over prek and pre-commit (R2)
  - `tests/test_checks.py::test_a_failing_stage_stops_the_checks` (R3)
  - `tests/test_checks.py::test_run_checks_needs_a_tool_and_a_config` (R4)
  - `tests/test_checks.py::test_batch_green_runs_the_checks` (R5)
  - `tests/test_checks.py::test_ship_runs_the_checks` (R6)
  - `tests/test_githooks.py::test_install_writes_the_checks_it_is_given` (R7)
  - `tests/test_hook_tools.py::test_run_checks_under_the_tool` (R8)
- **Guards:** the red-batch tests in `tests/test_build.py` (R9), with their helpers changed as above.

### Batch 2: skills, template and docs

- **Mark:** none: text only. Its correctness is checked by the review, and by `tests/test_templates.py`, which still passes.
- **Files:**
  - `skills/build/SKILL.md`, `skills/ship/SKILL.md`, `skills/init/SKILL.md` and `skills/design/SKILL.md`;
  - `templates/sdlc.yaml` and `templates/design.md`;
  - `docs/design.md`;
  - `README.md`.
- **Commit:** `feat(skills)!:`, since `skills/**` and `templates/**` are breaking paths. Batch 1's commit is `feat(build)!:`, since a settings key goes.

## Risk and revert

- **The tags.**
  - `v0.4.0` is pushed after the merge.
  - `v0.3.0`, from #49, isn't pushed yet either.
  - Configs written by `install` point at a tag. Until it exists, the tool's first run fails with "Could not find rev".
- **lefthook and husky projects** can no longer pass `batch green` or `ship` until they add a pre-commit config (D6). This is breaking for them, and the PR says so.
- **Revert.** `git revert` of the merge brings `gates` back. A project that removed its `gates` key then has no gates, and `batch green` prints the old "no gate commands" note. It doesn't fail. The project adds the key back.

## Review

Reviewer: 11 findings (0 blockers, 6 majors, 5 nits), 2026-11-23
