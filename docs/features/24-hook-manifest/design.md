# Publish sdlc's hooks as a pre-commit manifest, and make pre-push work under prek and pre-commit

Issue #24, tier 2.

## Why and what

The issue: `sdlc issue view 24`. It was split three ways at triage. This ticket is **part 1**:

- the plugin publishes a `.pre-commit-hooks.yaml`, so a project can list sdlc's hooks in its own `.pre-commit-config.yaml`;
- `sdlc pre-push` still refuses what it should when prek or pre-commit runs it.

The rest is elsewhere:

- `sdlc hooks install` writing and installing a config is #49;
- dropping `gates` is #50;
- `ruff format --check` in CI was done by #23.

**What the two tools do, as tested on 2026-11-22.** pre-commit 4.7.0 and prek 0.5.11 were run through `uvx`, in a scratch repo with a local hook that dumped its arguments, stdin and environment.

- **pre-push gets no stdin and no arguments.** Both tools read git's pre-push lines themselves, and hand the hook environment variables instead:
  - `PRE_COMMIT_LOCAL_BRANCH` and `PRE_COMMIT_REMOTE_BRANCH`, the refs as git gave them;
  - `PRE_COMMIT_TO_REF`, the local sha;
  - `PRE_COMMIT_FROM_REF`, the remote's old tip when the remote has the branch, and otherwise the parent of the first commit the remote lacks;
  - `PRE_COMMIT_REMOTE_NAME` and `PRE_COMMIT_REMOTE_URL`.
- **Only one ref is passed.** The hook runs once per push, for the first line git sends that isn't a deletion and has new commits. Git sorts the lines, so `git push origin main b2` checked only `b2`. A deletion, or a ref whose commits a remote-tracking ref already has, isn't passed at all.
- **The first push to an empty remote** has no `FROM_REF`. pre-commit also leaves out `TO_REF`; prek sets it.
- **commit-msg gets the message file's path** as its argument, as from git. With a hook repo whose manifest says `entry: bin/sdlc commit-msg`:
  - both tools refused a non-conventional message;
  - on a numbered branch with a commit, the `Refs:` footer was added.
- **`language: script` and `language: unsupported_script`** both work in both tools, with no warning.

So today's `sdlc pre-push` reads an empty stdin under either tool, and passes every push without a word. The no-ticket refusal from #11 and the working-commit refusal would both stop working.

**Non-goals:**

- `sdlc hooks install`, `githooks.py` and the session-start hook don't change. That is #49.
- **No docs invite projects to adopt the manifest yet.** A project that installs it through a tool gets hooks without sdlc's `# sdlc-managed` marker. `githooks.state` then reports them missing, the session-start hook warns at every session, and `/sdlc:init` refuses to install over them. #49 makes the manifest the way to install, and teaches `sdlc hooks status` to recognise it. The docs come with it.
- `gates` stays. That is #50.
- No release tags or versioning of the hook repo. A project pins a commit sha as its `rev` until releases exist.
- The commit-msg hook on a branch with no commits yet adds no footer, because `lookup.current_branch` can't name an unborn branch. That is older than this ticket and close to #46.

## Design

**The manifest.** A new file, `.pre-commit-hooks.yaml`, at the repo's root:

```yaml
- id: sdlc-commit-msg
  name: sdlc commit message
  description: Add the ticket's Refs footer, then check the conventional form.
  entry: bin/sdlc commit-msg
  language: script
  stages: [commit-msg]
- id: sdlc-pre-push
  name: sdlc pre-push
  description: Refuse working commits, malformed commits and branches without a ticket.
  entry: bin/sdlc pre-push
  language: script
  stages: [pre-push]
  pass_filenames: false
  always_run: true
```

- `language: script` runs `bin/sdlc` from the tool's clone of this repo. It needs only `python3` 3.10 or later on the PATH, as the plugin does today.
- `always_run` and `pass_filenames: false` make the pre-push hook run whatever files the push touches, and keep file names out of its arguments.

A project uses it like this, with a commit sha as `rev`:

```yaml
default_install_hook_types: [pre-commit, commit-msg, pre-push]
repos:
  - repo: https://github.com/kcholi/agentic-sdlc
    rev: <sha>
    hooks:
      - id: sdlc-commit-msg
      - id: sdlc-pre-push
```

**`sdlc pre-push` reads the environment when stdin is empty.** In `cmd_pre_push`, the lines come from a new function, `_push_lines(root) -> list[str]`:

1. If stdin holds any lines, they are used, as today. Plain git, lefthook and husky pass git's stdin through.
2. Otherwise, if `PRE_COMMIT_REMOTE_BRANCH` and `PRE_COMMIT_LOCAL_BRANCH` are set, one line is built from them:

   ```
   <PRE_COMMIT_LOCAL_BRANCH> <local sha> <PRE_COMMIT_REMOTE_BRANCH> <old tip>
   ```

   - `<local sha>` is `PRE_COMMIT_TO_REF`. When that is missing, it is the local ref resolved with `git rev-parse --verify <ref>^{commit}`.
   - `<old tip>` is `PRE_COMMIT_FROM_REF`, or `ZERO` when that is missing. For a new remote branch `FROM_REF` isn't a tip, but `commits.unpushed` can take it as one: the remote has everything it reaches.

   If the local ref can't be resolved, the push is refused, naming the ref. It never passes silently.
3. Otherwise there are no lines, and nothing is checked, as today. That includes `pre-commit run --hook-stage pre-push --from-ref A --to-ref B`, which names no branches: in CI the commits are already on remote-tracking refs and HEAD may be detached, so a pre-push check would judge nothing. CI checks a PR's commits with `sdlc commit-check --range`.

After that, each line is judged exactly as now: the ticket rules, the `HEAD` resolution from #35, the base-branch rule and the working-commit check.

**The one-ref limit.** Under the tools, only the first ref of a multi-ref push reaches the hook, so `git push origin 7-a 8-b` checks `7-a` alone. This is accepted. The docs say so, and CI's `commit-check`, which runs on every PR, covers the rest. A plain-git hook, lefthook and husky give every ref on stdin, so they have no limit. Decided with the author (D6).

**The smoke test.** A new test file, `tests/test_hook_tools.py`, runs the real tools against a hook repo made from this checkout. It is skipped for each tool that isn't on the PATH.

- **The hook repo:** `bin/`, `sdlc/` and `.pre-commit-hooks.yaml` are copied from the working tree into a temporary repo and committed there. The config names that repo and its sha, so an uncommitted manifest is tested as written.
- **The project repo** is made by the test, not by the shared `repo` fixture, and sets no `core.hooksPath`: both tools refuse to install when it is set.
- **The tools' caches:** `PRE_COMMIT_HOME` and `PREK_HOME` point into `tmp_path`, so nothing is written to the user's home. CI installs both, pinned to the tested versions, with `uv tool install prek==0.5.11` and `uv tool install pre-commit==4.7.0`, before `pytest`.

**Docs.** None in this ticket; see the non-goals. The snippet, the one-ref limit and the limit below go into the docs with #49.

**A second limit.** Under the tools, a push with no new commits never reaches the hook: for example, `git push origin main:fix-wheels`, or a new branch with no commits of its own. With `require_ticket: true`, the branch-name check is then skipped, and CI's `commit-check` doesn't judge branch names. This is accepted with D6: no unticketed commits travel with such a push.

**How it fails.**

- **No `python3` on the PATH:** the tool reports that the hook failed to run, and the commit or push stops. That is the same as the plain-git hook today.
- **The pinned `rev` and the project's `.claude/sdlc.yaml` drift apart.** The hooks run `sdlc` at the pinned commit, not the plugin version in use. `config.load` refuses a setting it doesn't know, so a setting newer than the pinned commit makes every commit-msg and pre-push fail with "`<key>` is not a setting". The reverse happens with #50: a `rev` past #50 refuses a settings file that still has `gates`. The error names the key. Keeping `rev` in step with the plugin is for #49's install to handle, and the `gates` case for #50.
- **A tool that sets neither stdin nor the variables:** nothing is checked, as today with an empty stdin. CI's `commit-check` still holds.
- **`PRE_COMMIT_*` variables left in the environment of a plain-git push:** stdin has the lines, so stdin wins and the variables are ignored.

## Decisions

- **D1.** `language: script`, rather than `python`. `python` makes the tool pip-install this repo, which needs a build backend and an entry point it doesn't have. It would also install a second copy of `sdlc`. `script` runs the checked-out `bin/sdlc`, standard library only, as the plugin does.
- **D2.** `script`, rather than `unsupported_script`. Both work in pre-commit 4.7 and prek 0.5. pre-commit releases before the rename don't know `unsupported_script`.
- **D3.** Stdin first, then the environment. A plain-git hook, lefthook and husky give stdin, and stdin is complete: every ref. The environment is only the fallback.
- **D4.** `FROM_REF` is used as the old tip, rather than asking the remote for its tip. It needs no network, and it leaves out the same commits.
- **D5.** The smoke test runs the real tools rather than imitating them. The behaviour that broke `pre-push` lives in the tools, so imitating them would test the assumption, not the behaviour.
- **D6.** Accept the one-ref limit, rather than leaving `sdlc-pre-push` out of the manifest and keeping sdlc's own plain-git pre-push hook. The plain hook sees every ref, but then a project's tool can't own `.git/hooks/pre-push` for its own pre-push checks, and #49 would have to chain the two. Decided with the author.

## Behaviour

- **R1.** `.pre-commit-hooks.yaml` defines `sdlc-commit-msg` (stage `commit-msg`) and `sdlc-pre-push` (stage `pre-push`, `pass_filenames: false`, `always_run: true`). Both use `language: script`, with entries `bin/sdlc commit-msg` and `bin/sdlc pre-push`, and `bin/sdlc` exists and is executable.
- **R2.** With an empty stdin and `PRE_COMMIT_LOCAL_BRANCH`, `PRE_COMMIT_REMOTE_BRANCH`, `PRE_COMMIT_TO_REF` and `PRE_COMMIT_FROM_REF` set, `sdlc pre-push` judges that one push as it would the same line on stdin:
  - a working commit is refused;
  - a commit outside the conventional form is refused;
  - with `require_ticket` on, a branch whose name has no ticket is refused.
- **R3.** With `PRE_COMMIT_FROM_REF` missing, the commits judged are all those a remote-tracking ref doesn't have.
- **R4.** With `PRE_COMMIT_TO_REF` missing, the local sha is the local ref resolved. A local ref that doesn't resolve is refused, naming it.
- **R5.** With `PRE_COMMIT_LOCAL_BRANCH` set to `HEAD`, the push is judged as a push of the current branch, as R6 and R7 of #34's design do for a stdin line.
- **R6.** When stdin has lines, they are used and the variables are ignored.
- **R7.** With an empty stdin and none of the variables, nothing is judged and the exit code is 0, as today.
- **R8.** Smoke test, for each of prek and pre-commit that is installed, with a config naming both hooks from a hook repo made from this checkout:
  - installing puts `commit-msg` and `pre-push` hooks in `.git/hooks/`;
  - a non-conventional commit message is refused;
  - on a branch `12-x` with a commit, a conventional message gets `Refs: #12`;
  - with `require_ticket: true`, pushing a branch with no ticket is refused;
  - a commit with a `Working: red` footer on `12-x` is accepted by the tool's commit-msg hook, and a push that holds it is refused;
  - a clean push passes.
- **R9.** CI installs prek 0.5.11 and pre-commit 4.7.0 before the tests, so R8 runs there and isn't skipped.

## Plan

### Batch 1: pre-push reads the tools' variables

- **Mark:** red-first. It fixes how the hook behaves under the tools.
- **Files:** `sdlc/cli.py` (`cmd_pre_push`, `_push_lines`), `tests/test_commits.py`.
- **Red tests**, in `tests/test_commits.py`:
  - `test_pre_push_from_the_environment_judges_the_push`, parametrized over a working commit, a bad form and a branch with no ticket (R2)
  - `test_pre_push_from_the_environment_without_from_ref` (R3)
  - `test_pre_push_from_the_environment_without_to_ref` (R4)
  - `test_pre_push_from_the_environment_refuses_a_ref_that_does_not_resolve` (R4)
  - `test_pre_push_from_the_environment_resolves_head` (R5)
- **Test environment:** each new test clears every inherited `PRE_COMMIT_*` variable before setting its own. Otherwise pytest run from a pre-push hook would inherit them. The `sdlc()` helper in `tests/test_commits.py` gains an `env` argument for this.
- **Guards:**
  - `test_pre_push_prefers_stdin_to_the_environment` (R6). It passes before the code, since stdin is all the code reads today.
  - `test_pre_push_with_nothing_judges_nothing` (R7)
  - the existing pre-push tests in `tests/test_commits.py`.

### Batch 2: the manifest and the smoke test

- **Mark:** red-first.
- **Files:**
  - `.pre-commit-hooks.yaml` (new);
  - `tests/test_hook_tools.py` (new);
  - `.github/workflows/ci.yml`.
- **Red tests**, in `tests/test_hook_tools.py`:
  - `test_the_manifest_defines_both_hooks` (R1)
  - `test_the_hooks_work_under_the_tool`, parametrized over `prek` and `pre-commit`, each skipped when the tool isn't on the PATH (R8). It runs locally with both tools on the PATH through `uvx`.
- **Not tested by pytest:** R9, the CI change. It is seen in the PR's CI run, where neither case of the smoke test may be skipped.

## Risk and revert

`git revert` of the merge removes the manifest. A project that already names these hook ids in its config then fails to install them, and has to remove the lines. Until #49, nothing in this repo writes or documents such a config, so only a project that copied the snippet from this design is affected.

## Review

Reviewer: 6 findings (0 blockers, 2 majors, 4 nits), 2026-11-22
