# Plan: <title>

Issue #<number>. As of <date>. Builds [spec.md](spec.md).

<!-- A tier 1 plan has no spec: replace the line above with two sentences on what is wrong and
what the fix is, and keep one batch. -->

## What was found

<!-- Facts from reading the code that shape the plan: where things are, what already exists to
reuse, what turned out different from the spec's assumptions. -->

## Batches

<!-- A batch is the smallest unit that passes the gates by itself, and becomes one commit.
A reader must be able to build each batch with no design choices left to make. -->

### Batch 1: <name>

- **Mark:** red-first
  <!-- red-first (the default; mandatory for a bug fix), after, or none. `after` and `none` need
  a reason here: the tests can't exist before the code, or there is nothing to test. -->
- **Files:**
  <!-- Every file this batch creates or changes, with what changes in it. -->
  - `path/to/file`:
- **Tests:**
  <!-- Each test, the requirement it proves, and where it lives. -->
  - `path/to/test::name` proves R1:
- **Steps:**
  <!-- What to do, in order, exactly enough that nothing is left to decide. -->

## The gate

<!-- The commands each batch must pass, from .claude/sdlc.yaml, plus anything this work adds. -->

## Decisions

<!-- Choices the author should see, each with the default in bold and the alternative. -->

## How to revert

<!-- Tier 3 only; delete this section otherwise. -->
