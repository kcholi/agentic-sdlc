# Review policy

Instructions for reviewers of this repo, human or agent. A rule that the code must follow belongs in `CLAUDE.md` or `AGENTS.md`, where every session reads it. This file is only about how to review.

## What failure looks like here

This repo's skills, hooks and git hooks run inside other people's projects. The worst outcomes are a gate that silently lets edits through, a hook that blocks or corrupts a user's commit, and `status.yaml` or grill-record state that is written wrongly and strands a ticket. Also hunt for skill text that tells the model to do something the helper program doesn't support.

## Evidence

A finding cites a file and a line, and says what input or state makes it fail. A guess from a name is not a finding.

## Tags

- **Important:** a bug, a security problem, or a break of the spec. Must be answered before the PR ships.
- **Nit:** style or taste. At most five per review; drop the rest.
- **Pre-existing:** a bug this PR did not introduce. Not fixed here: it becomes its own issue.

## Skip

- `uv.lock`
- `.venv/`, `.pytest_cache/`, `.ruff_cache/`
- `docs/design.md` and `docs/m1-plan.md` (reference documents, reviewed when they are written)

## Summaries

Start with the count of findings by tag. When there is nothing to fix, say so in one line.
