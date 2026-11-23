# Summary: sdlc hooks install writes and installs a pre-commit config

Issue #49, part 2 of #24's split. As of 2026-11-23.

## What was built

- **Batch 1 (`feat(hooks)!`):**
  - `sdlc hooks install` writes a `.pre-commit-config.yaml`: sdlc's hooks at the plugin's release tag, plus the project's `gates` as local `pre-push` hooks run through `sh -c`. It installs the config with prek, or with pre-commit when prek is missing.
  - A config sdlc didn't write, and a lefthook or husky setup, get the lines to add and are left alone. In its own config, sdlc updates only `rev:`.
  - The old hook scripts are removed only when a tool is about to install.
  - `sdlc hooks status` reads `installed`, `stale`, `old`, `other` or `missing`.
  - The plugin's version goes to 0.3.0, with its repository named in `plugin.json`.
- **Batch 2 (`feat(hooks)!`):**
  - The session start has one line for each state.
  - The init skill describes what `install` writes.
  - `docs/design.md` explains how the hooks are installed, the release rule and #24's two limits.
  - A smoke test runs `install` under the real prek and pre-commit, and checks that prek installs into a repo-local `core.hooksPath`.
- **Review fixes:**
  - The tool installs with `--allow-missing-config`, so an older branch or a worktree without the config can still commit.
  - The old hooks are put back if the install fails or is interrupted.
  - Gates are always double-quoted, with characters outside the BMP kept as they are.
  - lefthook and husky projects read as `other`, and the session start says nothing for them.
  - sdlc's repo line is matched more strictly: by its `/agentic-sdlc` path, with quotes, a trailing slash, comments and frozen revs handled.

## What changed from the design

- **Changed at the author's word, after the code review:**
  - the `other` state, which changes R10 and R11;
  - with it, gates always quoted (R3), `--allow-missing-config` (R4) and the old hooks put back (R5).

  The design was edited and accepted again.
- **Quoting:** gates are quoted with `json.dumps` rather than `yamlish`'s dumper, which left `on` and `1.0` plain. So `yamlish` is unchanged.
- **Departures recorded in the commits:**
  - `githooks.py` changes in batch 2, for an import bug the smoke test found. Batch 1 read `plugin.json` on import, so every `sdlc` command failed in a hook tool's copy of the repo. CI's run for batch 1 failed on it, and batch 2's passed.
  - `sdlc/__init__.py`'s version goes to 0.3.0 together with `plugin.json`'s.
  - Two red-test edits that change nothing they assert: a loop that ruff flagged, and an import order.
  - The R12 test builds a PATH that holds only the chosen tool. Its departure line says this came after the red record. In fact it was made before red was recorded, and the red run used it.

## Flags

- **Breaking:**
  - `sdlc hooks install` needs prek or pre-commit, and writes `.pre-commit-config.yaml`.
  - The version is 0.3.0.
  - **After the merge, by hand:** push the tag on the merge commit, `git tag v0.3.0 <merge commit> && git push origin v0.3.0`. Until it exists, a config that `install` writes fails at the tool's first run with "Could not find rev".
- **This repo itself still has the old hook scripts.** The session start now says so. Running `sdlc hooks install` here writes a config at `v0.3.0`, so wait for the tag.
- **Bypasses:** none.
- **The design review:** 14 findings (9 majors, 5 nits), all fixed. It also showed that #24's note "both tools refuse `core.hooksPath`" was wrong for prek, which installs into it.
- **Declined from `/code-review high`:** two git calls where one would do, in `state` and `install`. It is a minor cost.
- **`/security-review`:** nothing met its bar.
- **Declined from the re-review:** the repeated regex match and file read in the rev helpers, which cost nothing at runtime.

## Evidence

```
$ uv run ruff check
All checks passed!
$ uv run ruff format --check
93 files already formatted
$ uv run pytest -q
618 passed, 4 skipped in 21.96s
```

The 4 skips are the two smoke tests for each tool, which aren't installed on this machine. With prek 0.5.11 and pre-commit 4.7.0 on the PATH through `uvx`, and `SDLC_REQUIRE_HOOK_TOOLS=1`, the suite gave `622 passed`. CI's run of batch 2 gave `601 passed`, none skipped.
