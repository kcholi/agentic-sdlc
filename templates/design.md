# <title>

Issue #<number>, tier <N>.

<!-- One document per ticket. It says what is wanted, how it will be built, and how we will know
it works. It doesn't write the code out: the builder decides how, within the interfaces and
behaviours stated here. Remove these comments and any section marked for another tier.

An open choice that the repo can't settle is written as [NEEDS DECISION] with the options, and
put to the author. `sdlc accept` refuses the document while one is left. A question left on
purpose for later is written as deferred, without the marker. -->

## Why and what

<!-- Link the issue; don't restate it. A few lines on the problem and the outcome.
For a bug: what is observed, what is expected, and the root cause as confirmed in the code.
Non-goals: what this doesn't build, and what must not change. -->

## Design

<!-- Tier 2. The approach. The interfaces that change, exactly: signatures, command output,
settings keys, file formats. How it fails: what happens on bad input, a missing file, a
dependency that is down. When the project's settings name an architecture document, say where it
lands: the components touched or added, the volatility each encapsulates, and each new call
between components with the rule that allows it. Delete this section at tier 1 unless an
interface changes. -->

## Decisions

<!-- Tier 2, and tier 1 in autopilot. One line each: "D1. X over Y, because ...". Name the alternative that was set aside. One that autopilot took is "D1 (autopilot).". -->

## Behaviour

<!-- Numbered, one behaviour each, each proved by a named test in the plan. Never renumber.
Write the error cases too. Where two readings are possible, give an example. -->

- **R1.**

## Plan

<!-- Batches. A batch is the smallest unit that passes the project's checks by itself, and
becomes one commit. List files and tests, not steps: no code bodies. -->

### Batch 1: <name>

- **Mark:** red-first
  <!-- red-first (the default; mandatory for a bug fix), after, or none. `after` and `none`
  need a reason here. -->
- **Files:** `path/to/file`
- **Tests:** `path/to/test::name` (R1)

## Risk and revert

<!-- Only when undoing it takes more than `git revert`: data written, other projects that depend
on it, a migration. Delete this section otherwise. -->
