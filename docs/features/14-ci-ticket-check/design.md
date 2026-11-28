# CI check: a PR's branch names an open, tiered issue and the PR closes it

Issue #14, tier 2.

## Why and what

[#14](https://github.com/kcholi/agentic-sdlc/issues/14) asks for a check a project's CI can run on every pull request. The check fails the PR unless four things hold: the branch names a ticket, the issue is open, it has a tier label, and the PR closes it. The local enforcement (the edit gate and pre-push) is #11, which is already built. This adds the server-side half, which a contributor without the plugin can't skip.

The outcome:

- a `sdlc pr-check` command that does the four checks;
- a workflow that a project adds to `.github/workflows/`, written by a new `sdlc ci-workflow` command;
- `/sdlc:init` offering to add that workflow.

Non-goals:

- No change to `require_ticket`, the edit gate or pre-push. The CI check is opted into by adding the workflow. It doesn't depend on `require_ticket`.
- No check on the issue's stage, the design's acceptance or the PR's draft state.
- The check doesn't re-run when an issue's labels change. GitHub fires no PR event for that, so the author re-runs the job.
- `/sdlc:init` doesn't refresh an existing workflow file. It never overwrites a file that exists.

## Design

### `sdlc pr-check`

```
sdlc pr-check --branch <head branch name> --body-file <path to the PR's description>
```

It reads the project's `.claude/sdlc.yaml` from the checkout it runs in, and it asks the tracker about the issue. The body comes from a file because a PR description holds any text, and the workflow shouldn't have to quote it on a command line. An empty file is an empty description.

The judgement is a pure function in a new module, `sdlc/prcheck.py`:

```python
def problems(cfg: dict, branch: str, body: str, issue: tracker.Issue | None, ticket: str | None) -> list[str]
def closes(body: str, ticket: str) -> bool
```

`cli.cmd_pr_check` does the input and output around it:

1. If `branch` matches `exempt_branches` (`paths.matches_any`, the same test pre-push uses), it prints `sdlc: branch `<b>` is exempt from the ticket check` and exits 0. It makes no tracker call.
2. `ticket = lookup.ticket_from_branch(branch, cfg["ticket_pattern"])`. With no ticket, the only problem is the branch's name: the other checks need a number, so they are not judged.
3. Otherwise it calls `tracker.get(cfg, root).find_issue(ticket)`. This returns `None` when the issue doesn't exist, and raises `TrackerError` when `gh` fails for any other reason.
4. It prints the result.

When every check passes, it prints one line and exits 0:

```
sdlc: PR check passed: #14 is open, has tier:2, and this PR closes it.
```

When a check fails, it prints the problems together, in this order, and exits 1:

```
sdlc: this PR can't merge as it is.
  - branch `fix-wheels` doesn't start with a ticket id (ticket_pattern `\d+`). Start the work with /sdlc:triage, or rename the branch to begin with its issue's number
  - issue #14 doesn't exist
  - issue #14 is closed. Reopen it, or name the open issue this work is for
  - issue #14 has no tier label (tier:0, tier:1 or tier:2). Give it one with /sdlc:triage 14
  - the PR's description doesn't close #14. Add `Closes #14` to it
```

When the issue doesn't exist, the closed and tier lines are left out, but the description is still checked.

How it fails otherwise. Each of these exits 1 with a one-line `sdlc: ...` error from `main`, as every command does:

- `gh` is missing, its token is refused, or the network is down: `could not read issue #14: <gh's message>`. This is different from the issue not existing, so a broken token is never reported as a missing issue.
- No `.claude/sdlc.yaml`: `config.load` gives the defaults, as it does for every command. The check then runs with `\d+` and no exempt branches. A file that can't be read or is invalid is the usual `ConfigError`.
- A tracker other than `github`: the usual `TrackerError`.
- The body file is missing or can't be read: `UsageError` naming the path, never a traceback.

A tier label is any of `tracker.TIER_LABELS`. The check doesn't require exactly one: keeping one label is `set_labels`'s job.

`closes(body, ticket)` is true when the description has a closing keyword followed by `#<ticket>`. The keywords are GitHub's own: `close`, `closes`, `closed`, `fix`, `fixes`, `fixed`, `resolve`, `resolves` and `resolved`, in any case, each as a whole word. A colon may follow the keyword, and then at least one space comes before `#<ticket>`. The ticket must not be followed by another digit, so `Closes #140` doesn't close #14. Only the short `#N` form counts, on purpose. GitHub also closes on `owner/repo#14` and on the issue's URL, but telling this repo from another would mean reading the remote. The failure line says what to add, and `sdlc pr` already writes the short form.

### `tracker.GitHub.find_issue`

```python
def find_issue(self, issue: str) -> Issue | None
```

This works like `get_issue`, except that it returns `None` when `gh` says it could not resolve the number. In that case `gh issue view` exits 1 with `Could not resolve to an issue or pull request with the number of N`. Any other failure still raises `TrackerError`. `get_issue` is unchanged.

### `sdlc ci-workflow`

```
sdlc ci-workflow
```

It prints the workflow from `templates/ticket-check.yml`, with `{repository}` and `{rev}` filled in. They are replaced literally with `str.replace`, never with `str.format`, so the template's `${{ ... }}` expressions come through as they are. The repository comes from `plugin.json`'s `repository` as `owner/name`, and the rev is `v<version>`, the same tag `githooks` pins the hook config to. It takes no arguments and reads no project files. `/sdlc:init` writes its output to `.github/workflows/sdlc-ticket.yml`.

The workflow it prints:

- runs `on: pull_request` with `types: [opened, edited, reopened, synchronize]`, so that `edited` covers a change to the description;
- has `permissions: {contents: read, issues: read, pull-requests: read}`;
- has one job, `ticket`, on `ubuntu-latest`. The job checks out the project, then checks out `{repository}` at `{rev}` into `.sdlc/plugin`, a folder that `/sdlc:init` already puts in `.gitignore`. The plugin checkout passes `token: ${{ secrets.SDLC_PLUGIN_TOKEN || github.token }}`. A public plugin repo needs nothing more. For a private one, the project adds a read-only `SDLC_PLUGIN_TOKEN` secret;
- passes `GH_TOKEN: ${{ github.token }}`, the head ref and the description through `env`, never interpolated into the script;
- writes the description to `$RUNNER_TEMP/pr-body.md` with `printf '%s'`, and runs `python3 .sdlc/plugin/bin/sdlc pr-check --branch "$HEAD_REF" --body-file "$RUNNER_TEMP/pr-body.md"`.

### This repo's CI

`.github/workflows/ci.yml` gets a top-level `permissions: {contents: read, issues: read, pull-requests: read}`, so the check works under a restricted default token. It also gets one step after `Commit messages`, run only on `pull_request`. It runs `python3 bin/sdlc pr-check` from the checkout, so there is no second checkout. Like the commit-message step, it gets the head ref and the description through `env`, and also `GH_TOKEN: ${{ github.token }}`. The file keeps its default PR event types, so editing the description doesn't re-run it. The author re-runs the job instead. That is enough here because `sdlc pr` writes `Closes #N` when it opens the PR.

### `/sdlc:init`

Step 3 gets one more question: whether to add the CI ticket check (default yes). The question says what the check refuses, and that it re-runs when the PR is edited but not when the issue's labels change.

- **Exempt branches.** Question 6, which asks for the exempt branches, is now asked when the answer to question 5 is yes *or* the CI check is chosen. It still recommends `sdlc-init`, because the setup PR is pushed from that branch and would otherwise fail its own check. Step 7 writes `exempt_branches` whenever question 6 was answered. It sets `require_ticket: true` only on a yes to question 5. With `require_ticket` false, `exempt_branches` only affects the CI check.
- **Writing the file.** On a yes, step 5 runs `sdlc ci-workflow` and writes its output to `.github/workflows/sdlc-ticket.yml`, but only if that file doesn't exist.
- **A refresh,** which skips step 3, asks the CI question in step 5 when `.github/workflows/sdlc-ticket.yml` is missing. On a yes, it also asks question 6 if `exempt_branches` is empty.
- **The report.** Step 8 lists the file and says that the workflow pins the plugin's version: after the plugin updates, delete the file and run `sdlc ci-workflow` again.

## Decisions

- **D1. An `sdlc pr-check` command, run from a checkout of the plugin at its tag, over a workflow that uses only `gh` and shell.** The command reads the project's `ticket_pattern` and `exempt_branches`, the pytest suite tests it, and it follows the pattern that init already describes for `commit-check` in CI. A shell-only workflow would need its own copy of the settings, and no test would cover it.
- **D2. Any of GitHub's closing keywords counts, over `Closes` alone.** The check exists to make sure the PR closes the issue, and GitHub closes it on any of them. With `Closes` alone, `Fixes #14` would fail even though it works.
- **D3. This repo runs the check on its own PRs, over shipping it only to other projects.** Every PR here comes from triage, so running it costs nothing and tests the command against real GitHub.
- **D4. Exempt branches pass.** The CI check honours `exempt_branches` whatever `require_ticket` says. Ignoring the list would be the alternative, but then a PR from `sdlc-init`, which init's own setup is pushed on, could never pass.
- **D5. The judgement is a pure function, and `gh` stays in `tracker.py`.** The other option was to judge inside `cmd_pr_check`. With a pure function, the four checks are tested without the fake `gh`, and `test_no_other_module_calls_gh` still holds.
- **D6. The workflow is printed by a command, not copied by the skill.** The other option was for `/sdlc:init` to copy the template and fill in the tag by hand. That would put the tag in prose, where no test sees it. As a command, a test checks it against `plugin.json`, as `githooks` does for the hook config.

## Behaviour

- **R1.** A branch whose name doesn't start with a ticket id, per `ticket_pattern`, fails. There is one problem line, naming the branch and the pattern, and no tracker call is made.
- **R2.** A branch that matches `exempt_branches` passes with the exempt line and makes no tracker call, whatever its name and description.
- **R3.** A ticket whose issue doesn't exist fails with `issue #N doesn't exist`, and the description is still checked.
- **R4.** An issue that isn't open fails with `issue #N is closed`.
- **R5.** An issue with none of `tier:0`, `tier:1` and `tier:2` among its labels fails with the no-tier-label line. Other labels don't count.
- **R6.** A description that doesn't close the ticket fails. `Closes #14`, `fixes #14`, `Resolved: #14` and `closes #14.` at the end of a sentence all close #14. `Closes #140`, `Closes #1`, `#14` alone, `Closes 14`, `Encloses #14` and `Closes owner/repo#14` don't.
- **R7.** When several checks fail, every problem is printed, one per line in the order above, and the exit code is 1.
- **R8.** When every check passes, it prints the passed line and exits 0.
- **R9.** When `gh` fails for any reason other than an unknown number, the command exits 1 with `could not read issue #N: ...`, and no problem line says the issue doesn't exist.
- **R10.** `find_issue` returns `None` for an unknown number, the issue for a known one, and raises `TrackerError` for any other `gh` failure.
- **R11.** `sdlc ci-workflow` prints a workflow that pins `plugin.json`'s repository at `v<version>`. It runs on the four PR event types with read-only permissions, and it passes the head ref and the description to `pr-check` only through `env`. Its `${{ ... }}` expressions are intact: for example, the line `GH_TOKEN: ${{ github.token }}` appears exactly as written.
- **R12.** `/sdlc:init` asks about the check, both at setup and on a refresh where the file is missing. When the check is chosen, it asks for exempt branches whatever `require_ticket` is. It writes `.github/workflows/sdlc-ticket.yml` from `sdlc ci-workflow` only when the file doesn't exist, and it reports the file.
- **R13.** This repo's `ci.yml` runs `bin/sdlc pr-check` on pull requests, with the head ref, the description and `GH_TOKEN` passed through `env`, and it declares `issues: read` and `pull-requests: read`.
- **R14.** An empty body file is an empty description: only the closing line fails. A missing body file exits 1 with a message naming the path.
- **R15.** The plugin's version is `0.6.0`, so `sdlc ci-workflow` pins `v0.6.0`, the first tag that has `pr-check`.

## Plan

### Batch 1: the check

- **Mark:** red-first
- **Files:** `sdlc/prcheck.py`, `sdlc/tracker.py`, `sdlc/cli.py`, `tests/conftest.py`, `tests/test_pr_check.py`, `tests/test_tracker.py`
- **Tests:**
  - `tests/test_pr_check.py::test_a_branch_with_no_ticket_fails_without_asking_the_tracker` (R1)
  - `tests/test_pr_check.py::test_an_exempt_branch_passes_without_asking_the_tracker` (R2)
  - `tests/test_pr_check.py::test_a_missing_issue_fails_and_the_description_is_still_checked` (R3)
  - `tests/test_pr_check.py::test_a_closed_issue_fails` (R4)
  - `tests/test_pr_check.py::test_an_issue_with_no_tier_label_fails` (R5)
  - `tests/test_pr_check.py::test_which_descriptions_close_the_ticket` (R6), parametrised over the examples in R6
  - `tests/test_pr_check.py::test_every_problem_is_reported_in_order` (R7)
  - `tests/test_pr_check.py::test_a_pr_that_meets_all_four_passes` (R8)
  - `tests/test_pr_check.py::test_a_gh_failure_is_not_reported_as_a_missing_issue` (R9)
  - `tests/test_tracker.py::test_find_issue_tells_a_missing_issue_from_a_failure` (R10)
  - `tests/test_pr_check.py::test_an_empty_or_missing_body_file` (R14)
- **Commit:** `feat(pr-check): check a PR's branch, issue, tier and closing line`

### Batch 2: the workflow and init

- **Mark:** red-first
- **Files:** `templates/ticket-check.yml`, `sdlc/cli.py`, `skills/init/SKILL.md`, `.github/workflows/ci.yml`, `.claude-plugin/plugin.json`, `sdlc/__init__.py`, `tests/test_pr_check.py`, `tests/test_templates.py`, `tests/test_githooks.py`, `tests/test_hooks.py`
- **Tests:**
  - `tests/test_pr_check.py::test_the_workflow_pins_the_plugins_repository_and_version` (R11)
  - `tests/test_pr_check.py::test_the_workflow_passes_the_pr_only_through_env` (R11)
  - `tests/test_templates.py::test_init_offers_the_ticket_check_without_overwriting` (R12)
  - `tests/test_pr_check.py::test_this_repos_ci_runs_the_ticket_check` (R13)
  - `tests/test_githooks.py`'s pinned-version assertions, moved to `0.6.0` (R15). `tests/test_skeleton.py` already checks that `plugin.json` and `sdlc.__version__` agree.
- **Commit:** `feat(init)!: offer the CI ticket check`. It is marked breaking because `skills/**` is a breaking path.

## Risk and revert

Projects that added the workflow depend on two things: the command's name and flags, and the tag they pinned. A revert of this repo doesn't remove the workflow from their repos, and a later rename of `pr-check` or its flags breaks their pinned workflow only when they re-pin. So the command's name, its flags and the exit codes 0 and 1 are a published interface from the release that ships them.

The workflow that `sdlc ci-workflow` prints works only once `v0.6.0` exists. After this merges, the author pushes the tag, as the Releases section of `docs/design.md` describes: `git tag v0.6.0 <merge commit> && git push origin v0.6.0`. Until then, a project that adds the workflow fails at the plugin checkout.

The plugin checkout needs the plugin's repo to be public, or the project needs an `SDLC_PLUGIN_TOKEN` secret that can read it. Without either, every PR fails at that step, before `pr-check` runs.

A pinned plugin that is older than the project's `.claude/sdlc.yaml` can refuse a key it doesn't know. When that happens the check fails with a `ConfigError`, not a wrong pass. The fix is to re-pin, which step 8 of `/sdlc:init` tells the author.

## Review

Reviewer: 9 findings (1 blocker, 6 majors, 2 nits), 2026-11-28
