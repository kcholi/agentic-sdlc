# agentic-sdlc

A Claude Code plugin, `sdlc`, that runs feature work from a GitHub issue to a reviewed pull request:

1. The issue gets a tier.
2. One design document is written, reviewed once if the work is risky, and accepted.
3. The work is built with red tests first.
4. The diff is code-reviewed, and the PR is shipped.

It follows the shape of Anthropic's [AI-native SDLC playbook](https://claude.com/resources/articles/the-ai-native-sdlc-playbook).

## Install

```sh
claude plugin marketplace add kcholi/agentic-sdlc
claude plugin install sdlc@agentic-sdlc
```

Then, in a project, run `/sdlc:init` once.

### What a project needs

Before `/sdlc:init`, have these installed:

- python3 3.10 or later
- git
- the GitHub CLI, `gh`, signed in (`gh auth login`)
- [prek](https://prek.j178.dev) or pre-commit, to run the git hooks

### Update

Before you update, read [CHANGELOG.md](CHANGELOG.md) from the version you have to the new one: each release's upgrade note says what a project must do.

Update the plugin, then run `sdlc hooks install` again in each project that uses it. That moves the `rev` in the project's `.pre-commit-config.yaml` to the new version.

```sh
claude plugin update sdlc@agentic-sdlc
```

If the project has the CI ticket check, rewrite it too, since it pins the plugin's version. Run this from the project's root in a Claude Code session, where `sdlc` is on the path, then use `git diff` on the file to add back any change made to it by hand, such as a private plugin repo's token:

```sh
sdlc ci-workflow > .github/workflows/sdlc-ticket.yml
```

## How it works

Each GitHub issue gets a tier, and the tier decides what is written and reviewed before the code.

| Tier | Example | `design.md` | Review of the design | Code review |
| --- | --- | --- | --- | --- |
| T0 | A typo, a dependency bump | no | no | when asked |
| T1 | A bug fix, a small change | short | no | `/code-review` medium |
| T2 | A new surface, a format change | full | one fresh-context pass | `/code-review` high, plus `/security-review` |

The document lives in `docs/features/<issue>-<slug>/`, next to a `status.yaml` that records the tier, the stage and what was accepted. A hook blocks source edits until the design is accepted.

**Autopilot.** Choose it at triage, or with `/sdlc:autopilot on`, and the stages run to a PR that is ready for you to merge, without their routine questions. The design is reviewed at tier 1 too, and accepted automatically. Work with a rubric score of 3, or a design that names a protected path, still stops for you to accept the design.

## Develop

```sh
uv sync
uv run ruff check
uv run pytest
```

The helper program in `sdlc/` uses only Python's standard library, so the plugin's hooks run with no install step.

The git hooks that check commit messages and pushes run from a `.pre-commit-config.yaml`, which `sdlc hooks install` writes and installs with [prek](https://prek.j178.dev) or pre-commit. See [Commits](docs/design.md#commits) in the design.

## Design

The design is in [docs/design.md](docs/design.md).

## License

MIT, see [LICENSE](LICENSE). Credits for adapted ideas are in [NOTICE](NOTICE).
