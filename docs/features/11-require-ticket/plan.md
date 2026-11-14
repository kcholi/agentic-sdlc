# Plan: Require a ticket: no source edits or pushes on a branch without an issue

Issue #11. As of 2026-11-14. Builds [spec.md](spec.md).

## What was found

Facts from reading the code that shape the plan:

- **Settings.** `sdlc/config.py` has `DEFAULTS`, a `LISTS` tuple of list keys, and `_validate`. `yamlish` reads `true` and `false` as booleans and `[2024]` as a list holding an int. `tests/test_templates.py::test_the_settings_template_reads_as_the_defaults` requires `templates/sdlc.yaml` to load to exactly `config.DEFAULTS`, so the template and `DEFAULTS` must change together (batch 1).
- **Ticket test.** `lookup.ticket_from_branch(branch, pattern)` is `re.match(f"({pattern})(?:-|$)", branch)`, so the id must be followed by `-` or the end of the name. `lookup.locate` returns `Located(root, branch, ticket, folder, config)`. `branch` is `None` when git can't name it and `"HEAD"` when detached. `paths.matches_any(path, globs)` is the glob matcher (`*` stays inside one `/`, `**` crosses). `lookup` doesn't import `paths` yet.
- **The gate.** `gate.decide` returns `Decision()` (allow) when `found.root`, `found.ticket` or `found.folder` is `None`, before it works out the file's path. `hooks/gate.py` turns a blocked `Decision` into exit 2 and prints `message`, so it needs no change.
- **Bypass.** `bypass.grant(root, folder, session_id, reason, date)` records the reason in `status.yaml` and writes the marker `.sdlc/bypass/<session>` plus `.sdlc/.gitignore`. `bypass.is_granted(root, session_id)` reads it. `cli.cmd_bypass` raises `BypassError("this branch has no feature folder, so there is no gate to open")` when there is no folder, and `tests/test_hooks.py::test_the_bypass_command_refuses_off_a_ticket_branch` pins that message. `skills/bypass/SKILL.md` says the command appends to `status.yaml`.
- **Pre-push.** `cli.cmd_pre_push` skips a line whose local sha is all zeros or whose local ref isn't under `refs/heads/`, and ignores the remote ref (`_remote_ref`). `commits.ZERO` is the zero sha. Problems are collected in a list and `_report` prints them and returns 1.
- **Session start.** `session.summary` returns `None` when `found.folder is None`, which is also the ticketless case.
- **`sdlc start`.** `cmd_start` loads `cfg`, checks `ticket_pattern`, the slug and an existing folder, and then makes the branch. It never calls the tracker today. `tracker.get(cfg, root)` raises `TrackerError` for any tracker but `github`. `GitHub.get_issue` does `json.loads(...)` and `raw["number"]` with no guard, so a malformed reply raises `JSONDecodeError` or `KeyError`, which `cli.ERRORS` doesn't catch. `tracker.TrackerError` is already in `cli.ERRORS`, so it exits 1 with its message.
- **Test helpers.** `tests/conftest.py` has the `repo` fixture (a repo on `main` with the machine's git hooks switched off) and `feature`. Tests call the CLI as `subprocess.run([sys.executable, bin/sdlc, ...])`, with local `sdlc()` helpers in `test_commits.py` and `test_worktree.py`, and `run(SDLC, ...)` in `test_hooks.py`. The fake `gh` (`FAKE_GH`, the `gh` fixture) lives in `tests/test_tracker.py` and answers `issue view` with state `OPEN` and always with number 34. `tests/test_build.py` has its own, smaller `FAKE_GH` and `gh` fixture, with no failure switch.
- **Commit rules.** `.claude/sdlc.yaml` lists `skills/**`, `hooks/**`, `templates/**` and others as `breaking_paths`, so a commit that touches `templates/sdlc.yaml` (batch 1), `skills/bypass/SKILL.md` (batch 4) or `skills/init` and `skills/triage` (batch 8) must carry `!` after the type or a `BREAKING CHANGE:` footer. The gates are `uv run ruff check` and `uv run pytest -q`.
- **Different from the spec's assumptions.** Nothing material. The spec's gate tests go in `tests/test_gate.py`, the bypass, session and hook tests in `tests/test_hooks.py`, the pre-push tests in `tests/test_commits.py` and the `sdlc start` tests in `tests/test_worktree.py`, as those files already hold the neighbouring tests.

## Batches

### Batch 1: the two settings and their template

- **Mark:** red-first
- **Files:**
  - `sdlc/config.py`: add `"require_ticket": False` and `"exempt_branches": []` to `DEFAULTS`; add `"exempt_branches"` to `LISTS`; in `_validate`, raise `ConfigError` when `require_ticket` is not a `bool` and when any `exempt_branches` entry is not a `str`.
  - `templates/sdlc.yaml`: add the two keys with a comment each.
  - `tests/test_config_and_lookup.py`: new tests.
- **Tests:**
  - `tests/test_config_and_lookup.py::test_the_two_ticket_settings_default_to_off_and_empty` proves R1: `config.load` of an empty folder gives `require_ticket is False` and `exempt_branches == []`.
  - `tests/test_config_and_lookup.py::test_require_ticket_and_exempt_branches_are_read` proves R1: a file with `require_ticket: true` and `exempt_branches: [main, "release/**"]` gives `True` and `["main", "release/**"]`.
  - `tests/test_config_and_lookup.py::test_require_ticket_must_be_true_or_false` proves R1: `require_ticket: maybe` raises `ConfigError` whose text contains `require_ticket`.
  - `tests/test_config_and_lookup.py::test_an_exempt_entry_must_be_text` proves R1: `exempt_branches: [2024]` raises `ConfigError` whose text contains `exempt_branches`.
  - `tests/test_config_and_lookup.py::test_the_template_has_both_ticket_settings_with_a_comment_each` proves R13: the template text has the line `require_ticket: false` and the line `exempt_branches: []`, and each is directly preceded by a comment line (`#`).
  - `tests/test_templates.py::test_the_settings_template_reads_as_the_defaults` (exists) also proves R13: it fails until the template and `DEFAULTS` agree, so it is the check that the template loads.
- **Steps:**
  1. Write the five new tests. Run `uv run pytest -q tests/test_config_and_lookup.py` and see them fail.
  2. In `config.py` add the two defaults after `"models"`, and `"exempt_branches"` to `LISTS`. The generic list handling then reads the new list key, and `require_ticket` falls into the final `else: cfg[key] = value`.
  3. At the end of `_validate` add: if `not isinstance(cfg["require_ticket"], bool)`, raise `ConfigError(f"{path}: `require_ticket` must be true or false")`; for each entry of `cfg["exempt_branches"]` that is not a `str`, raise `ConfigError(f"{path}: `exempt_branches` entries must be text, not {entry!r}")`.
  4. In `templates/sdlc.yaml`, after the `tier_rules` block and before `breaking_paths`, add:

     ```yaml
     # Require every branch to start from a ticket. A branch has one when its name begins with a
     # ticket id and then `-` or the end of the name (11-fix-wheels). When on, edits outside
     # open_paths, and pushes, are refused on any other branch, `main` included, so list `main`
     # under exempt_branches if the project pushes it.
     require_ticket: false

     # Branches that need no ticket when require_ticket is on, as globs on the whole branch name.
     # `*` stays inside one `/` segment and `**` crosses them: `release/*` does not cover
     # `release/1.2/rc`, `release/**` does.
     exempt_branches: []
     ```
  5. Run both gates. Commit as `feat(config)!: add require_ticket and exempt_branches` with a `BREAKING CHANGE:` footer saying an older plugin rejects the two keys.

### Batch 2: the "lacks a ticket" test

- **Mark:** red-first
- **Files:**
  - `sdlc/lookup.py`: add `lacks_ticket`; import `paths`.
  - `tests/test_config_and_lookup.py`: new tests.
- **Tests:**
  - `tests/test_config_and_lookup.py::test_lacks_ticket_is_never_true_with_the_setting_off` proves R2: for each of `fix-wheels`, `main`, `34-x`, `HEAD`, `None`, `lacks_ticket(cfg, branch)` is `False` with `require_ticket` off.
  - `tests/test_config_and_lookup.py::test_lacks_ticket_with_the_setting_on` proves R6 and R8: parametrized on `(branch, expected)` with the setting on and no exemptions: `fix-wheels` True, `main` True, `feature/11-foo` True, `11_fix` True, `11.x` True, `11foo` True, `2024cleanup` True, `34-x` False, `34` False, `2024-cleanup` False.
  - `tests/test_config_and_lookup.py::test_an_exempt_branch_has_no_missing_ticket` proves R7: with `exempt_branches=["main", "release/**", "hotfix/*"]`, `main`, `release/1.2/rc` and `hotfix/x` are False, and `hotfix/a/b` and `fix-wheels` are True; with `["release/*"]`, `release/1.2/rc` is True.
  - `tests/test_config_and_lookup.py::test_lacks_ticket_does_not_judge_an_unknown_or_detached_branch` proves R9: with the setting on, `lacks_ticket(cfg, None)` and `lacks_ticket(cfg, "HEAD")` are False.
  - `tests/test_config_and_lookup.py::test_lacks_ticket_follows_the_ticket_pattern` proves R8: with `ticket_pattern=r"[A-Z]+-\d+"`, `PROJ-123-fix` is False and `34-x` is True.
- **Steps:**
  1. Write the tests, using `cfg = config.load("/nonexistent")` copies with the two keys overridden. See them fail with `AttributeError`.
  2. In `lookup.py` change the import to `from sdlc import config, paths` and add, after `ticket_from_branch`:

     ```python
     def lacks_ticket(cfg: dict[str, Any], branch: str | None) -> bool:
         """Whether a project that requires a ticket has none for this branch."""
         if not cfg["require_ticket"] or branch is None or branch == "HEAD":
             return False
         if ticket_from_branch(branch, cfg["ticket_pattern"]) is not None:
             return False
         return not paths.matches_any(branch, cfg["exempt_branches"])
     ```
  3. Run both gates. Commit as `feat(lookup): say when a branch lacks a required ticket`.

### Batch 3: the edit gate

- **Mark:** red-first
- **Files:**
  - `sdlc/gate.py`: restructure `decide`; add `_without_ticket`.
  - `tests/test_gate.py`: new tests.
  - `tests/test_hooks.py`: one hook test.
- **Tests:**
  - `tests/test_gate.py::test_with_the_setting_off_a_ticketless_branch_is_not_checked` proves R2: on `main` and on `fix-wheels` with no settings file, an edit to `src/app.py` is not blocked.
  - `tests/test_gate.py::test_an_edit_outside_the_open_paths_is_blocked_without_a_ticket` proves R3 and R6: with `require_ticket: true`, on `main` and on `fix-wheels`, an edit to `src/app.py` is blocked; the message contains the branch name, `no ticket`, `/sdlc:triage`, `/sdlc:bypass` and `.claude/sdlc.yaml`.
  - `tests/test_gate.py::test_the_settings_file_is_refused_without_a_ticket` proves R3: an edit to `.claude/sdlc.yaml` on `fix-wheels` is blocked.
  - `tests/test_gate.py::test_an_open_path_is_allowed_without_a_ticket` proves R4: an edit to `docs/notes.md` on `fix-wheels` is not blocked.
  - `tests/test_gate.py::test_a_granted_bypass_opens_the_gate_without_a_ticket` proves R5: after writing the marker file `.sdlc/bypass/s1` (text `why`) in the repo, the edit to `src/app.py` is not blocked for session `s1` and is blocked for session `s2`.
  - `tests/test_gate.py::test_an_exempt_branch_is_not_blocked` proves R7: with `exempt_branches: [main]`, an edit on `main` is not blocked.
  - `tests/test_gate.py::test_a_numbered_branch_with_no_folder_is_not_blocked` proves R8: on `34-typo` (no feature folder, as tier 0) with the setting on, an edit to `src/app.py` is not blocked.
  - `tests/test_gate.py::test_a_ticketed_branch_is_gated_as_before` proves R8: the `feature` fixture with the setting on at stage `spec` still blocks `src/app.py` with the existing message (contains `plan is accepted`).
  - `tests/test_gate.py::test_a_detached_head_and_a_repo_with_no_commits_are_not_blocked` proves R9: after `git switch --detach`, and in a fresh `git init` repo with no commit, both with the setting on, an edit to `src/app.py` is not blocked.
  - `tests/test_gate.py::test_a_path_outside_the_repository_is_not_blocked` proves R3's limit (the gate's existing rule): with the setting on, an edit to a file in `tmp_path` outside the repo is not blocked.
  - `tests/test_gate.py::test_open_paths_are_judged_from_a_linked_worktree` proves R3 and R4: from a worktree made with `git worktree add` on branch `fix-wheels`, with the setting on, `docs/a.md` is allowed and `src/a.py` is blocked.
  - `tests/test_gate.py::test_a_bad_require_ticket_warns_and_does_not_block` proves R1's failure path: with `require_ticket: maybe` on `fix-wheels`, the decision is not blocked and its `warning` contains `require_ticket`.
  - `tests/test_hooks.py::test_the_gate_hook_blocks_a_ticketless_branch_with_exit_two` proves R3 through the hook, with no change to `hooks/gate.py`: the hook run on an edit event on `fix-wheels` exits 2, and stderr contains `/sdlc:triage`.
- **Steps:**
  1. Write the tests. In `test_gate.py` add a helper `require(repo, exempt=None)` that writes `.claude/sdlc.yaml` with `require_ticket: true` and, if given, `exempt_branches: [<exempt>]`. See them fail.
  2. In `gate.py` restructure `decide` so that, after `lookup.locate`:
     - `if found.root is None or found.config is None: return Decision()`;
     - compute `target` and `relative` as now (an unrelated `ValueError` still returns `Decision()`);
     - `if found.ticket is None: return _without_ticket(found, relative, session_id)`;
     - `if found.folder is None: return Decision()`;
     - the rest of `decide` is unchanged (it needs `found.folder`).
  3. Add `_without_ticket(found, relative, session_id) -> Decision`: if `not lookup.lacks_ticket(found.config, found.branch)` return `Decision()`; if `paths.matches_any(relative, found.config["open_paths"])` or `bypass.is_granted(found.root, session_id)` return `Decision()`; otherwise return a blocked `Decision` with the message:

     > sdlc gate: branch `{branch}` has no ticket, and this project requires one. `{relative}` is outside the open paths {open_paths}, so the edit is refused; `.claude/sdlc.yaml` is under the same gate. Start a ticket with /sdlc:triage. Only the author can open the gate, with /sdlc:bypass <reason>.
  4. Run both gates. Commit as `feat(gate): refuse source edits on a branch with no ticket`.

### Batch 4: bypass on a branch with no ticket

- **Mark:** red-first
- **Files:**
  - `sdlc/bypass.py`: add `grant_without_ticket`; factor the marker write out of `grant`.
  - `sdlc/cli.py`: `cmd_bypass`.
  - `skills/bypass/SKILL.md`: say the marker-only case.
  - `tests/test_hooks.py`: new tests.
- **Tests:**
  - `tests/test_hooks.py::test_bypass_on_a_ticketless_branch_writes_only_the_marker` proves R15: with the setting on, on `fix-wheels`, `sdlc bypass --session s1 --reason "set up"` exits 0, the file `.sdlc/bypass/s1` exists and contains `set up`, no `status.yaml` exists in the repo, and `.sdlc` does not show in `git status --short --untracked-files=all`.
  - `tests/test_hooks.py::test_that_bypass_opens_the_gate_for_that_session_only` proves R5 and R15: after it, the gate hook allows `src/app.py` for session `s1` and blocks it for `s2`.
  - `tests/test_hooks.py::test_bypass_with_no_reason_is_refused_without_a_ticket` proves R15: `--reason ""` exits 1 and stderr contains `reason`.
  - `tests/test_hooks.py::test_bypass_still_refuses_with_the_setting_off` proves R2 and R15: on `fix-wheels` with no settings file, it exits 1 and stderr contains `no feature folder` (the existing `test_the_bypass_command_refuses_off_a_ticket_branch` on `main` stays as it is).
  - `tests/test_hooks.py::test_bypass_still_refuses_on_a_numbered_branch_with_no_folder` proves R15: on `34-typo` with the setting on, it exits 1 and stderr contains `no feature folder`.
  - `tests/test_hooks.py::test_a_bad_session_id_changes_nothing` proves R15's "as today": with `--session "bad id"`, on a ticketed branch `status.yaml` is byte-for-byte unchanged and no `.sdlc/bypass/` file exists, and on `fix-wheels` with the setting on, no `.sdlc/bypass/` file exists; both exit 1 with stderr containing `session id`.
  - `tests/test_hooks.py::test_bypass_on_a_ticketed_branch_still_records_the_reason` proves R15's "as today": the existing `test_the_bypass_command_opens_the_gate_for_the_session` still passes, and with the setting on in that repo the `status.yaml` still holds the reason.
- **Steps:**
  1. Write the tests, with a helper `ticketless(repo)` that writes the settings file and switches to `fix-wheels`. See them fail.
  2. In `bypass.py` add `_write_marker(root, marker, reason)`, which takes the marker path that `_marker` has already validated, and holds the lines of `grant` after `marker = _marker(...)` that make the folder, the `.sdlc/.gitignore` and the marker. `grant` keeps `marker = _marker(root, session_id)` as its first line, so a bad session id is refused before `status.yaml` is read or saved, as today, and calls `_write_marker(root, marker, reason)` after `status.save`. Add:

     ```python
     def grant_without_ticket(root: Path, session_id: str | None, reason: str) -> None:
         """The marker alone, for a branch with no ticket: there is no status.yaml to record in."""
         if not reason.strip():
             raise BypassError("a bypass needs a reason")
         _write_marker(root, _marker(root, session_id), reason)
     ```
  3. In `cmd_bypass`, when `found.folder is None`: if `found.config is not None and lookup.lacks_ticket(found.config, found.branch)`, call `bypass.grant_without_ticket(found.root, args.session, args.reason)`, print `The gate is open for this session on a branch with no ticket. The reason is kept only in .sdlc/bypass/: {reason}` and return 0; otherwise raise the existing `BypassError`.
  4. In `skills/bypass/SKILL.md`, after the sentence about `status.yaml`, add one: on a branch with no ticket (a project that requires one) the command writes the marker only, and there is no `status.yaml` change to keep.
  5. Run both gates. Commit as `feat(bypass)!: let the author bypass the gate on a branch with no ticket` with a `BREAKING CHANGE:` footer naming `skills/bypass`.

### Batch 5: the pre-push check

- **Mark:** red-first
- **Files:**
  - `sdlc/cli.py`: `cmd_pre_push`.
  - `tests/test_commits.py`: new tests.
- **Tests** (each feeds ref lines on stdin to `sdlc pre-push` in a repo with a commit `feat: a thing`, and the settings file `require_ticket: true` unless said otherwise. `commits.check` refuses a commit with no `Refs:` footer when the local branch is numbered, so in any test whose local ref is a numbered branch (`11-foo`) the commit is `feat: a thing` with the footer `Refs: #11`. Every case that expects exit 1 for the new check also asserts that stderr names the remote branch and `/sdlc:triage`, so that a footer error cannot pass for it):
  - `tests/test_commits.py::test_pre_push_refuses_a_branch_with_no_ticket` proves R10: `refs/heads/fix-wheels` to `refs/heads/fix-wheels` exits 1; stderr names `fix-wheels` and `/sdlc:triage`; the commit itself is valid.
  - `tests/test_commits.py::test_pre_push_judges_the_remote_name` proves R10: `refs/heads/fix-wheels` to `refs/heads/11-foo` exits 0, and `refs/heads/11-foo` to `refs/heads/fix-wheels` exits 1.
  - `tests/test_commits.py::test_pre_push_judges_a_sha_pushed_to_a_branch` proves R10: `<sha>` to `refs/heads/fix-wheels` exits 1, and `<sha>` to `refs/heads/11-x` exits 0; the same with the local ref `HEAD~1` and with `HEAD`, which `git push origin HEAD:fix-wheels` sends.
  - `tests/test_commits.py::test_pre_push_does_not_judge_tags_or_other_refs_or_deletions` proves R10: a tag line, a `refs/for/main` remote line and a deletion line (local sha zeros) all exit 0.
  - `tests/test_commits.py::test_pre_push_passes_an_exempt_branch` proves R7: with `exempt_branches: [main]`, pushing `refs/heads/main` exits 0.
  - `tests/test_commits.py::test_pre_push_judges_main_like_any_branch` proves R6: with the setting on and no exemptions, `refs/heads/main` exits 1.
  - `tests/test_commits.py::test_pre_push_with_the_setting_off_does_not_check_names` proves R2: no settings file, `refs/heads/fix-wheels` exits 0.
  - `tests/test_commits.py::test_pre_push_stops_on_a_bad_require_ticket` proves R1's failure path: `require_ticket: maybe` exits 1 and stderr contains `require_ticket`.
- **Steps:**
  1. Write the tests, reusing the file's `commit()` and `sdlc()` helpers and a local `settings(repo, text)` that writes `.claude/sdlc.yaml`. See them fail.
  2. In `cmd_pre_push` change `_remote_ref` to `remote_ref`. After the `parts` unpack, add `if local_sha == commits.ZERO: continue`. Then, if `remote_ref.startswith("refs/heads/")`, set `name = remote_ref[len("refs/heads/"):]` and, `if lookup.lacks_ticket(cfg, name)`, append: ``f"branch `{name}` has no ticket, and this project requires one. Start it with /sdlc:triage, or push it under a name that begins with its ticket id"``. Then `if not local_ref.startswith("refs/heads/"): continue`, and the rest of the loop as it is. The existing first `if` becomes just the second condition.
  3. Run both gates. Commit as `feat(hooks): refuse to push a branch with no ticket`. (`sdlc/cli.py` is not a breaking path.)

### Batch 6: the session-start line

- **Mark:** red-first
- **Files:**
  - `sdlc/session.py`: `summary`.
  - `tests/test_hooks.py`: new tests.
- **Tests:**
  - `tests/test_hooks.py::test_session_start_names_a_ticketless_branch` proves R12: with the setting on, on `fix-wheels`, `session_start.py` prints exactly one line containing `fix-wheels`, `source edits` and `/sdlc:triage`; run twice, once with no git hooks installed and once after `sdlc hooks install`; R12 says the one line is returned instead of the line about git hooks, so in neither run is there another line.
  - `tests/test_hooks.py::test_session_start_says_nothing_for_an_exempt_branch` proves R7 and R12: with `exempt_branches: [main]` on `main`, stdout is empty.
  - `tests/test_hooks.py::test_session_start_says_nothing_on_a_numbered_branch_with_no_folder` proves R12: on `34-typo` with the setting on, stdout is empty.
  - `tests/test_hooks.py::test_session_start_says_nothing_with_the_setting_off` proves R2: on `fix-wheels` with no settings file, stdout is empty (the existing test for `main` stays).
  - `tests/test_hooks.py::test_session_start_reports_a_bad_require_ticket_and_does_not_fail` proves R1's failure path: `require_ticket: maybe` gives exit 0 and a line containing `can't read this project's state`.
- **Steps:**
  1. Write the tests. See them fail.
  2. In `session.summary`, replace `if found.folder is None: return None` with: if `found.folder is None`, then if `found.config is not None and lookup.lacks_ticket(found.config, found.branch)` return ``f"sdlc: branch `{found.branch}` has no ticket, and this project requires one, so source edits outside {found.config['open_paths']} are refused. Start one with /sdlc:triage."`` else return `None`.
  3. Run both gates. Commit as `feat(session): say when a branch has no ticket`.

### Batch 7: `sdlc start` confirms the issue is open

- **Mark:** red-first
- **Files:**
  - `sdlc/tracker.py`: make `get_issue` turn an unreadable reply into a `TrackerError`. `get` is unchanged.
  - `sdlc/cli.py`: `cmd_start`.
  - `tests/conftest.py`: move `FAKE_GH` and the `gh` fixture here from `tests/test_tracker.py` (it then needs `json`, `os`, `stat` and `pytest` imported), and add two environment switches to the fake: `FAKE_GH_ISSUE_STATE` (default `OPEN`) and `FAKE_GH_ISSUE_RAW` (when set, `issue view` prints it as is).
  - `tests/test_tracker.py`: delete the moved fixture, and then any import that `ruff` reports as unused (`json`, `os` and `stat` are used elsewhere in the file at the time of writing, so check); add one test.
  - `tests/test_build.py`: not changed. Its module-level `gh` fixture shadows the one in `conftest.py`, so it keeps working and keeps its own fake.
  - `tests/test_worktree.py`: new start tests.
- **Tests:**
  - `tests/test_tracker.py::test_an_unreadable_issue_reply_is_a_tracker_error` proves R11: parametrised over `FAKE_GH_ISSUE_RAW` set to `not json`, `{}`, `{"number":34,"title":"t","labels":[]}` (every field but `state`), `null` and `[]`, `get_issue("34")` raises `TrackerError` whose text contains `can't be read`; for the reply with no `state`, the text also contains `state`.
  - `tests/test_worktree.py::test_start_with_the_setting_on_checks_the_issue_is_open` proves R11: with `require_ticket: true` and the fake `gh`, `start --ticket 34` exits 0, makes the branch, and the fake saw one call `["issue", "view", "34", ...]`.
  - `tests/test_worktree.py::test_start_refuses_a_closed_issue` proves R11: with `FAKE_GH_ISSUE_STATE=CLOSED`, it exits 1, stderr contains `closed`, and no branch `34-x` and no folder exist.
  - `tests/test_worktree.py::test_start_refuses_when_the_tracker_cant_confirm_the_issue` proves R11: with `FAKE_GH_FAIL=1`, and again with `FAKE_GH_ISSUE_RAW=not json`, it exits 1, stderr contains `could not confirm that issue 34 is open`, and no branch or folder exist.
  - `tests/test_worktree.py::test_start_with_the_setting_off_makes_no_tracker_call` proves R2: with no settings file and the fake `gh`, it exits 0 and the fake saw no calls.
  - `tests/test_worktree.py::test_start_skips_the_check_for_a_tracker_with_no_implementation` proves R11: with `require_ticket: true` and `tracker: jira`, `ticket_pattern: '[A-Z]+-\d+'`, `start --ticket PROJ-12` exits 0, stdout contains `has no implementation`, and the fake saw no calls.
- **Steps:**
  1. Move the fake and fixture to `conftest.py`, extending the fake's `issue view` branch to read the two environment switches; check `uv run pytest -q tests/test_tracker.py` still passes unchanged in meaning. This is a refactor within the batch, and the first red run is the new tests.
  2. Write the new tests. In `test_worktree.py` add a `settings(repo, text)` helper. See them fail.
  3. In `tracker.py`, in `get_issue`, call `self._run(...)` first, then wrap the `json.loads` and the field reads in `try ... except (ValueError, KeyError, TypeError) as error: raise TrackerError(f"`gh issue view` gave a reply that can't be read: {error}") from error`.
  4. In `cmd_start`, after the existing-folder check and before `status.new`, add: `if cfg["require_ticket"]:` and then either, when `cfg["tracker"] != "github"` (the one tracker that `tracker.get` builds), print ``f"note: the tracker `{cfg['tracker']}` has no implementation, so ticket {args.ticket} was not confirmed."``; or call `tracker.get(cfg, root).get_issue(args.ticket)` inside `try`, re-raising a `TrackerError` as `TrackerError(f"could not confirm that issue {args.ticket} is open: {error}")`, and raise `UsageError(f"issue {args.ticket} is {issue.state.lower()}, not open")` when `issue.state != "OPEN"`.
  5. Run both gates. Commit as `feat(start): confirm a ticket's issue is open when a ticket is required`.

### Batch 8: the skills say how the setting works

- **Mark:** none
  The change is prose in two skills. R14 is wording that the spec says is not tested automatically, and `tests/test_templates.py` already runs its structural checks on every skill (a name, a description, only `sdlc` commands that exist, only templates that exist), which this batch must keep passing.
- **Files:**
  - `skills/init/SKILL.md`: ask about the two settings; say what the answers mean.
  - `skills/triage/SKILL.md`: say what a "no ticket" refusal means.
- **Tests:** none. Run `uv run pytest -q tests/test_templates.py` after the edit to see the structural checks pass.
- **Steps:**
  1. In `skills/init/SKILL.md` step 3, add question 5: "Require every branch to start from a ticket? (default no)". If yes, add question 6: "Which branches need no ticket? (default none)". Tell the author, in the question text: `*` stays inside one `/` and `**` crosses, so `release/*` does not cover `release/1.2/rc`; `main` is refused for source edits and for pushes unless listed; the settings file is under the same gate, so on a branch with no ticket it can be edited only after the author runs `/sdlc:bypass`; and the plugin must be updated everywhere the file is used, because an older plugin rejects the two keys. Change "Don't ask about anything else" to cover these. When the author answers yes to question 5, the recommended first choice for question 6 is `sdlc-init`, the branch that `init` itself works on, because the push of a branch with no ticket is refused while the setting is on and `/sdlc:bypass` does not cover a push.
  2. Step 4 copies the template as it is, with `require_ticket: false`, so that the gate stays off while `init` writes the files in steps 5 and 6, none of which is under `open_paths`. After step 6 add a new step, "Turn on the ticket rule": if the author said yes to question 5, set `require_ticket: true` and `exempt_branches` from the answers in `.claude/sdlc.yaml`, as the last edit of the run. Step 7 then says that the rule is on and that the first push of `sdlc-init` passes only if it is listed.
  3. In `skills/triage/SKILL.md`, add after section 2 a short paragraph: if the project requires a ticket, an edit or a push on a branch with no ticket is refused with a message that points here; triage is the way out, and it makes the branch `<issue>-<slug>`; `sdlc start` also refuses a number that is not an open issue. The author, not Claude, opens the gate early, with `/sdlc:bypass <reason>`.
  4. Run both gates. Commit as `docs(skills)!: explain require_ticket in init and triage` with a `BREAKING CHANGE:` footer naming the two skills.

## The gate

Each batch must pass, from `.claude/sdlc.yaml`:

1. `uv run ruff check`
2. `uv run pytest -q`

Batches marked `red-first` also have their tests written and run to a failure before the code. Nothing else is added: the project has no mutation tools set.

## Decisions

- **Test files.** Tests go in the files that hold their neighbours (`test_gate.py`, `test_hooks.py`, `test_commits.py`, `test_worktree.py`, `test_config_and_lookup.py`). **Default: existing files.** The alternative is one new `tests/test_require_ticket.py`, which would be easier to read as a feature but would split each area's tests across two files.
- **The shared fake `gh`.** Batch 7 moves it to `tests/conftest.py` so that `test_worktree.py` can use it. **Default: move it.** The alternative is a second copy in `test_worktree.py`, which would drift. `tests/test_build.py` already has its own smaller fake and keeps it, since merging the two would change a file this ticket doesn't touch. The fake always answers issue number 34, so every test of `sdlc start` here uses `--ticket 34` on purpose.
- **Wording of the refusals.** The three messages (gate, pre-push, session start) and the two `sdlc start` messages are fixed in the steps above, and the tests assert only on the branch name and the command names. **Default: as written.** Wording can change without touching the tests.
- **Refreshing an existing project.** `/sdlc:init` on a project that already has `.claude/sdlc.yaml` does not ask about the two settings (a refresh still skips to step 5). **Default: the author adds the keys by hand.** The alternative is a second flow in `init` that detects a file with neither key and patches it, which no requirement asks for.
- **Documentation.** The plan changes no document under `docs/` (not `docs/design.md`). **Default: none**, since the spec records the design; the ADR folder is issue #15.
- **A git call that fails.** R9 also covers a `git` call that times out or fails. `lookup._git` returns `None` for both, so the unit test of `lacks_ticket` on `None` (batch 2) and the gate test on a repository with no commits (batch 3) are its tests. **Default: no separate stub test.**
- **A detached head.** The gate lets it through silently (R9, no warning). **Default: silent.** The alternative is a one-line warning on stderr, which the spec didn't ask for.

## How to revert

- **Switch it off.** A project turns the setting off with `require_ticket: false`, which restores every behaviour (R2). Nothing is stored and no data needs cleaning up.
- **Revert the change.** Revert the eight commits in reverse order, 8 to 1, which is the only order that is safe. The dependencies are: batches 3 to 6 call `lookup.lacks_ticket` from batch 2, batch 4 also relies on the gate of batch 3, batch 7 reads `require_ticket`, and every batch from 2 on reads the two settings from batch 1. Batch 8 depends on none, and batch 7 on none of 2 to 6, so those two can be reverted alone.
- **After a revert.** A project that had set `require_ticket` or `exempt_branches` must remove them, because the older plugin rejects unknown keys (`config.load` raises) and its gate and session start would then warn and not check. The `.sdlc/bypass/` markers are harmless and are never committed.
- **Marker-only bypass.** Reverting batch 4 leaves any marker files written on ticketless branches in `.sdlc/bypass/`. They can be deleted by hand and do nothing without the gate code that reads them for a ticketless branch.
