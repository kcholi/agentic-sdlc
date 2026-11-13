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

- **The gate commands:** the lint, type-check and quick-test commands. Look in `package.json` scripts, `pyproject.toml`, a `Makefile`, the CI workflow, and `CLAUDE.md` or `AGENTS.md`. Prefer the quick test command if the project has one and a full one.
- **Where tests live,** as globs.
- **Paths that others depend on:** schemas, migrations, public API definitions. These are candidates for `tier_rules` and `breaking_paths`.
- **Paths that must not change casually:** candidates for `protected_paths`.
- **Whether the project has ADRs.** If it does, propose the rule `{needs_adr: true, min_tier: 3}`.
- **Files a new worktree would lack:** `.env`, installed dependencies. These give the worktree setup commands.

## 3. Ask the author

One question each, with what you found as the recommended answer:

1. The gate commands, in order.
2. The worktree policy: `never`, `when-busy` or `always`.
3. The paths that raise a ticket to tier 3, and whether the same paths must be marked breaking in commits.
4. The protected paths, if you found candidates.

Don't ask about anything else. The defaults hold for the rest.

## 4. Write the settings

Copy `${CLAUDE_PLUGIN_ROOT}/templates/sdlc.yaml` to `.claude/sdlc.yaml` and fill in the answers. Keep the file in the template's simple form: one line per value, lists in brackets or as `- item` lines, no multi-line text.

Check that it reads:

```sh
sdlc tier --rubric 0
```

If that prints an error, fix the file and run it again.

## 5. Set up GitHub

```sh
sdlc labels ensure
```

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

  If it says the project already has its own hook, show the author its message and leave their hook alone.
- Add the block from `${CLAUDE_PLUGIN_ROOT}/templates/agents-block.md` to `AGENTS.md` if the project has one, otherwise to `CLAUDE.md`, creating it if needed. Don't add it twice.

## 7. Report

Tell the author:

- what was written, as a short list of files;
- anything that was skipped because it existed;
- that CI can run the same commit-message check (`sdlc commit-check --range <base>..<head> --branch <branch>`), which needs the plugin's repo checked out in the workflow. Offer to add that step; don't add it unasked.
- the next step: commit these files with `chore: set up the sdlc plugin`, open the PR, and after it merges start the first piece of work with `/sdlc:triage`.
