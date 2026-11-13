# Review policy

Instructions for reviewers of this repo, human or agent. A rule that the code must follow belongs in `CLAUDE.md` or `AGENTS.md`, where every session reads it. This file is only about how to review.

## What failure looks like here

<!-- Two or three sentences. Name the worst realistic outcomes in this repo, so a reviewer knows
what to hunt for. For a docs repo it is "it lies"; for config, "it misroutes". -->

## Evidence

A finding cites a file and a line, and says what input or state makes it fail. A guess from a name is not a finding.

## Tags

- **Important:** a bug, a security problem, or a break of the spec. Must be answered before the PR ships.
- **Nit:** style or taste. At most five per review; drop the rest.
- **Pre-existing:** a bug this PR did not introduce. Not fixed here: it becomes its own issue.

## Skip

<!-- Paths a reviewer should not read: generated code, lock files, golden files, vendored code. -->

## Summaries

Start with the count of findings by tag. When there is nothing to fix, say so in one line.
