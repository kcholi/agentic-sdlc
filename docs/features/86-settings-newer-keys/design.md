# Settings: let an older sdlc read a file written for a newer one

Issue #86, tier 2.

## Why and what

[Issue #86](https://github.com/kcholi/agentic-sdlc/issues/86). `config.load` refuses any key it doesn't know. A project's settings are read by three things that can each be at a different sdlc version: the plugin in each developer's session, the git hooks at the `rev` in `.pre-commit-config.yaml`, and the CI ticket check at the `rev` in its workflow. One key from a newer sdlc stops every reader that is older.

What a refusal does today depends on the reader:

- **The git hooks and the CI check fail closed.** `cli.main` returns 1 on a `ConfigError`, so `commit-msg`, `pre-push` and `pr-check` stop every commit, push and PR.
- **The edit gate fails open.** `gate.decide` turns a `ConfigError` into a warning and lets the edit through. So in a session with an older plugin, the gate is off.
- **The message doesn't say why.** It reads `` `architecture` is not a setting ``, with no version and no way out.

The outcome: a settings file can say which sdlc version it was written for. A reader older than that version ignores the keys it doesn't know and says so. A reader at that version or newer still refuses an unknown key.

Of the issue's "done when":

- **The first line** is met by its first half: a newer key no longer breaks older pinned hooks and CI.
- **The second line** is met in part. A misspelled key is refused by every reader at or above the file's version, and by every reader when the file names no version. A reader below the file's version can't tell a typo from a newer key, so it ignores both. That reader can be the pinned hooks and the CI check, so a typo can pass them and merge. See How it fails.

Non-goals, and what must not change:

- **Readers at 0.7.0 or older.** They refuse every unknown key, the new one included, and a released tag never moves. See Risk and revert.
- **The text about `architecture` and 0.7.0** in `docs/design.md`, the init skill and the template. It stays true: every reader at 0.8.0 or newer already knows that key.
- **An unknown value of a known key**, such as a new `worktrees.mode`. It is still refused: an older reader can't act on a value it doesn't understand.
- **A file outside the simple YAML form.** It is still refused.
- **The init skill.** It asks nothing new, and `init` doesn't fill the new key in.
- **A project with no version line.** Nothing changes for it except the wording of the refusal.

## Design

**The key.** One new optional setting:

```yaml
sdlc_version: 0.9.0
```

In `templates/sdlc.yaml` it is commented out, under this comment. sdlc 0.7.0 and older refuse the key even when it is empty, so a new project's file doesn't carry it:

```yaml
# The sdlc version these settings were written for. An sdlc older than it ignores the keys it
# doesn't know and says so; that version or a newer one refuses them as mistakes. Left out: every
# sdlc refuses a key it doesn't know. Set it to the version that added the newest key in this
# file. Needs sdlc 0.8.0 or later everywhere first: run `sdlc hooks install`, and replace
# .github/workflows/sdlc-ticket.yml, if there is one, with `sdlc ci-workflow`'s output.
# sdlc_version: 0.8.0
```

- **Form:** three numbers joined by dots, each of at most nine digits, with no `v`. Empty or absent means none.
- **This sdlc's version:** `sdlc.__version__`, which `tests/test_skeleton.py` already holds equal to `version` in `.claude-plugin/plugin.json`.
- **Comparison:** by the three numbers, not as text, so `0.10.0` is newer than `0.9.0`.

**The rule in `config.load`.** The signature stays `load(root: Path) -> dict[str, Any]`. It reads `sdlc_version` before it judges any other key, so the line can sit anywhere in the file.

| The file's `sdlc_version` | An unknown key, or an unknown sub-key of `worktrees` or `mutation` |
| --- | --- |
| None | Refused, as today |
| The same as this sdlc's version, or older | Refused, as today |
| Newer than this sdlc's version | Left out of the result, and named in a notice |

Known keys are read and checked the same way in every row.

**The result.** Two additions to the dict that `load` returns:

- `sdlc_version`: the file's version as text, or `None`. It is in `DEFAULTS` as `None`.
- `ignored_keys`: the names that were left out, in the file's order, with a sub-key written as `worktrees.name`. It is present only when something was left out, as `legacy_gates` is, so the template still reads as `DEFAULTS`.

**The messages.** With this sdlc at 0.8.0 and a file at `.claude/sdlc.yaml`:

The refusal of an unknown key. The first sentence is today's, with the version added:

```text
<path>: `feature_dir` is not a setting in sdlc v0.8.0. Settings: [<the known keys>]. If a newer sdlc added it, set `sdlc_version` to that version and an older sdlc will ignore the key, or update this one: `sdlc hooks install` moves the git hooks, `sdlc ci-workflow`'s output replaces the CI check, and the plugin updates in Claude Code.
```

A sub-key's refusal names it as `` `worktrees.name` `` and ends the same way.

The refusal of a bad version:

```text
<path>: `sdlc_version` must be a version such as 0.9.0, not 'v0.9'
```

The notice, on stderr, once in a process. It has its own once-flag, apart from the `gates` notice's, so a file with both prints both:

```text
sdlc: .claude/sdlc.yaml is written for sdlc v0.9.0 and this is v0.8.0, so these keys are ignored: `review_depth`, `worktrees.prune`. Update this sdlc to use them.
```

The session-start line, from `session.summary`. It is needed because the hook prints only what `summary` returns, and the loader's stderr never reaches the session:

```text
sdlc: this project's settings are written for sdlc v0.9.0 and this plugin is v0.8.0, so these keys are ignored: `review_depth`. Update the plugin.
```

`summary` becomes `summary(cwd: Path, *, settings_notice: bool = True) -> str | None`. With the notice on, it adds this line in every case where the settings were read and keys were ignored:

- on a ticket branch, after the ticket's lines;
- on a branch with no ticket folder, alone, where it says nothing today;
- on a branch with no ticket in a project that requires one, after that line;
- when `status.yaml` can't be read, after that line.

**`sdlc status`.** `cmd_status` prints `summary`'s text, or "this branch has no ticket folder" when there is none, and the skills read that line. So it calls `summary` with `settings_notice=False`, and its stdout stays as it is today. Whoever runs it still gets the loader's notice on stderr.

**What needs no change.** `sdlc/gate.py`, `sdlc/lookup.py` and the two scripts in `hooks/` are untouched, and `sdlc/cli.py` changes only that one call. Once `load` returns for a newer file, the gate decides as usual and the pinned commands run. `commit-msg`, `commit-check`, `pre-push` and `pr-check` all read the settings through the same `config.load`.

**The version.** A new settings key bumps the plugin's version in its PR ([docs/design.md](../../design.md), Releases). So `.claude-plugin/plugin.json` and `sdlc/__init__.py` go from 0.7.0 to 0.8.0, and the two tests that pin `v0.7.0` move with them. `tests/test_release_tag.py` uses `0.7.0` only as made-up data and stays.

**How it fails.**

- **A misspelled key, in a file with no version or a version this sdlc has reached:** refused by name, as today. The author's own plugin is such a reader, because they needed that version to know the newest key they set.
- **A misspelled key, read by an sdlc older than the file's version:** ignored and named in the notice. That reader can't tell it from a newer key. Example: the file says `sdlc_version: 0.9.0`, the hooks and CI are at 0.8.0, and someone commits `require_tickets: true`. Today the commit, the push and the PR check all stop. After this change they pass, and the typo can merge. From then on, every plugin at 0.9.0 or newer refuses the file: its `sdlc` commands exit 1, its edit gate lets edits through with a warning, and its session start says it can't read the project's state, until the key is fixed. A teammate at 0.8.0 sees the typo listed among the ignored keys.
- **A version far ahead of any release, such as `80.0.0` for `0.8.0`:** every reader ignores unknown keys, and every session start says which.
- **A project sets a newer key and forgets the version line:** older readers refuse it as today, and the message now names the two ways out.
- **A newer key that tightens a check:** an older hook or CI check doesn't apply it until its `rev` moves. It had no code for that key either way. The session-start hook already names a hook `rev` that isn't the plugin's version; nothing names a stale CI check.
- **A passing git hook's output is hidden** by pre-commit and prek. So under the hooks the notice is seen only when the hook fails for another reason. The session-start line is where a developer sees it.

## Decisions

- **D1. An older sdlc ignores unknown keys when the file names a newer version,** over the issue's two options. The author chose it. A typo is still an error for every up-to-date reader, the gate stays on, and the hooks and CI keep running for an older reader. The cost is one key that the project sets by hand. Set aside:
  - **Always warn and ignore, with no new key** (the issue's first option). It is the least to build, with nothing to keep up. But no reader can tell a typo from a newer key, so a misspelled `protected_paths` or `require_ticket` is only ever a warning, which a passing git hook hides.
  - **A minimum version that refuses with a clear message** (the issue's second option). The hooks and CI still fail until their `rev` moves, the edit gate stays off for an older plugin, and the key is set by hand all the same.
- **D2. The name `sdlc_version` over `min_version`,** because an older reader still runs, so the version is not a minimum.
- **D3. Sub-keys of `worktrees` and `mutation` follow the same rule** over top-level keys only, because a newer sdlc can add either kind and the cost is the same check.
- **D4. `init` leaves the key out, and the template carries it commented out,** over writing the plugin's version into each new project. A version in the template would be rewritten at every release, and `templates/**` is a breaking path. A project sets the line when it adopts a key that some reader doesn't have yet. The line is commented out, not empty, because sdlc 0.7.0 and older refuse the key itself (changed after the code review, on the author's word).
- **D5. A notice plus a session-start line** over stderr alone, because neither the session-start hook's stderr nor a passing git hook's output is shown.
- **D6. One exact form for the version, `N.N.N`,** over also taking `v0.9.0` or `0.9`, because one form needs one check and the refusal shows the form.
- **D7. No table of which version added which key** over checking that the version line covers the keys in use. It would have to be kept by hand for every key, and a wrong line already fails in a way that explains itself.

## Behaviour

Examples take this sdlc as 0.8.0.

- **R1.** With no `sdlc_version`, an unknown top-level key is refused by name, and so is an unknown sub-key of `worktrees` or `mutation`.
- **R2.** That refusal names this sdlc's version and both ways out: setting `sdlc_version`, and updating this sdlc.
- **R3.** With `sdlc_version` the same as this sdlc's version or older, an unknown key is refused as in R1 and R2, and the message blames that key, not `sdlc_version`. Example: `sdlc_version: 0.8.0` then `feature_dir: features` is refused for `feature_dir`.
- **R4.** With `sdlc_version` newer than this sdlc's version, unknown top-level keys and unknown sub-keys of `worktrees` and `mutation` are left out, and every known key is read as usual. This holds wherever the version line sits in the file. Versions compare by number: `0.10.0` is newer than `0.9.0`.
- **R5.** Under R4, a known key with a bad value is still refused. Example: `sdlc_version: 9.0.0` with `worktrees: {mode: sometimes}` is refused for the mode.
- **R6.** Under R4, one notice goes to stderr in a process. It names the file's version, this sdlc's version and each ignored key. When nothing was ignored, nothing is printed.
- **R7.** The result holds `sdlc_version` as the file's text, or `None` when the key is absent or empty. It holds `ignored_keys` only when keys were ignored, with a sub-key as `worktrees.name`.
- **R8.** An `sdlc_version` that isn't three numbers joined by dots is refused, whatever else the file holds. Examples: `0.9`, `v0.9.0`, `1`, `[0, 9, 0]`.
- **R9.** With an R4 file, the edit gate still blocks a source edit before the design is accepted, and no longer answers "not checking this edit".
- **R10.** With an R4 file, `sdlc commit-msg` exits 0 and adds the ticket footer.
- **R11.** With an R4 file that has ignored keys, the session-start hook prints the line that names both versions and the keys: after the ticket's lines on a ticket branch, alone on a branch with no ticket folder, after the "no ticket" line in a project that requires a ticket, and after the "can't read this ticket's state" line.
- **R12.** The settings template carries `sdlc_version` commented out, under a comment that says what the key does and that every reader must be at 0.8.0 or newer first. The template still reads as the defaults, and an sdlc that doesn't know the key can read it.
- **R13.** The plugin's version is 0.8.0 in `.claude-plugin/plugin.json` and in `sdlc.__version__`.
- **R14.** With an R4 file, `sdlc status` prints on stdout what it prints today: the ticket's line, or "this branch has no ticket folder". The ignored keys are named only on stderr.
- **R15.** With an R4 file, `sdlc pr-check` judges the PR as usual and passes one that meets its rules.

## Plan

### Batch 1: the version line and the rule

- **Mark:** red-first
- **Files:** `sdlc/config.py`, `sdlc/__init__.py`, `.claude-plugin/plugin.json`, `templates/sdlc.yaml`, `tests/test_config_and_lookup.py`, `tests/test_gate.py`, `tests/test_commits.py`, `tests/test_pr_check.py`, `tests/test_githooks.py`, `tests/test_hooks.py`
- **Tests:**
  - `tests/test_config_and_lookup.py::test_an_unknown_key_is_refused_by_name` (R1; it exists and stays green, so it is not in the red run)
  - `tests/test_config_and_lookup.py::test_a_refusal_names_this_version_and_the_ways_out` (R1, R2; for a top-level key and for a sub-key)
  - `tests/test_config_and_lookup.py::test_an_unknown_key_is_refused_at_or_above_the_files_version` (R3)
  - `tests/test_config_and_lookup.py::test_an_older_sdlc_ignores_keys_it_does_not_know` (R4)
  - `tests/test_config_and_lookup.py::test_a_bad_value_is_refused_under_a_newer_version` (R5)
  - `tests/test_config_and_lookup.py::test_ignored_keys_are_named_once_on_stderr` (R6)
  - `tests/test_config_and_lookup.py::test_the_result_holds_the_version_and_the_ignored_keys` (R7)
  - `tests/test_config_and_lookup.py::test_a_malformed_sdlc_version_is_refused` (R8)
  - `tests/test_gate.py::test_the_gate_holds_under_settings_for_a_newer_sdlc` (R9)
  - `tests/test_commits.py::test_commit_msg_runs_under_settings_for_a_newer_sdlc` (R10)
  - `tests/test_pr_check.py::test_pr_check_runs_under_settings_for_a_newer_sdlc` (R15)
  - `tests/test_hooks.py::test_the_status_command_keeps_its_output_under_a_newer_version` (R14; on a ticket branch and on a branch with no ticket folder. It fails today, when `sdlc status` says it can't read the project's state, and it then guards batch 2's change to `cmd_status`)
  - `tests/test_config_and_lookup.py::test_the_template_has_the_sdlc_version_setting_with_a_comment` (R12; the commented line is there, and the comment above it names 0.8.0, `sdlc hooks install` and `sdlc ci-workflow`)
  - `tests/test_templates.py::test_the_settings_template_reads_as_the_defaults` (R12; it exists and stays green, so it is not in the red run)
  - `tests/test_githooks.py::test_rev_and_repo_come_from_the_plugin_manifest` (R13; it exists and pins `0.7.0` today)
- **Red first:** today every file with `sdlc_version` is refused for that key, and the refusal lists the settings, `models` among them. So three tests must assert on the new text to fail before the code: R3's on the refusal blaming `feature_dir` and not `sdlc_version`, R5's on `worktrees.mode` with the bad value, and R8's on "must be a version such as". R6's test loads the file twice in a subprocess, as `tests/test_checks.py` does for the `gates` notice, because the once-flag outlives a test in the same process.
- **Notes:** `tests/test_hooks.py` gets the R14 test and moves its pinned `v0.7.0`. The commit is marked breaking, because `templates/**` and `.claude-plugin/**` are breaking paths: a project that sets `sdlc_version` can't be read by sdlc older than 0.8.0. `sdlc/config.py` is the one protected path in this ticket.

### Batch 2: the session-start line

- **Mark:** red-first
- **Files:** `sdlc/session.py`, `sdlc/cli.py`, `tests/test_hooks.py`
- **Tests:**
  - `tests/test_hooks.py::test_session_start_names_the_keys_an_older_plugin_ignores` (R11; on a ticket branch)
  - `tests/test_hooks.py::test_session_start_names_ignored_keys_without_a_ticket_line` (R11; the three other cases)

### Batch 3: the product's design

- **Mark:** none, because it changes only `docs/design.md`.
- **Files:** `docs/design.md`
- **Tests:** none. It gets a row under Decisions taken, `sdlc_version` in the example under Per-project settings, a sentence under Releases on how a project adopts a newer key, and a line under Failure handling for settings written for a newer sdlc.

## Risk and revert

- **One last ordered rollout.** Readers at 0.7.0 or older refuse `sdlc_version` like any unknown key. A project sets the line only after every reader is at 0.8.0 or newer: the plugin, the hook `rev` (`sdlc hooks install`) and the CI check (replaced by hand with `sdlc ci-workflow`'s output). The template's comment says so.
- **A revert strands projects that set the line.** After a `git revert`, or a move back to a `rev` older than 0.8.0, a file with `sdlc_version` is refused by every reader: commits, pushes and PR checks stop, and the edit gate goes off. The way back is to remove the line from the project's settings, and any key newer than its readers.
- **Lag is quiet in CI.** An older CI check that ignores a key passes with the notice in its log. The check keeps every rule it has code for.
- **A typo can merge past older hooks and CI.** Once the file's version is above the hook and CI `rev`, those readers no longer stop a misspelled key. The first up-to-date plugin that reads the file refuses it by name. Keeping the hook and CI `rev` at the file's version closes this, and the session-start hook already names a stale hook `rev`.

## Review

Reviewer: 7 findings (0 blockers, 3 majors, 4 nits), 2026-12-05
