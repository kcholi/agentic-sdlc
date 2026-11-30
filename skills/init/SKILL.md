---
name: init
description: Set up the sdlc plugin in a project, once. Writes .claude/sdlc.yaml, creates the tier and stage labels, adds the issue, PR and review templates, and installs the git hooks that check commit messages. Also refreshes the git hooks after the plugin updates.
disable-model-invocation: true
---

# Set up sdlc in this project

You are setting this project up for the `sdlc` plugin. Do the steps in order. Ask the author one question at a time, with the question dialog, and offer what you found in the repo as the first choice.

The `sdlc` command is on the path. The templates are in `${CLAUDE_PLUGIN_ROOT}/templates/`.

## 1. Check where we are

- This must be a git repository with a GitHub remote, and `gh auth status` must succeed. If not, say what is missing and stop.
- If `.claude/sdlc.yaml` already exists, this is a refresh: skip to step 5 and do only what is missing. Never overwrite a file that exists.
- If the current branch is the default branch, make a branch named `sdlc-init` first. The setup is a change like any other and goes through a PR.

## 2. Read the project

Find, without asking:

- **The checks:** the lint, type-check and quick-test commands. Look in `package.json` scripts, `pyproject.toml`, a `Makefile`, the CI workflow, and `CLAUDE.md` or `AGENTS.md`. Prefer the quick test command if the project has one and a full one.
- **Where tests live,** as globs.
- **Paths that others depend on:** schemas, migrations, public API definitions. These are candidates for `tier_rules` and `breaking_paths`.
- **Paths that must not change casually:** candidates for `protected_paths`.
- **Whether the project has ADRs.** If it does, propose the rule `{needs_adr: true, min_tier: 2}`.
- **Files a new worktree would lack:** `.env`, installed dependencies. These give the worktree setup commands.
- **An architecture document:** one that records the project's components, the volatility each encapsulates, and the rules for which may call which (IDesign's Managers, Engines, ResourceAccess and Utilities are one way to write it). It is the candidate for question 8.

## 3. Ask the author

One question each, with what you found as the recommended answer:

1. The checks, in order. They go into the hook config in section 6, not into the settings.
2. The worktree policy: `never`, `when-busy` or `always`.
3. The paths that raise a ticket to tier 2 (others depend on them: schemas, stored formats, public interfaces), and whether the same paths must be marked breaking in commits.
4. The protected paths, if you found candidates.
5. Whether to require every branch to start from a ticket (default no). Say what this does: a branch has a ticket when its name begins with a ticket id, then `-` or the end of the name (`11-fix-wheels`). When the rule is on, a source edit on any other branch, `main` included, is refused by the edit gate, and so is a push of such a branch, unless the branch is listed as exempt. The settings file `.claude/sdlc.yaml` is under the same gate, so on a branch with no ticket it can be edited only after the author runs `/sdlc:bypass`. Every place that uses the file must have the updated plugin, because an older plugin rejects the two new keys. The answers are written to `.claude/sdlc.yaml`.
6. Whether to add the CI ticket check (default yes). Say what it does: a workflow, `.github/workflows/sdlc-ticket.yml`, that fails a PR unless its branch starts with an open issue's number, that issue has a tier label, and the PR's description closes it (`Closes #N`, or another of GitHub's closing keywords). It re-runs when the PR is edited, not when the issue's labels change, so after labelling an issue the author re-runs the job. It pins the plugin's version and checks out the plugin's repo, which must be public, or the project adds a read-only `SDLC_PLUGIN_TOKEN` secret. It applies whatever the answer to 5.
7. Only if the answer to 5 is yes, or to question 6 (the CI ticket check) is yes: which branches need no ticket (default none), as globs on the whole branch name. `*` stays inside one `/` and `**` crosses it, so `release/*` does not cover `release/1.2/rc` but `release/**` does. `main` is refused for source edits and for pushes unless it is listed. Recommend `sdlc-init` as the first choice, because it is the branch this setup works on and a push of a branch with no ticket is refused while the rule is on (`/sdlc:bypass` does not cover a push). The CI ticket check honours the same list, so without `sdlc-init` in it, the setup PR fails its own check.
8. Only if you found an architecture document in step 2: whether to name it as `architecture`, so that tier 2 designs are checked against it. Say that the key needs sdlc 0.7.0 or later everywhere the file is read, the git hooks and the CI ticket check included, and that an older plugin refuses it.

Don't ask about anything else. The defaults hold for the rest.

## 4. Write the settings

Copy `${CLAUDE_PLUGIN_ROOT}/templates/sdlc.yaml` to `.claude/sdlc.yaml` and fill in the answers to questions 2 to 4, and question 8's answer to `architecture`. The answer to question 1, the checks, goes to the hook config in section 6, not here. Leave `require_ticket: false` and `exempt_branches: []` as the template has them for now: if the rule were on, the edit gate would refuse the files that steps 5 and 6 write, none of which is under `open_paths`. Keep the file in the template's simple form: one line per value, lists in brackets or as `- item` lines, no multi-line text.

Check that it reads:

```sh
sdlc tier --rubric 0
```

If that prints an error, fix the file and run it again.

## 5. Set up GitHub

```sh
sdlc labels ensure
```

If the author chose the CI ticket check (question 6), run `sdlc ci-workflow` and write its output to `.github/workflows/sdlc-ticket.yml`, only if that file doesn't exist.

On a refresh, which skips step 3: if `.github/workflows/sdlc-ticket.yml` is missing, ask question 6 now. On a yes, write the file as above, and if `exempt_branches` is empty, ask question 7 too and set it in step 7.

A refresh doesn't ask question 8: a project that already uses the plugin sets `architecture` by hand, as the settings template's comment says, once `sdlc hooks install` has moved the hooks to the new version and an existing `.github/workflows/sdlc-ticket.yml` has been replaced with `sdlc ci-workflow`'s output.

Then copy these, each only if the project doesn't have one:

| Template | Goes to |
| --- | --- |
| `issue.md` | `.github/ISSUE_TEMPLATE/work-item.md` |
| `pull_request_template.md` | `.github/pull_request_template.md` |
| `REVIEW.md` | `REVIEW.md` |

In `REVIEW.md`, fill in two parts from what you know of the repo, and show them to the author: what failure looks like here, and the paths to skip (generated code, lock files, golden files).

## 6. Set up the repo

- Add `.sdlc/` to `.gitignore` if it isn't there.
- Install the git hooks:

  ```sh
  sdlc hooks install
  ```

  with one `--check` per answer to question 1, in order:

  ```sh
  sdlc hooks install --check "<first check>" --check "<second check>"
  ```

  It writes `.pre-commit-config.yaml`, with sdlc's hooks and the checks as `pre-push` hooks, and installs it with prek or pre-commit. `sdlc batch green` and `sdlc ship` run the checks from it. List the file among those to commit.
  - On a refresh, where the project's settings still have `gates` and there is no hook config yet, run it with no `--check`: it moves the `gates` into the config. Then remove `gates` from `.claude/sdlc.yaml`.

  - If it says no tool was found, tell the author to install prek (`uv tool install prek`) and run it again. The config is already written.
  - If the project has its own pre-commit config, or uses lefthook or husky, it prints the lines to add and changes nothing. Show them to the author.
  - Running it again after the plugin updates moves the config's `rev` to the new version.
- Add the block from `${CLAUDE_PLUGIN_ROOT}/templates/agents-block.md` to `AGENTS.md` if the project has one, otherwise to `CLAUDE.md`, creating it if needed. Don't add it twice.

## 7. Turn on the ticket rule

If question 7 was answered, set `exempt_branches` in `.claude/sdlc.yaml` to the answer. If the author answered yes to question 5, also set `require_ticket: true`. With `require_ticket` false, `exempt_branches` only affects the CI ticket check. Do this as the last edit of the run, after every other file is written.

## 8. Report

Tell the author:

- what was written, as a short list of files;
- if the ticket rule is on: that the answers are written to `.claude/sdlc.yaml`, and that the first push of `sdlc-init` is refused unless it is listed in `exempt_branches`;
- anything that was skipped because it existed;
- if the CI ticket check was added: the file, and that it pins this plugin's version. After the plugin updates, delete `.github/workflows/sdlc-ticket.yml` and run `sdlc ci-workflow` again;
- that CI can run the same commit-message check (`sdlc commit-check --range <base>..<head> --branch <branch>`), which needs the plugin's repo checked out in the workflow. Offer to add that step; don't add it unasked.
- the next step: commit these files with `chore: set up the sdlc plugin`, open the PR, and after it merges start the first piece of work with `/sdlc:triage`.
