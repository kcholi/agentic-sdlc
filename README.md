# agentic-sdlc

A Claude Code plugin, `sdlc`, that runs feature work through a gated chain: a GitHub issue, a tier, then intent, spec and plan, a grill by fresh-context reviewers, red tests first, review, and ship. It follows Anthropic's [AI-native SDLC playbook](https://claude.com/resources/articles/the-ai-native-sdlc-playbook).

**Status:** milestone 1 (the core chain) is being built. No skill works yet.

## Install

```sh
claude plugin marketplace add kcholi/agentic-sdlc
claude plugin install sdlc@agentic-sdlc
```

Then, in a project, run `/sdlc:init` once.

## How it works

Each GitHub issue gets a tier, and the tier decides which documents it needs.

| Tier | Example | intent | spec | plan | grill |
| --- | --- | --- | --- | --- | --- |
| T0 | A typo, a dependency bump | no | no | no | no |
| T1 | A bug fix | no | no | short | no |
| T2 | A feature inside one area | yes | yes | yes | once |
| T3 | A schema change, a new surface | yes | yes | yes | on the spec and on the plan |

The documents live in `docs/features/<issue>-<slug>/`, next to a `status.yaml` that records the tier, the stage and what was accepted. A hook blocks source edits until the plan is accepted.

## Develop

```sh
uv sync
uv run ruff check
uv run pytest
```

The helper program in `sdlc/` uses only Python's standard library, so the plugin's hooks run with no install step.

## Design

The design and the milestone plans are in `docs/`.
