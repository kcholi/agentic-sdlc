# Tag a release when plugin.json's version changes on main

Issue #73, tier 2.

## Why and what

[#73](https://github.com/kcholi/agentic-sdlc/issues/73): `sdlc hooks install` pins a project's hook config to `rev: v<version>`, read from `.claude-plugin/plugin.json` (`sdlc/githooks.py`, `_rev`). The tag is pushed by hand after the merge (`docs/design.md`, "Releases"), so a version whose tag was forgotten breaks the hook install in every project that updates. This ticket pushes the tag from CI when a push to `main` changes the version.

Non-goals:

- No GitHub Release object, release notes or changelog. Only the tag.
- No check that `sdlc.__version__` matches `plugin.json`: `tests/test_skeleton.py` already holds them equal.
- No test that the current version has a tag: on the PR that bumps the version, the tag can't exist yet, so such a test would fail by design.
- Pre-release versions (`1.0.0-rc1`) aren't supported; such a version is refused (R7).
- `ci.yml` doesn't change, and keeps read-only permissions.
- The plugin's version doesn't change: nothing a project sees is touched.

## Design

Two new files and one paragraph of docs.

**`scripts/release_tag.py`**, a standalone script of this repo, standard library only, not part of the `sdlc` package or command:

```sh
python3 scripts/release_tag.py --before <sha> --after <sha> [--remote origin]
```

Run in a full checkout (all history). It:

1. Resolves `--after` to a full commit in the checkout (`git rev-parse --verify`), and fails if it isn't one. Reads `version` from `.claude-plugin/plugin.json` at that commit with `git show <after>:.claude-plugin/plugin.json`, so the working tree doesn't matter. The version must match `^[0-9]+\.[0-9]+\.[0-9]+$` (ASCII digits only) before it is used in a ref name.
2. Reads the version at `--before` the same way. If `--before` is empty, all zeros, isn't a commit in the checkout (a force push), or has no readable `plugin.json` with a `version`, the before-version is unknown and counts as different.
3. If the two versions are equal, it stops: nothing to tag.
4. Asks the remote for `refs/tags/v<version>` with `git ls-remote --tags <remote>`, taking the peeled `^{}` line when the tag is annotated, so it compares commits. If the remote can't be read, the run fails: an unreadable remote is never taken for "absent" or "present".
   - The tag is at `--after`: nothing to do.
   - The tag is at an ancestor of `--after` (`git merge-base --is-ancestor`) whose `plugin.json` has the same version: the version went back to one already released, as a revert of a bump or a revert of that revert does. Nothing to do; the tag stays.
   - The tag is at an ancestor whose `plugin.json` doesn't have that version (a tag set by hand at the wrong commit): it is never moved. The run fails.
   - The tag is at a commit that isn't an ancestor of `--after`, or isn't in the checkout: it is never moved. The run fails.
   - The tag is absent: it pushes a lightweight tag with `git push <remote> <after>:refs/tags/v<version>`, never forced. A tag created between the check and the push makes the remote refuse it, and the run fails.

It prints one line per outcome, and exits:

| Outcome | stdout / stderr | Exit |
| --- | --- | --- |
| Tag pushed | `tagged v<version> at <after>` | 0 |
| Version unchanged | `version <version> unchanged; nothing to tag` | 0 |
| Tag already at `--after` | `v<version> is already at <after>; nothing to do` | 0 |
| Tag at an ancestor of `--after` | `v<version> is already at <sha>, an ancestor of <after>; nothing to do` | 0 |
| Tag at an ancestor with another version | `v<version> is at <sha>, an ancestor of <after>, but plugin.json there isn't <version>; a tag is never moved` (stderr) | 1 |
| Tag at a commit that isn't an ancestor | `v<version> already exists at <sha>, not <after>; a tag is never moved` (stderr) | 1 |
| `--after` isn't a commit | `<after> isn't a commit in this checkout`, or `--after isn't ...` when it is empty (stderr) | 1 |
| Push refused | `could not push v<version>:` plus git's message (stderr) | 1 |
| Bad `plugin.json` at `--after` | `plugin.json at <after>: <missing / not JSON / no version / version "<v>" is not N.N.N>` (stderr) | 1 |
| `ls-remote` fails | `could not read tags from <remote>:` plus git's message (stderr) | 1 |

**`.github/workflows/release.yml`**:

```yaml
name: release

on:
  push:
    branches: [main]

permissions:
  contents: write

jobs:
  tag:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 0
      - name: Tag the version
        env:
          BEFORE: ${{ github.event.before }}
          AFTER: ${{ github.sha }}
        run: python3 scripts/release_tag.py --before "$BEFORE" --after "$AFTER"
```

The push uses the token that `actions/checkout` keeps in the checkout's git config. A tag pushed with `GITHUB_TOKEN` starts no other workflow, and none is needed. The job runs on every push to `main`, and the script's version comparison (R2) is what keeps a push that leaves the version alone from tagging. There is no `paths` filter and no `concurrency` group (D7).

**`docs/design.md`, "Releases"**: the paragraph says the `release` workflow pushes `v<version>` when a push to `main` changes the version, that a tag is never moved, and that the manual command stays as the fallback when the run fails: re-run the job, or `git tag v<version> <merge commit> && git push origin v<version>`.

How it fails: every error exits 1 with nothing pushed, so the run turns red on `main` and the author sees it. Re-running the job replays the same `before` and `after`, so it either tags or reports the tag already in place.

## Decisions

- D1. A separate `release.yml`, run on push to `main` without waiting for the tests, over a job in `ci.yml` with `needs: test`, because a red or flaky `main` would otherwise leave the version untagged, the failure this issue is about. It also keeps `contents: write` out of `ci.yml`, which runs on pull requests. (author)
- D2. A standalone script in `scripts/` over an `sdlc` subcommand or inline shell in the YAML, because it is for this repo's maintainers only: as a subcommand it would ship to every user, and inline shell can't be tested with pytest. (author)
- D3. Tag only when the version differs between the push's `before` and `after` over "tag whenever the current version has no tag", because the issue's "a merge that leaves the version alone pushes nothing" says so, and the other rule would tag a later commit than the bump. `before` over `after^1`, because a push can carry several commits. A failed run is recovered by re-running it.
- D4. A lightweight tag at the pushed head over an annotated one, because `v0.3.0` to `v0.7.0` are lightweight tags on the merge commit, and a lightweight tag needs no git identity in CI.
- D5. A tag found at a commit that isn't an ancestor of `--after` fails the run over a warning, because it means a version was reused or tagged by mistake, and someone must look. A tag at an ancestor whose `plugin.json` has the same version passes quietly, over failing it too, because a revert of a bump, or of that revert, brings back a version that is rightly tagged already, and a red run there couldn't be cleared. A tag at an ancestor with another version fails, as a tag at the wrong commit. None is moved.
- D6. The remote's tags (`git ls-remote`) over the checkout's local tags, because the remote is what `pre-commit` and `prek` fetch from, and it is current at the moment of the push.
- D7. No `paths` filter and no `concurrency` group over either, because GitHub reads a `paths` filter on only the first 300 changed files of a push, and a `concurrency` group cancels a pending run, which then shows as cancelled, not failed. Both would let a bump go untagged without a red run. The script already does nothing on an unchanged version, and two runs for one version are safe because the push is never forced.

## Behaviour

- **R1.** When the version at `--after` differs from the version at `--before`, and the remote has no `v<version>`, the script pushes a lightweight tag `v<version>` at `--after`, prints `tagged v<version> at <after>` and exits 0.
- **R2.** When the versions at `--before` and `--after` are equal, the script pushes nothing, prints `version <version> unchanged; nothing to tag` and exits 0. This holds when other fields of `plugin.json` changed.
- **R3.** When the version changed and the remote's `v<version>` already points at `--after` (lightweight, or annotated and peeled to `--after`), the script pushes nothing and exits 0.
- **R4.** When the version changed and the remote's `v<version>` points at a commit that isn't an ancestor of `--after` (or isn't in the checkout), or at an ancestor whose `plugin.json` doesn't have that version, the script pushes nothing, leaves the tag where it is, names both commits on stderr and exits 1.
- **R5.** When the remote refuses the push, the script exits 1 with git's message on stderr. The push is never forced.
- **R6.** When `--before` is empty, all zeros, isn't a commit in the checkout, or has no `plugin.json` with a `version`, the version counts as changed, and R1, R3, R4 or R11 applies.
- **R7.** When `plugin.json` at `--after` is missing, isn't JSON, has no `version`, or its version doesn't match `N.N.N` (for example `1.0.0-rc1` or `0.8`), the script pushes nothing, says which on stderr and exits 1.
- **R8.** `.github/workflows/release.yml` runs only on a push to `main`, never on `pull_request`, with no `paths` filter and no `concurrency` group. It has `contents: write`, checks out with `fetch-depth: 0`, passes `github.event.before` and `github.sha` through `env:`, and runs `python3 scripts/release_tag.py --before "$BEFORE" --after "$AFTER"`.
- **R9.** The "Releases" paragraph of `docs/design.md` names the `release` workflow as what pushes the tag, says a tag is never moved, and keeps the manual command as the fallback.
- **R10.** When the version changed and the remote's tags can't be read (`git ls-remote` fails), the script pushes nothing, prints `could not read tags from <remote>:` with git's message on stderr and exits 1.
- **R11.** When the version changed and the remote's `v<version>` points at an ancestor of `--after` whose `plugin.json` has that version, the script pushes nothing, prints `v<version> is already at <sha>, an ancestor of <after>; nothing to do` and exits 0. Example: `main` at 0.8.0 with `v0.8.0` tagged, then a revert of that bump makes `--before` 0.8.0 and `--after` 0.7.0, and `v0.7.0` sits at an older commit on `main`.
- **R12.** `--after` is resolved to a full commit in the checkout first, so a short sha works. When it is empty or isn't a commit in the checkout, the script pushes nothing, prints `<after> isn't a commit in this checkout` (`--after isn't a commit in this checkout` when it is empty) on stderr and exits 1.

## Plan

### Batch 1: the tagging script

- **Mark:** red-first
- **Files:** `scripts/release_tag.py`, `tests/test_release_tag.py`
- **Tests:** each test runs the script as a subprocess in a fixture repo (the `repo` fixture, with a bare repo added as `origin`) whose commits set the version in `.claude-plugin/plugin.json`. The bare repo sets its own `core.hooksPath` to its own `hooks` folder, so a global `core.hooksPath` on the machine can't stand in for its hooks.
  - `tests/test_release_tag.py::test_a_changed_version_is_tagged_at_after` (R1)
  - `tests/test_release_tag.py::test_an_unchanged_version_pushes_nothing` (R2)
  - `tests/test_release_tag.py::test_other_manifest_changes_push_nothing` (R2)
  - `tests/test_release_tag.py::test_a_tag_already_at_after_is_left_alone` (R3, lightweight and annotated)
  - `tests/test_release_tag.py::test_a_tag_at_another_commit_is_never_moved` (R4, on a commit off `main`'s history)
  - `tests/test_release_tag.py::test_a_revert_to_a_released_version_pushes_nothing` (R11, a revert of a bump and a revert of that revert)
  - `tests/test_release_tag.py::test_an_unreadable_remote_fails` (R10, with `--remote` naming a path that doesn't exist)
  - `tests/test_release_tag.py::test_a_refused_push_fails` (R5, with a pre-receive hook in the bare remote that refuses tags)
  - `tests/test_release_tag.py::test_an_unknown_before_counts_as_changed` (R6: all zeros, a sha not in the repo, and a commit without `plugin.json`)
  - `tests/test_release_tag.py::test_a_bad_manifest_at_after_fails` (R7: missing, not JSON, no version, `1.0.0-rc1`, `0.8`)
  - Added by the code review: `test_a_tag_at_an_ancestor_with_another_version_is_never_moved` (R4), `test_an_unknown_before_still_respects_existing_tags` (R6 with R4 and R11), `test_a_non_ascii_version_fails` (R7), `test_short_and_empty_commits_are_resolved` (R6, R12), `test_an_after_that_isnt_a_commit_fails` (R12) and `test_an_empty_after_fails` (R12), all in `tests/test_release_tag.py`.

### Batch 2: the workflow and the docs

- **Mark:** red-first
- **Files:** `.github/workflows/release.yml`, `docs/design.md`, `tests/test_release_tag.py`
- **Tests:** text checks, as `tests/test_pr_check.py` does for `ci.yml`, since there's no YAML parser in the dev dependencies.
  - `tests/test_release_tag.py::test_the_release_workflow_tags_on_push_to_main_only` (R8)
  - `tests/test_release_tag.py::test_the_design_doc_names_the_release_workflow` (R9)
  - `ci.yml`'s read-only permissions are already pinned by `tests/test_pr_check.py::test_this_repos_ci_runs_the_ticket_check`, and this ticket doesn't change `ci.yml`, so no new test is written for them: it would pass before the code and stop the red step.

## Risk and revert

- **A wrong tag can't simply be taken back.** Once a tag is pushed, projects may pin it in `.pre-commit-config.yaml`, and deleting or moving it breaks their installs. The script never moves or deletes a tag. A version tagged at the wrong commit is fixed by releasing the next version, not by moving the tag.
- **Revert:** `git revert` removes the workflow and the script. Releases then go back to the manual command, which `docs/design.md` still names.
- **First live proof:** this ticket's own merge runs the workflow, but it doesn't change the version, so it shows R2 live (`version 0.7.0 unchanged; nothing to tag`) and pushes nothing. R1 is first seen live at the next version bump. Until then, the tests in Batch 1 are the evidence. After that bump, check that `git ls-remote --tags origin v<version>` names the merge commit.

## Review

Reviewer: 6 findings (0 blockers, 3 majors, 3 nits), 2026-11-30
