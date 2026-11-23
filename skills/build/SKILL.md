---
name: build
description: Build the current sdlc ticket from its accepted design, one batch at a time, with each batch's tests written and seen to fail before its code. Use at the build stage of an sdlc ticket, or when /sdlc:next hands over to it.
---

# Build: work the design, batch by batch, red tests first

The design is accepted, so its interfaces and behaviours are settled. Your job is to build what it says: how to write the code is yours to decide, within those interfaces and behaviours. Each batch becomes one commit that passes the project's checks.

The `sdlc` command is on the path. It records each batch's state and makes the commits. Don't commit a batch's work yourself.

## 1. Find where the build stands

Run `sdlc status`. The stage must be `build`; otherwise tell the author to run `/sdlc:next`.

**At tier 0** there is no design. The issue says what to build: read it with `sdlc issue view <number>`. Wherever a later step says "the design", read "the issue". The work is one batch, marked `none` unless the author asks for tests, so step 2 is skipped: start at step 3, whatever the table below says. The rules in step 3 about the files a batch lists and departures from the design don't apply. But if the work turns out to change the product's behaviour, or goes beyond what the issue says, stop and tell the author to re-triage with `/sdlc:triage`. Finish with step 4, using `--batch 1 --last`.

**At tiers 1 and 2,** read `design.md` in the ticket's folder. A ticket started before `design.md` existed has a `plan.md` instead, and maybe a `spec.md`: read those, and wherever this skill says "the design", read them. Then read the `build:` entry in `status.yaml` to see how far a previous session got:

| `build:` says | Start at |
| --- | --- |
| empty | Batch 1, step 2 |
| `{batch: N, phase: red}` | Batch N, step 3: the tests are committed, the code isn't written |
| `{batch: N, phase: green}` | Batch N+1 |

Tell the author which batch you are starting, in one line.

## 2. Red: write the batch's tests and see them fail

This step is for a batch marked `red-first`, which is the default and is mandatory for a bug fix. For a batch marked `after` or `none`, skip to step 3.

1. Write the tests the design lists for this batch, and nothing else. No code under test yet.
2. Work out the command that runs **only these tests**, one command per test where the runner allows it.
3. Record the red state:

   ```sh
   sdlc batch red --batch <N> --test "<command for one test>" --test "<another>" \
     --path <test file> --path <another test file>
   ```

   It runs each command and requires each one to fail. Then it commits the test files as a working commit and records the batch as red.

**If it refuses because a test passes,** stop and tell the author. Either the test proves nothing or the behaviour already exists. They decide which. Don't weaken the test to make it fail.

**Check why they fail.** A test should fail because the behaviour is missing: an assertion, or the missing function it calls. If it fails for another reason, such as a typo or a broken import in the test itself, fix the test before recording.

## 3. Green: write the code

Write the code for this batch, until the batch's tests pass.

- **Don't edit the red tests.** They are the design's claim about the behaviour, written before the code could bend them. If a test is wrong, that is a departure.
- **Don't build what the design doesn't ask for.** Something missing from the design is also a departure: say so, rather than quietly adding it.
- **Stay within the batch's files** where you can. Another file that must change, such as a test the change breaks, is a departure too.
- For a batch marked `after`, write its tests now.

**Departures.** Record each one in the batch's commit message body, one line each, so ship can collect them:

```
Departure: R3: <what changed and why>
Departure: <what changed and why, when no R is affected>
```

A departure that leaves every R as written needs no stop: record it and carry on. A departure that **changes an R** stops the build. Tell the author with the question dialog. On their word, edit `design.md` to match as part of the batch, so it goes into the batch's commit. Then, right after `sdlc batch green` (step 4), run `sdlc accept design` to record the changed design. Don't accept it in the middle of a batch: an acceptance commit above the red commit stops the batch from being folded. Until then, the gate hook and `sdlc next` say that `design.md` changed and ask for it to be accepted again. That is expected: finish the batch first.

If the work turns out bigger or riskier than the ticket's tier allows, for example it must touch a schema, stop and tell the author to re-triage with `/sdlc:triage`.

## 4. The gate: pass, and become one commit

Check that nothing unrelated is in the working tree (`git status`): everything uncommitted goes into the batch's commit. Then:

```sh
sdlc batch green --batch <N> --message "<type>(<scope>): <what the batch does>

Departure: ..."
```

Leave out the `Departure:` lines when there are none. Add `--last` on the design's final batch.

It runs the project's checks, from `.pre-commit-config.yaml`, through prek or pre-commit. If they pass, it records the batch as green and folds the red-test commit and the code into **one commit** with that message; the git hook adds the ticket footer. If a check fails, it changes nothing and prints the tool's output: fix the cause and run it again. Never skip or weaken a check to get past it. If it says prek is missing, or there is no config, tell the author what it says.

The message is in the conventional form, such as `feat(engine): axles stop inside a wheel's hole`. A commit that touches one of the project's breaking paths needs `!` after the type, or a `BREAKING CHANGE:` footer.

Then push, so that CI runs on the batch:

```sh
git push
```

The pre-push hook refuses a push that still holds a working commit. If it does, a batch wasn't finished: go back to step 4 for it.

## 5. Report, then the next batch

Tell the author, briefly: which batch is done, the checks that ran and that they passed, and any departure. Then carry on with the next batch at step 2.

Stop and wait for the author only where the design says a batch needs their eyes, where a departure changes an R, or where something failed that you can't fix.

**In autopilot** (`sdlc next` prints `autopilot: on`), these are stops, put to the author:

- a departure that changes an R, or touches a protected path (`protected_paths` in `.claude/sdlc.yaml`) that the design doesn't list;
- a tier that must rise, or at tier 0 work that goes beyond the issue;
- a red test that passes before its code exists;
- a check that still fails after three attempts to fix it;
- uncommitted changes outside the ticket's folder that this session didn't make;
- an edit that is refused by the gate.

A stop leaves autopilot on: once the author answers, carry on.

## 6. After the last batch

`sdlc batch green --last` moved the ticket to the review stage. Tell the author the build is done, and ask with the question dialog: go on to the review and ship now, or stop here. In autopilot, skip the question and run `sdlc:next` with the Skill tool.

## What this skill never does

- It never edits a red test to make it pass, and never deletes one.
- It never commits a batch by hand, or pushes a working commit.
- It never changes an accepted `design.md` without telling the author.
