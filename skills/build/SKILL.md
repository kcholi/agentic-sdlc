---
name: build
description: Build the current sdlc ticket from its accepted plan, one batch at a time, with each batch's tests written and seen to fail before its code. Use at the build stage of an sdlc ticket, or when /sdlc:next hands over to it.
---

# Build: work the plan, batch by batch, red tests first

The plan is accepted, so the design decisions are made. Your job is to build exactly what it says. Each batch becomes one commit that passes the project's gates.

The `sdlc` command is on the path. It records each batch's state and makes the commits. Don't commit a batch's work yourself.

## 1. Find where the build stands

Run `sdlc status`. The stage must be `build`; otherwise tell the author to run `/sdlc:next`.

**At tier 0** there is no plan or spec. The issue says what to build: read it with `sdlc issue view <number>`. Wherever a later step says "the plan", read "the issue". The work is one batch, marked `none` unless the author asks for tests, so step 2 is skipped: start at step 3, whatever the table below says. The rules in step 3 about the files a batch lists and departures from the plan don't apply. But if the work turns out to change the product's behaviour, or goes beyond what the issue says, stop and tell the author to re-triage with `/sdlc:triage`. Finish with step 4, using `--batch 1 --last`.

**At tiers 1 to 3,** read `plan.md` in the ticket's folder, and `spec.md` if there is one. Then read the `build:` entry in `status.yaml` to see how far a previous session got:

| `build:` says | Start at |
| --- | --- |
| empty | Batch 1, step 2 |
| `{batch: N, phase: red}` | Batch N, step 3: the tests are committed, the code isn't written |
| `{batch: N, phase: green}` | Batch N+1 |

Tell the author which batch you are starting, in one line.

## 2. Red: write the batch's tests and see them fail

This step is for a batch marked `red-first`, which is the default and is mandatory for a bug fix. For a batch marked `after` or `none`, skip to step 3.

1. Write the tests the plan lists for this batch, and nothing else. No code under test yet.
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

Write the code the plan describes for this batch, until the batch's tests pass.

- **Don't edit the red tests.** They are the plan's claim about the behaviour, written before the code could bend them. If a test is wrong, that is a departure from the plan: say so to the author, change `plan.md` to match in the same batch, and note it for the summary.
- **Don't build what the plan doesn't list.** Something missing from the plan is also a departure: stop and say so, rather than quietly adding it.
- **Touch only the files the batch lists.** If another file must change, that is a finding about the plan. Tell the author, and add the file to the plan.
- For a batch marked `after`, write its tests now.

If the work turns out bigger or riskier than the ticket's tier allows, for example it must touch a schema, stop and tell the author to re-triage with `/sdlc:triage`.

## 4. The gate: pass, and become one commit

Check that nothing unrelated is in the working tree (`git status`): everything uncommitted goes into the batch's commit. Then:

```sh
sdlc batch green --batch <N> --message "<type>(<scope>): <what the batch does>"
```

Add `--last` on the plan's final batch.

It runs the project's gate commands. If they pass, it records the batch as green and folds the red-test commit and the code into **one commit** with that message; the git hook adds the ticket footer. If a gate fails, it changes nothing and prints the output: fix the cause and run it again. Never skip or weaken a gate to get past it.

The message is in the conventional form, such as `feat(engine): axles stop inside a wheel's hole`. A commit that touches one of the project's breaking paths needs `!` after the type, or a `BREAKING CHANGE:` footer.

Then push, so that CI runs on the batch:

```sh
git push
```

The pre-push hook refuses a push that still holds a working commit. If it does, a batch wasn't finished: go back to step 4 for it.

## 5. Report, then the next batch

Tell the author, briefly: which batch is done, the gate commands that ran and that they passed, and any departure from the plan. Then carry on with the next batch at step 2.

Stop and wait for the author only where the plan says a batch needs their eyes, where you departed from the plan, or where something failed that you can't fix.

## 6. After the last batch

`sdlc batch green --last` moved the ticket to the review stage. Tell the author the build is done and that `/sdlc:next` carries on.

## What this skill never does

- It never edits a red test to make it pass, and never deletes one.
- It never commits a batch by hand, or pushes a working commit.
- It never changes an accepted `spec.md` or `plan.md` without telling the author.
