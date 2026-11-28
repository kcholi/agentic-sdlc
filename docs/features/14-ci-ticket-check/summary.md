# Summary: CI check: a PR's branch names an open, tiered issue and the PR closes it

Issue #14. As of 2026-11-28.

## What was built

- **Batch 1, the check.** `sdlc pr-check --branch <b> --body-file <f>` fails a PR unless four things hold: its branch starts with a ticket id, the issue exists and is open, it has a tier label, and the description closes it. It prints every problem at once. An exempt branch passes without a tracker call. A `gh` failure is reported apart from a missing issue. Behind it are a pure judgement in `sdlc/prcheck.py` and `tracker.GitHub.find_issue`.
- **Batch 2, the workflow and init.** `sdlc ci-workflow` prints `templates/ticket-check.yml`, pinned to the plugin's repository at `v0.6.0`. `/sdlc:init` offers the check at setup and on a refresh, and asks for exempt branches when it is chosen. This repo's `ci.yml` runs the check, with read-only permissions. The plugin is now at 0.6.0.
- **Fixes from the code review.** A closing keyword inside code, an HTML comment or split across lines no longer counts. The prose is read with `sdlc accept`'s existing reader. An exempt branch passes without reading the description. A ticket with leading zeros is checked as the issue's number. An older `gh`'s missing-issue wording is still read as missing.

## What changed from the design

- R6: closing keywords inside code, HTML comments or split across lines no longer count, because GitHub doesn't read them there. Every example in R6 still holds as written.
- R2: the exempt check now runs before the description is read, so a missing body file no longer fails an exempt branch. This is what R2 says.
- A ticket with leading zeros (`034`) is checked against the issue's own number (`#34`). The design didn't cover this case.
- `prcheck` calls `accept._prose_lines`, a private helper. `sdlc/accept.py` is a protected path, and making the helper public would widen this change.
- `skills/init`: the CI question is number 6, and the exempt-branches question moved to 7 so that it can depend on 6.
- `tests/test_pr_check.py`: `ruff format` re-quoted the string in one red assertion. The assertion is unchanged.
- `tests/conftest.py`: after the red commit, I fixed the escape of the fake `gh`'s new missing-issue line, which was breaking every fake `gh` call. No assertion changed.

## Flags

- **Breaking:** `feat(init)!`. `/sdlc:init`'s questions 6 and 7 are renumbered, and the plugin moves to 0.6.0. **After the merge, push the tag `v0.6.0`.** Until then, the workflow that `sdlc ci-workflow` prints fails at the plugin checkout.
- **A new published interface:** the name `sdlc pr-check`, its flags `--branch` and `--body-file`, and its exit codes 0 and 1. Pinned workflows in other projects depend on them.
- **Protected path:** `.github/workflows/ci.yml` changed. This is expected at tier 2, and the design lists it.
- **Bypasses:** none.
- **Declined in the design review:** none.
- **Declined in the code review:**
  - *Read the config from the base ref, not the PR's checkout.* On `pull_request`, GitHub runs the workflow file from the PR's merge ref, so a PR can already rewrite the step itself. The check is a process guard. Branch protection and review keep it honest, not where the config is read from.
  - *Ask GitHub for `closingIssuesReferences` instead of reading the description.* You chose to harden the description reader and keep the accepted design (D2, R6, R14).
  - *The PR body through an environment variable could pass the kernel's per-variable limit.* GitHub's limit is 65,536 characters. Going over 128 KiB would need a description almost entirely in 3-byte characters, so I left it.
  - *This repo's PRs from bot branches would fail.* This repo has no Dependabot or Renovate config and no branches without a ticket.
  - *Parse other forms of `plugin.json`'s `repository`.* That file is this repo's own, and a test pins its value.
  - *Normalise leading zeros everywhere, including when the issue is missing.* This is cosmetic: the messages say `#034` only when no issue was found.
  - *Markdown edge cases in `accept`'s prose reader:* a comment opened mid-line that spans lines, fences inside blockquotes or lists, indented code blocks, and code spans across lines. Each is a false pass on contrived markdown. Fixing them means changing `sdlc/accept.py`, a protected path that `accept` and `autopilot` also use, so this belongs in a follow-up issue, together with moving the reader into a public `sdlc/markdown.py`.
- **The security review** found no high-confidence vulnerabilities.

## Evidence

Run on `9219ff9`:

```
$ prek run --all-files --hook-stage pre-commit
(no hooks at this stage)
$ prek run --all-files --hook-stage pre-push
sdlc pre-push............................................................Passed
uv run ruff check........................................................Passed
uv run ruff format --check...............................................Passed
uv run pytest -q.........................................................Passed
$ uv run pytest -q
950 passed, 3 skipped in 54.02s
```

Checked by hand against real GitHub, with `python3 bin/sdlc pr-check`:

```
--branch 14-ci-ticket-check, body "Closes #14"
sdlc: PR check passed: #14 is open, has tier:2, and this PR closes it.      (exit 0)
--branch 99999-nope, body "Closes #14"
sdlc: this PR can't merge as it is.
  - issue #99999 doesn't exist
  - the PR's description doesn't close #99999. Add `Closes #99999` to it   (exit 1)
```
