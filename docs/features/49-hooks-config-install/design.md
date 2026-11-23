# sdlc hooks install writes and installs a pre-commit config

Issue #49, tier 2. It is part 2 of #24's split. #24 published the hook manifest, and #50 drops `gates`.

## Why and what

The issue: `sdlc issue view 49`. Today `sdlc hooks install` (`sdlc/githooks.py`) writes its own `commit-msg` and `pre-push` scripts into `.git/hooks`. They call the plugin's `bin/sdlc` by absolute path.

After this ticket, sdlc's hooks are set up through the pre-commit config format:

- **With no hook config:** `sdlc hooks install` writes a `.pre-commit-config.yaml` that names sdlc's hooks from #24's manifest, at the plugin's release tag, plus the project's `gates` as local hooks. It then installs the config with prek, or pre-commit when prek is missing.
- **With a hook config it didn't write:** it prints the lines to add, and changes nothing.

`sdlc hooks status` and the session-start hook recognise the new setup, which ends the false "git hooks are missing" warning that #24 left.

**Non-goals:**

- `gates` stays, and `sdlc batch green` and `sdlc ship` still run it. Dropping it is #50.
- The one-ref limit of the tools' pre-push, accepted in #24's D6, stays.
- The config isn't committed for the author. Init's report already tells them to commit what it wrote.
- A changed `gates` list doesn't update the gate hooks of a config already written. Running `install` again updates only `rev:`. This is accepted until #50 moves the checks out of `gates`.

## Design

**The hook repo and its version.**

- `.claude-plugin/plugin.json` gains `"repository": "https://github.com/kcholi/agentic-sdlc"`.
- `version` goes from `0.2.0` to `0.3.0`, because this is a breaking change and Claude Code updates a plugin by its version.
- `sdlc/githooks.py` reads `repository` and `version` from `plugin.json`: `HOOKS_REPO`, and `REV = f"v{version}"`, so `v0.3.0`.

**Releasing**, written into `docs/design.md`. A change to the hooks' behaviour or to the settings keys bumps `version` in its PR. After the merge, the author pushes the tag:

```sh
git tag v<version> <merge commit>
git push origin v<version>
```

Until the tag exists, a config at that `rev` can't be installed by the tools. `v0.3.0` is pushed after this ticket's merge.

**The config that `install` writes.** There is one local hook per entry in `gates`, numbered from 1:

```yaml
# sdlc-managed: written by `sdlc hooks install`. Re-run it to update `rev`; add your own repos below.
default_install_hook_types: [pre-commit, commit-msg, pre-push]
repos:
  - repo: https://github.com/kcholi/agentic-sdlc
    rev: v0.3.0
    hooks:
      - id: sdlc-commit-msg
      - id: sdlc-pre-push
  - repo: local
    hooks:
      - id: gate-1
        name: <gate>
        entry: sh
        args: ["-c", <gate>]
        language: system
        pass_filenames: false
        always_run: true
        stages: [pre-push]
```

- **All three hook types are installed,** so hooks the user adds at the `pre-commit` stage run.
- **The gates run at `pre-push`, not `pre-commit`.** `sdlc batch red` commits tests that fail on purpose, and a test gate on every commit would refuse that commit. #50 decides where the checks run once `gates` is gone.
- **The gates run through `sh -c`, as `build.run_gates` runs them** (`shell=True`), so a gate like `cd web && npm test` behaves the same.
- **Quoting:** each `<gate>` is always written double-quoted, with `json.dumps`, which is a valid YAML double-quoted string. A plain `on` or `1.0` would be read by a YAML 1.1 reader as a bool or a number. Changed after the code review, which showed that `yamlish`'s dumper leaves such values plain.

**`sdlc/githooks.py`**, rewritten. Its interface:

```python
MARKER = "# sdlc-managed"
CONFIG = ".pre-commit-config.yaml"
OTHERS = {"lefthook": ("lefthook.yml", "lefthook.yaml", ".lefthook.yml"), "husky": (".husky",)}
TOOLS = ("prek", "pre-commit")


class HooksError(RuntimeError):
    """The hooks couldn't be set up. The message is the full report, including what was done."""


def state(root: Path) -> str:
    """`installed`, `stale`, `old` or `missing`. See the checks below."""


def install(root: Path, gates: list[str]) -> str:
    """Set up the hooks and return the report. Raises HooksError for exit 1."""
```

**`state(root)`**, with the checks in this order:

1. **`missing`:** this isn't a git repository.
2. **`old`:** the hooks folder (`git rev-parse --git-path hooks`) holds a `commit-msg` or `pre-push` with `# sdlc-managed` and `bin/sdlc`. These are the scripts this module used to write.
3. **`other`:** there is no `.pre-commit-config.yaml`, and a lefthook file or `.husky/` is present. sdlc can't tell whether its lines were added there (D5), so it doesn't nag. Added after the code review, at the author's word.
4. **`missing`:**
   - there is no `.pre-commit-config.yaml`;
   - the config doesn't name both `sdlc-commit-msg` and `sdlc-pre-push`;
   - or `commit-msg` or `pre-push` is absent from the hooks folder.
5. **`stale`:** the config has the marker, and its `rev:` under `HOOKS_REPO` isn't `REV`. The repo line is matched by its URL ending in `/agentic-sdlc` (with an optional `.git`), so a test's local copy counts too. Quotes around the URL or the rev, and a trailing comment as `pre-commit autoupdate --freeze` leaves, are allowed, and kept when `rev` is updated.
6. **`installed`:** otherwise. A config without the marker is never `stale`: its `rev` is the project's to choose.


**`install(root, gates)`**, in this order:

1. **Not a git repository:** HooksError.
2. **A config sdlc didn't write:** nothing is changed and no tool runs. The command returns sdlc's repo block, to add to the config, and exits 0. If the old scripts are in place, it names them and says to remove them first: otherwise the tool keeps them as `.legacy` and runs both.
3. **A lefthook or husky setup, with no pre-commit config:** nothing is changed and no tool runs. It returns that tool's snippet, and a note that `sdlc` must be on the PATH, with a link from the plugin's `bin/sdlc` as the example, and exits 0.

   - **lefthook:**

     ```yaml
     commit-msg:
       commands:
         sdlc:
           run: sdlc commit-msg {1}
     pre-push:
       commands:
         sdlc:
           run: sdlc pre-push
           use_stdin: true
     ```

   - **husky:** `.husky/commit-msg` holds `sdlc commit-msg "$1"`, and `.husky/pre-push` holds `sdlc pre-push "$@"`.
4. **The config:** with none, the file above is written. With a marked one, its `rev:` line under sdlc's repo is set to `REV`, and nothing else changes. A marked config with no such line is left alone, and the report says so.
5. **Find a tool:** the first of `prek` and `pre-commit` on the PATH. With neither, it raises HooksError: "the config is written; install prek (`uv tool install prek`) and run `sdlc hooks install` again". The old hooks are left in place.
6. **Remove the old hooks:** delete each `commit-msg` and `pre-push` in the hooks folder that holds `# sdlc-managed` and `bin/sdlc`, only now that a tool will install. Their content and mode are kept, and put back if the install fails.
7. **Install:** run `<tool> install --allow-missing-config`. The hooks folder is shared by every branch and worktree, and a checkout without the config (an older branch, or a worktree made before the config was committed) must still be able to commit. Both tools then skip such a checkout; tested on 2026-11-23 with prek 0.5.11 and pre-commit 4.7.0. On failure, the old hooks are put back and it raises HooksError with the tool's output. When the tool is pre-commit and `core.hooksPath` is set, the message adds: "pre-commit won't install while core.hooksPath is set; prek will".

The report has one line per step taken, such as `config: written`, `config: rev updated to v0.3.0`, `old hooks: removed` and `installed with prek`.

**`sdlc/cli.py`, `cmd_hooks`:**

- `install` calls `githooks.install(root, cfg["gates"])` and prints the report. HooksError stays among the handled errors, so it prints the report and exits 1.
- `status` prints `state`.

**`sdlc/session.py`**, when `state` isn't `installed`:

- `missing`: "sdlc: the git hooks aren't set up here. Run `sdlc hooks install`."
- `old`: "sdlc: the old git hooks are in place here. Run `sdlc hooks install` to move to the pre-commit config."
- `other`: no line.
- `stale`: "sdlc: the hook config's sdlc `rev` isn't the plugin's version (`v0.3.0`). Run `sdlc hooks install`."

**The init skill**, section 6:

- `sdlc hooks install` now writes `.pre-commit-config.yaml`, which is listed among the files to commit.
- If it says prek is missing, tell the author how to install it.
- If it prints lines for the author's own config, show them.

**`docs/design.md`:**

- Under Enforcement: how the hooks are installed, the release rule, and #24's two limits under the tools.
- The failure-modes entry "The git hooks aren't installed" names `sdlc hooks install`.
- The init bullet "installs the git hooks" stays true.
- The README gets one line.

**How it fails:**

- **No network when the tool first runs a hook:** the tool can't clone the hook repo, and the commit fails with the tool's own message. `install` itself doesn't clone.
- **The tag doesn't exist yet:** the tool's first run fails with "Could not find rev". The release rule covers this.
- **Not a git repository:** `install` refuses, and `state` says `missing`.

## Decisions

- **D1.** Point at the hook repo by its URL and a release tag, rather than a local hook that calls `sdlc` on the PATH. The config is committed and works for anyone who clones the project, with no install of `sdlc`. The cost is a tag per release, and a version bump for each change to the hooks or the settings. Decided with the author.
- **D2.** Gates at `pre-push`, not `pre-commit`, while `sdlc batch red` still commits failing tests through the hooks. Moving them is #50's call.
- **D3.** Change only the `rev:` line of a config sdlc wrote, and never touch one it didn't, nor install it. Parsing and rewriting YAML with the standard library alone would lose the user's comments and layout, and the issue asks that a config sdlc didn't write be left as it is.
- **D4.** prek before pre-commit. Tested on 2026-11-23: prek 0.5.11 installs into a repo-local `core.hooksPath`, and pre-commit 4.7.0 refuses ("Cowardly refusing to install hooks with `core.hooksPath` set"). #24's design said both refuse; that was wrong for prek.
- **D5.** No detection of lefthook or husky setups beyond printing their lines. Reading their configs would take a parser for each, for projects that haven't asked for it.
- **D6.** Old hooks are removed only right before a tool installs. If no tool is found, or the project uses another hook setup, the user keeps working hooks.

## Behaviour

- **R1.** `githooks.REV` is `v` plus `plugin.json`'s version, which is `0.3.0`, and `HOOKS_REPO` is its `repository`.
- **R2.** On a repo with no hook config and a tool on the PATH, `install` writes `.pre-commit-config.yaml` as above:
  - the marker line;
  - the three hook types;
  - sdlc's repo at `REV` with both ids;
  - one local `pre-push` hook per gate, run as `sh -c <gate>`.
  With no gates, there is no local repo block.
- **R3.** A gate holding `"`, `\`, `: ` or `&&` reads back from the written file as the same string. Example: `echo "a: b" && true`. A gate such as `on`, `yes` or `1.0` is written quoted.
- **R4.** With prek on the PATH, `install` runs `prek install --allow-missing-config`. With only pre-commit, it runs `pre-commit install --allow-missing-config`. With neither:
  - it writes the config;
  - it exits 1, naming prek;
  - it leaves the old hooks in place.
- **R5.** A failed tool install exits 1 with the tool's output, and the old hooks it would have replaced are put back. Only when the failed tool is pre-commit and `core.hooksPath` is set does the message add the line about prek.
- **R6.** A `.pre-commit-config.yaml` without the marker is left byte for byte:
  - no tool runs;
  - the old hooks stay;
  - sdlc's repo block is printed;
  - the exit code is 0.
- **R7.** With `lefthook.yml`, `lefthook.yaml`, `.lefthook.yml` or `.husky/`, and no pre-commit config:
  - nothing is written, installed or removed;
  - the snippet for that tool is printed exactly as above, with the PATH note;
  - the exit code is 0.
- **R8.** A config with the marker and an old `rev`: only that line changes, to `REV`.
- **R9.** Before a tool installs, the old sdlc-managed hook scripts are removed. Another program's hooks are left alone.
- **R10.** `state`, checked in the order above:
  - `missing` outside a repo;
  - `old` with the old scripts, config or not;
  - `other` with no config and a lefthook file or `.husky/`;
  - `missing` with no config, a config without both ids, or hooks not in place;
  - `stale` for a marked config with another `rev`;
  - `installed` otherwise.
- **R11.** The session-start hook says nothing about git hooks when `state` is `installed` or `other`, and otherwise prints the line for its state, as above.
- **R12.** Under prek and pre-commit, each skipped when not on the PATH and failing under `SDLC_REQUIRE_HOOK_TOOLS=1`:
  - `install` on a fresh repo leads to a refused non-conventional commit;
  - `status` is `installed`;
  - under prek only, with a repo-local `core.hooksPath`, the hooks land in that folder.

  **The setup:** as in #24's smoke test, the hook repo is a local copy, committed and tagged `REV`. After `install` writes the config, the test replaces only its `repo:` URL with the copy's path, keeping `rev: REV`, since `state` matches the repo by its `/agentic-sdlc` suffix and the copy's folder is named so. Then it runs `install` again so the tool installs from it. Nothing in the production code is there for the test.

## Plan

### Batch 1: the config, the install and the state

- **Mark:** red-first.
- **Files:**
  - `sdlc/githooks.py`;
  - `sdlc/cli.py` (`cmd_hooks`);
  - `.claude-plugin/plugin.json`;
  - `tests/test_githooks.py` (new);
  - `tests/test_commits.py`: four old installer tests are removed, since the behaviour they pin is gone. They are `test_hooks_install_then_git_runs_them`, `test_hooks_install_leaves_someone_elses_hook_alone`, `test_hooks_install_twice_is_fine` and `test_installed_hooks_serve_a_worktree_too`.
- **Red tests**, in `tests/test_githooks.py`:
  - `test_rev_and_repo_come_from_the_plugin_manifest` (R1)
  - `test_install_writes_the_config`, parametrized over no gates and two gates (R2)
  - `test_a_gate_with_special_characters_reads_back_the_same` (R3)
  - `test_install_uses_prek_then_pre_commit_then_stops` (R4). It uses fake `prek` and `pre-commit` scripts on the PATH that log their arguments.
  - `test_a_failed_tool_install_shows_why`, parametrized over the tool and over `core.hooksPath` (R5)
  - `test_a_config_that_is_not_ours_is_left_alone` (R6)
  - `test_lefthook_and_husky_get_their_snippet`, parametrized over the four names (R7)
  - `test_install_updates_the_rev_of_our_config` (R8)
  - `test_install_removes_the_old_hook_scripts_before_a_tool_installs` (R9)
  - `test_state`, parametrized over the cases in R10 (R10)
- **Guard:** `tests/test_commits.py::test_hooks_status_before_install_is_missing` stays and passes unchanged, and so do the yamlish tests.

### Batch 2: session start, init, docs and the smoke test

- **Mark:** red-first.
- **Files:**
  - `sdlc/session.py`;
  - `skills/init/SKILL.md`;
  - `docs/design.md`;
  - `README.md`;
  - `tests/test_hooks.py`;
  - `tests/test_hook_tools.py`.
- **Red tests:**
  - `tests/test_hooks.py::test_session_start_names_the_hook_state`, parametrized over `installed` (no line), `missing`, `old` and `stale` (R11)
  - `tests/test_hook_tools.py::test_hooks_install_under_the_tool`, parametrized over `prek` and `pre-commit` (R12)
- **Commit:** `feat(hooks)!:`, since `skills/**` is a breaking path. Batch 1's commit is `feat(hooks)!:` too, since `sdlc hooks install` no longer writes the old scripts.

## Risk and revert

- **The tag.** After the merge, `v0.3.0` must be pushed on the merge commit. Until it exists, a config written by `install` fails at the tool's first run with "Could not find rev". The PR says so.
- **Revert.** `git revert` of the merge brings back the old installer. Projects that ran the new `install` keep a `.pre-commit-config.yaml` and the tool's hooks. The old `install` would refuse them as "its own hook", so the project removes them by hand (`prek uninstall` or `pre-commit uninstall`) and runs `sdlc hooks install` again.

## Review

Reviewer: 14 findings (0 blockers, 9 majors, 5 nits), 2026-11-23

After the build, `/code-review high` led to changes in R3, R4, R5, R10 and R11: gates always quoted, `--allow-missing-config`, the old hooks put back on a failed install, and the `other` state, the last at the author's word.
