# Plan: Tighten the intent, spec and plan templates, and refuse acceptance with an open decision

Issue #27. As of 2026-11-17. Builds [spec.md](spec.md).

This plan is written in the shape the spec proposes, with a Departures section.

## What was found

- `accept.accept()` in `sdlc/accept.py` runs its checks in this order today: the tier has the document, the file exists, then either "changed since accepted" (later acceptance) or "the stage is right" (first acceptance), then the grill check on a first acceptance. The marker check and the R27 guard fit between the third check and the grill check.
- `accept.advance()` reads no text. It sets the stage, saves `status.yaml` and commits the draft.
- `cli.cmd_advance()` prints `stage: <stage>`, then calls `_sync_labels()`. The draft's name is the new stage without its `grill-` prefix.
- `cli.main()` catches `AcceptError` and prints `sdlc: <message>` on stderr, with exit code 1. So an `AcceptError` message has no `sdlc: ` prefix of its own.
- `build.has_working_commits(root)` already exists. `sdlc/build.py` imports only `commits` and `status`, so `sdlc/accept.py` can import `build` with no import cycle.
- `status.content_hash()` reads bytes. Nothing in `sdlc/accept.py` decodes a document today.
- `tests/conftest.py` has the `repo` and `feature` fixtures. `tests/test_accept.py` has the `put()` helper, the `sdlc()` runner and the `open_major()` helper. `tests/test_build.py` has the `building()`, `red_then_code()`, `working()` and `ok()` helpers.
- `tests/test_templates.py` has `test_the_intent_template_has_the_playbooks_five_sections`, which pins the five old headings.
- `docs/design.md` describes the templates in one bullet of "Skills (milestone 1)", under **`brainstorm`**: "`intent.md` has the playbook's five sections ...". Its "Decisions taken" table ends with the "Code review" row.
- `ruff` allows lines of 120 characters.
- A known gap, which the `list-unclosed-gap` case pins: a fence opened inside a list item and never closed runs to the end of the text. A viewer ends it with the list item, and shows what follows as text. So the check skips a marker that a viewer shows. The spec's D6 and Risks name this exception.

## Batches

### Batch 1: find open decisions in a document's text

- **Mark:** red-first
- **Files:**
  - `sdlc/accept.py`: add `import re`, `MARKER`, `open_decisions()` and the private helpers `_PREFIX`, `_OPENING`, `_without_code_spans()`, `_run()` and `_closing()`.
  - `tests/test_accept.py`: add `test_open_decisions`.
- **Tests:**
  - `tests/test_accept.py::test_open_decisions` proves R13 to R17, and PD5. It is one test, parametrized over the items of `CASES` below, with the keys as ids. Each case is `(text, expected)`. Put `FENCES` and `CASES` at module level, just above the test.

    ```python
    FENCES = "\n".join([
        "```python",
        "[NEEDS DECISION]",
        "```text",
        "````",
        "   ~~~",
        "```",
        "~~~",
        "``` `x` [NEEDS DECISION]",
        "- ```sh",
        "  sdlc accept plan",
        "  ```",
        "[NEEDS DECISION] Which batch?",
    ])

    CASES = {
        "span": ("a `[NEEDS DECISION]` b", []),
        "double-span": ("a ``x ` [NEEDS DECISION] ` y`` b", []),
        "unclosed-span": ("a `[NEEDS DECISION] b", [(1, "a `[NEEDS DECISION] b")]),
        "unmatched-runs": ("a ``[NEEDS DECISION]` b", [(1, "a ``[NEEDS DECISION]` b")]),
        "fences": (FENCES, [(8, "``` `x` [NEEDS DECISION]"), (12, "[NEEDS DECISION] Which batch?")]),
        "comment": ("<!-- [NEEDS DECISION] the timeout -->", [(1, "<!-- [NEEDS DECISION] the timeout -->")]),
        "comment-span": ("<!-- a deferred question doesn't carry `[NEEDS DECISION]` -->", []),
        "two-markers": ("[NEEDS DECISION] a and [NEEDS DECISION] b", [(1, "[NEEDS DECISION] a and [NEEDS DECISION] b")]),
        "in-and-out": ("`[NEEDS DECISION]` and [NEEDS DECISION]", [(1, "`[NEEDS DECISION]` and [NEEDS DECISION]")]),
        "unclosed-fence": ("```\n[NEEDS DECISION]\nmore", []),
        "escaped": ("Use \\` then [NEEDS DECISION] then ` here", [(1, "Use \\` then [NEEDS DECISION] then ` here")]),
        "escaped-run": ("a \\`` [NEEDS DECISION] ` b", []),
        "double-backslash": ("a \\\\`[NEEDS DECISION]` b", []),
        "tilde-fence": ("~~~\n```\n[NEEDS DECISION]\n~~~~\n[NEEDS DECISION] after", [(5, "[NEEDS DECISION] after")]),
        "list-fence": (
            "- item\n\n    ```\n    [NEEDS DECISION]\n    ```\n[NEEDS DECISION] after",
            [(6, "[NEEDS DECISION] after")],
        ),
        "case": ("[needs decision] and [NEEDS DECISION ]", []),
        "none": ("No marker here.\n", []),
        "stripped": ("  [NEEDS DECISION] padded  ", [(1, "[NEEDS DECISION] padded")]),
        "longer-fence": ("````\n```\n[NEEDS DECISION]\n````\n[NEEDS DECISION] after", [(5, "[NEEDS DECISION] after")]),
        "tilde-in-backticks": ("```\n~~~\n[NEEDS DECISION]\n```\n[NEEDS DECISION] after", [(5, "[NEEDS DECISION] after")]),
        "crlf": ("a\r\n[NEEDS DECISION] b\r\n", [(2, "[NEEDS DECISION] b")]),
        "list-unclosed-gap": ("- Step:\n  ```sh\n  run x\n[NEEDS DECISION] which flag?", []),
        "form-feed": ("a\x0cb\n[NEEDS DECISION]", [(2, "[NEEDS DECISION]")]),
    }
    ```
- **Steps:**
  1. Write the test. Run `sdlc batch red --batch 1 --test "uv run pytest -q tests/test_accept.py::test_open_decisions" --path tests/test_accept.py`.
  2. In `sdlc/accept.py`, add `import re` to the imports.
  3. Add this code after `GRILL_OF`:

     ```python
     MARKER = "[NEEDS DECISION]"
     _PREFIX = re.compile(r"(?:[ \t]*(?:[-*+]|\d+[.)]) )*[ \t]*")
     _OPENING = re.compile(r"(`{3,}|~{3,})(.*)")


     def open_decisions(text: str) -> list[tuple[int, str]]:
         """Each line that holds MARKER outside a code span or a fenced block,
         as (line number from 1, the line with outer whitespace stripped)."""
         found = []
         fence = None  # (character, length) of the open fence
         for number, line in enumerate(text.split("\n"), start=1):
             line = line.removesuffix("\r")
             rest = line[_PREFIX.match(line).end() :]
             if fence:
                 char, length = fence
                 if re.fullmatch(rf"{re.escape(char)}{{{length},}}[ \t]*", rest):
                     fence = None
                 continue
             opening = _OPENING.match(rest)
             if opening and not (opening[1][0] == "`" and "`" in opening[2]):
                 fence = (opening[1][0], len(opening[1]))
                 continue
             if MARKER in _without_code_spans(line):
                 found.append((number, line.strip()))
         return found


     def _without_code_spans(line: str) -> str:
         """The line with each inline code span replaced by a space (spec R14)."""
         out = []
         i = 0
         while i < len(line):
             if line[i] == "\\" and line[i + 1 : i + 2] in ("`", "\\"):
                 out.append(line[i : i + 2])
                 i += 2
             elif line[i] == "`":
                 run = _run(line, i)
                 close = _closing(line, i + run, run)
                 if close is None:
                     out.append(line[i : i + run])
                     i += run
                 else:
                     out.append(" ")
                     i = close + run
             else:
                 out.append(line[i])
                 i += 1
         return "".join(out)


     def _run(line: str, start: int) -> int:
         end = start
         while end < len(line) and line[end] == "`":
             end += 1
         return end - start


     def _closing(line: str, start: int, length: int) -> int | None:
         """Where the next run of exactly `length` backticks starts, if there is one."""
         i = start
         while i < len(line):
             if line[i] == "`":
                 run = _run(line, i)
                 if run == length:
                     return i
                 i += run
             else:
                 i += 1
         return None
     ```

  4. Run `uv run ruff check`, and fix only the formatting it reports.
  5. Run `sdlc batch green --batch 1 --message "feat(accept): find open decisions in a document's text"`.

### Batch 2: refuse an open decision, warn on advance, guard a later acceptance

- **Mark:** red-first. Five tests pass before the code exists, because they pin behaviour that must not change. Step 5 writes them, after the code.
- **Files:**
  - `sdlc/accept.py`: import `build`; add `document_text()`, `refusal()`, `advance_warning()` and `_listed()`; add the R27 guard and the marker check to `accept()`.
  - `sdlc/cli.py`: `cmd_advance()` prints the warning.
  - `tests/test_accept.py`: the R18 to R21 and R29 tests below.
  - `tests/test_build.py`: the R27 tests below.
- **Tests,** red first:
  - `tests/test_accept.py::test_an_open_decision_is_not_accepted` proves R18 and R19. Parametrize it over `(1, "plan", "plan", [], "build")`, `(2, "intent", "intent", [], "spec")`, `(2, "spec", "spec", ["intent"], "plan")`, `(3, "grill-plan", "plan", ["intent", "spec"], "build")` as `(tier, stage, artifact, accepted, after)`. It calls `put()`, writes `"# doc\n[NEEDS DECISION] which one?\n"` to the document, and expects `AcceptError` with `"holds open decisions"` and `"line 2: [NEEDS DECISION] which one?"`. Then it checks that the stage, the `accepted:` entries and `HEAD` are unchanged. Last, it writes `"# doc\nSettled.\n"` to the document and calls `accept()` again, which succeeds and moves the stage to `after`.
  - `tests/test_accept.py::test_a_later_acceptance_with_an_open_decision_is_refused` proves R19. It calls `put(feature, 2, "plan", accepted=["intent"])`, writes the marker into `intent.md`, and expects `AcceptError` with `"holds open decisions"`.
  - `tests/test_accept.py::test_the_plan_refusal_says_a_plan_cannot_defer` proves the Contracts text. Parametrize it over the two cases below. It calls `put()`, writes `"# doc\n[NEEDS DECISION] which one?\n"` to the document, and calls `accept.accept()`. At tier 1, stage `plan`, the `AcceptError` message ends with `"Settle each one, or move it to a follow-up issue. A plan has no later document to defer to."`. At tier 2, stage `intent`, it ends with `"Settle each one, or write it as deferred to a later document, without the marker."`.
  - `tests/test_accept.py::test_the_marker_check_runs_before_the_grill_check` proves R20. It calls `put(feature, 3, "grill-spec", accepted=["intent"])`, adds `open_major()` to the record, writes the marker into `spec.md`, and expects an `AcceptError` that holds `"holds open decisions"` and doesn't hold the branch id `S1`.
  - `tests/test_accept.py::test_the_accept_command_prints_the_refusal` proves R18's message and exit code. At tier 1, stage `plan`, with `"# doc\n[NEEDS DECISION] which one?\n"` in `plan.md`, it runs `sdlc accept plan` and expects exit code 1, a stderr that starts with `"sdlc: plan.md holds open decisions, so it can't be accepted:\n  line 2: "`, and no new commit.
  - `tests/test_accept.py::test_the_advance_command_warns_of_open_decisions` proves R21. At tier 3, stage `spec`, it writes `"# spec\n[NEEDS DECISION] x\n"` to `spec.md` and runs `sdlc advance`. It expects exit code 0, `"stage: grill-spec"` on stdout, `"sdlc: spec.md holds open decisions. The grill can help settle them"` and `"  line 2: [NEEDS DECISION] x"` on stderr, and the stage `grill-spec` in `status.yaml`.
  - `tests/test_accept.py::test_a_document_that_is_not_utf8_is_still_checked` proves R29. At tier 1, stage `plan`, it writes `b"# plan\n\xff[NEEDS DECISION]\n"` to `plan.md` and expects `AcceptError` with `"line 2:"`.
  - `tests/test_accept.py::test_advance_warns_on_a_draft_that_is_not_utf8` proves R29 and R21. It is the advance test above, with `b"# spec\n\xff\n[NEEDS DECISION] x\n"` as the draft, and it expects `"  line 3: [NEEDS DECISION] x"`.
  - `tests/test_build.py::test_a_later_acceptance_waits_for_the_green_commit` proves R27. It calls `building(feature)` and `red_then_code(repo)`, and appends `"\n## Departures\n\n- Batch 1: x. Why: y. Affects: R1.\n"` to `plan.md`. `sdlc accept plan` then exits with code 1, and stderr holds `"plan.md can't be accepted again while the batch in progress has an unpushed working commit."` and ``"then run `sdlc accept plan` again."``. `HEAD` and the plan's stored hash are unchanged. After `ok("batch", "green", "--batch", "1", "--message", "feat(app): set x", cwd=repo)`, `ok("accept", "plan", cwd=repo)` succeeds.
  - `tests/test_build.py::test_accepting_the_spec_during_a_batch_names_the_spec` proves R27's message. It calls `building(feature, tier=2)`, writes `spec.md`, records its acceptance in `status.yaml`, and commits both with the message `"docs(spec): accept the spec\n\nAccepted: spec\nRefs: #34"`. Then it calls `red_then_code(repo)`, changes `spec.md`, and runs `sdlc accept spec`. It expects exit code 1, and `"spec.md can't be accepted again"` and `"sdlc accept spec"` on stderr.
  - `tests/test_build.py::test_the_guard_runs_before_the_marker_check` proves R20's order. It sets up as the first R27 test does, and appends `"[NEEDS DECISION] x\n"` to `plan.md` too. It runs `sdlc accept plan` once, and expects exit code 1, the R27 message, and no `"holds open decisions"` on stderr. It stops there: it runs neither `sdlc batch green` nor a second acceptance.
- **Tests,** after the code (step 5), because they pass today:
  - `tests/test_accept.py::test_a_mention_in_backticks_is_accepted` proves R18. At tier 1, stage `plan`, `plan.md` holds ``"# plan\nThe marker is `[NEEDS DECISION]`.\n"``, and `accept()` moves the stage to `build`.
  - `tests/test_accept.py::test_a_document_that_is_not_utf8_and_has_no_marker_is_accepted` proves R29. At tier 1, stage `plan`, `plan.md` holds `b"# plan\n\xff\n"`, and `accept()` moves the stage to `build`.
  - `tests/test_build.py::test_a_later_acceptance_outside_build_ignores_working_commits` proves R27's stage limit. It calls `building(feature, tier=2)`, then writes `spec.md` and records its acceptance as `test_accepting_the_spec_during_a_batch_names_the_spec` does. It sets the stage to `review` with `status.set_stage()` and `status.save()`, and commits. Then it calls `working(repo, "a.txt")` and changes `spec.md`. `ok("accept", "spec", cwd=repo)` succeeds.
  - `tests/test_accept.py::test_the_advance_command_is_silent_on_a_clean_draft` proves R21: at tier 3, stage `spec`, with `"# spec\n"` as the draft, `sdlc advance` exits with code 0, and `"holds open decisions"` is not on stderr.
  - `tests/test_accept.py::test_a_first_acceptance_checks_the_stage_before_the_marker` proves R20. At tier 2, stage `intent`, `spec.md` holds the marker, and `accept(repo, feature, "spec", ...)` raises the stage message ("is accepted at stage"), not `"holds open decisions"`.
  - The present tests of `tests/test_accept.py` and `tests/test_build.py` pass unchanged.
- **Steps:**
  1. Write the red tests. Run `sdlc batch red --batch 2` with one `--test "uv run pytest -q <path>::<name>"` for each red test above, and `--path tests/test_accept.py --path tests/test_build.py`.
  2. In `sdlc/accept.py`, change the import line to `from sdlc import build, commits, grill, status, tiers`. Add these functions after `_closing()`:

     ```python
     def document_text(path: Path) -> str:
         """The file's text, decoded as UTF-8 with errors="replace"."""
         return Path(path).read_bytes().decode("utf-8", errors="replace")


     def _listed(lines: list[tuple[int, str]]) -> str:
         return "\n".join(f"  line {number}: {text}" for number, text in lines)


     def refusal(name: str, artifact: str, lines: list[tuple[int, str]]) -> str:
         """Why `sdlc accept` refuses a document that holds open decisions."""
         if artifact == "plan":
             last = "Settle each one, or move it to a follow-up issue. A plan has no later document to defer to."
         else:
             last = "Settle each one, or write it as deferred to a later document, without the marker."
         return f"{name} holds open decisions, so it can't be accepted:\n{_listed(lines)}\n{last}"


     def advance_warning(name: str, lines: list[tuple[int, str]]) -> str:
         """What `sdlc advance` says about a draft that holds open decisions."""
         return (
             f"{name} holds open decisions. The grill can help settle them, "
             f"and `sdlc accept` refuses until they are:\n{_listed(lines)}"
         )
     ```

  3. In `accept()`, inside `if again:`, after the "hasn't changed since" check, add:

     ```python
             if data["stage"] == "build" and build.has_working_commits(root):
                 raise AcceptError(
                     f"{path.name} can't be accepted again while the batch in progress has an unpushed "
                     f"working commit.\nFinish the batch with `sdlc batch green`, then run "
                     f"`sdlc accept {artifact}` again."
                 )
     ```

     After the whole `if again: ... else: ...` block, and before the grill check, add:

     ```python
         lines = open_decisions(document_text(path))
         if lines:
             raise AcceptError(refusal(path.name, artifact, lines))
     ```

  4. In `sdlc/cli.py`, replace the body of `cmd_advance()` with:

     ```python
         root, folder = _ticket_folder()
         data = accept.advance(root, folder)
         print(f"stage: {data['stage']}")
         draft = folder / f"{data['stage'].removeprefix('grill-')}.md"
         lines = accept.open_decisions(accept.document_text(draft))
         if lines:
             print(f"sdlc: {accept.advance_warning(draft.name, lines)}", file=sys.stderr)
         _sync_labels(root, data)
         return 0
     ```

  5. Write the five tests listed "after the code".
  6. Run `sdlc batch green --batch 2 --message "feat(accept): refuse an open decision, and a later acceptance during a batch"`.

### Batch 3: the templates

- **Mark:** red-first. The R28 test passes before the change, because no template names the marker yet. Step 3 writes it, after the templates.
- **Files:**
  - `templates/intent.md`: the full text in step 2.
  - `templates/spec.md`: the full text in step 2.
  - `templates/plan.md`: the changes in step 2.
  - `templates/summary.md`: the "What changed from the plan" comment in step 2.
  - `tests/test_templates.py`: import `accept` from `sdlc`; replace `test_the_intent_template_has_the_playbooks_five_sections`; add the tests below and the helpers `headings()` and `section()`.
- **Tests,** red first. `headings(name)` returns the lines of `templates/<name>` that start with `"## "`. `section(name, heading)` returns the text from that heading to the next `"## "` line, with each run of whitespace collapsed to one space: `" ".join(text.split())`. So a phrase is found however a comment wraps.
  - `test_the_intent_template_has_its_six_sections_in_order` proves R1: `headings("intent.md")` equals the six headings of the spec's Contracts, in order.
  - `test_the_intent_template_asks_for_numbers_and_a_split` proves R2: the Constraints section holds `"numbers"`; the template holds `"one screen"` and `"split"`.
  - `test_the_intent_template_defers_without_the_marker` proves R3: the Open questions section holds `"later document"` and ``"`[NEEDS DECISION]`"``.
  - `test_the_spec_template_has_its_nine_sections_in_order` proves R4: `headings("spec.md")` equals the nine headings of the spec's Contracts, in order.
  - `test_the_spec_template_numbers_its_decisions` proves R5: the Decisions section holds `"- **D1.**"`, `"rejected"` and `"Never reuse"`.
  - `test_the_spec_template_has_an_optional_contracts_section` proves R6: the Contracts section holds `"Optional"`, `"signatures"`, `"file formats"` and `"command output"`.
  - `test_the_spec_template_gives_the_requirement_form` proves R7: the Requirements section holds `"When <trigger>, the system shall <behaviour>."`, `"error cases"` and `"read two ways"`.
  - `test_the_spec_template_asks_what_must_not_change` proves R8: the Out of scope section holds `"Not built"` and `"Must not change"`.
  - `test_the_plan_template_has_its_seven_sections_in_order` proves R9: `headings("plan.md")` equals the seven headings of the spec's Contracts, in order.
  - `test_the_plan_template_has_a_tier_1_context` proves R10: the Context section holds `"Tier 1 only; delete this section at tiers 2 and 3."`, `"Observed"`, `"Expected"`, `"Root cause"`, `"confirmed"`, `"Change"`, `"Why"` and `"Acceptance criterion"`.
  - `test_the_plan_template_has_a_departures_log` proves R11: among the raw lines of `templates/plan.md` between `## Departures` and `## How to revert`, one is exactly `"None."`. The Departures section also holds `"in the batch that makes it"`, ``"replaces `None.`"`` and `"comes back"`.
  - `test_the_summary_template_asks_for_the_departures` proves R12: the "What changed from the plan" section holds `"Departures section"`.
- **Tests,** after the templates (step 3):
  - `test_a_template_names_the_marker_only_in_code` proves R28. Parametrize it over `intent.md`, `spec.md`, `plan.md` and `summary.md`. It expects `accept.open_decisions(text) == []`.
  - The present tests `test_the_spec_template_numbers_its_requirements` and `test_the_plan_template_asks_for_mark_files_and_tests_per_batch` pass unchanged.
- **Steps:**
  1. Write the red tests, and delete `test_the_intent_template_has_the_playbooks_five_sections`. Run `sdlc batch red --batch 3` with one `--test` for each red test, and `--path tests/test_templates.py`.
  2. Write the templates:
     - `templates/intent.md`, the whole file:

       ```markdown
       # Intent: <title>

       Issue #<number>. As of <date>.

       <!-- An intent says what is wanted and why, not how. If it runs past one screen, the issue is
       probably several issues: split it. -->

       ## Problem

       <!-- What is wrong or missing today, and for whom. Evidence where there is some. Not the solution. -->

       ## Proposed outcome

       <!-- What is true when this is done, in terms a user or an owner would check. -->

       ## Affected users and systems

       <!-- Who notices, and which packages, surfaces, schemas or data it touches. -->

       ## Constraints

       <!-- What must hold: ADRs that bind, budgets, compatibility. Give numbers where a limit exists,
       such as "under 2 s" or "no new dependency". What this work won't do goes in Non-goals. -->

       ## Non-goals

       <!-- What this work won't do, though a reader might expect it. "None" is a valid answer. -->

       ## Open questions

       <!-- What is not yet known, each with who or what will answer it. A question for a later document
       names that document ("The spec decides.") and doesn't carry `[NEEDS DECISION]`. A question this
       intent must settle before acceptance starts with `[NEEDS DECISION]`. "None" is a valid answer. -->
       ```

     - `templates/spec.md`, the whole file:

       ```markdown
       # Spec: <title>

       Issue #<number>. As of <date>. Answers [intent.md](intent.md).

       <!-- A question this spec must settle before acceptance starts with `[NEEDS DECISION]`, and
       `sdlc accept` refuses the spec until none is left. -->

       ## Summary

       <!-- Two or three sentences: what is built and the approach chosen. -->

       ## Approach

       <!-- The design, in sections sized to their difficulty. Name the units, what each one does, and
       how they talk to each other. The alternatives set aside go in Decisions. -->

       ## Decisions

       <!-- Numbered, one choice each: what was decided, the alternative it rejected, and why. Never
       reuse a number: retire it. A question the plan answers is written "Deferred to the plan: ...". -->

       - **D1.**

       ## Contracts

       <!-- Optional; delete it when no interface changes. The exact signatures, file formats and command
       output of each changed interface, as code blocks. -->

       ## Requirements

       <!-- Numbered, one behaviour each, in the form "When <trigger>, the system shall <behaviour>."
       Give the error cases, and an example wherever a requirement could be read two ways. The plan, the
       grill and the tests point at these numbers, so never renumber: retire a number, don't reuse it. -->

       - **R1.**
       - **R2.**

       ## Failure handling

       <!-- What happens when inputs are bad, a dependency is down, or a step half finishes. -->

       ## Testing

       <!-- How each requirement is proven, and what can't be tested automatically. -->

       ## Out of scope

       <!-- Two lists. Not built: what a reader might expect that this work doesn't build. Must not
       change: behaviour, interfaces and data that stay as they are. -->

       ## Risks

       <!-- Tier 3 only; delete this section otherwise. What could go wrong beyond this change, who or
       what depends on it, how it would be noticed, and how it is undone. Name the ADR this needs. -->
       ```

     - `templates/plan.md`: replace the comment under the `Issue #<number>` line (lines 5 and 6) with the comment in the first block below. Put the `## Context` section of that block after the new comment, before `## What was found`. Add the Departures section of the second block between `## Decisions` and `## How to revert`:

       ```markdown
       <!-- At tier 1 there is no spec: drop "Builds [spec.md](spec.md)." from the line above, fill in
       Context, and keep one batch. A plan can't defer a question: settle each one, or name a follow-up issue. A question
       still open starts with `[NEEDS DECISION]`, and `sdlc accept` refuses the plan until none is left. -->

       ## Context

       <!-- Tier 1 only; delete this section at tiers 2 and 3. For a bug: Observed, Expected, and the
       Root cause, with how it was confirmed. For a small change: the Change, Why, and one Acceptance
       criterion. -->
       ```

       ```markdown
       ## Departures

       <!-- One line per departure from this plan during the build, added in the batch that makes it:
       "- Batch <N>: <what changed>. Why: <reason>. Affects: <R or step>." The first entry replaces
       `None.`, and `None.` comes back when the last entry is removed. -->

       None.
       ```

     - `templates/summary.md`: replace the comment under `## What changed from the plan` with:

       ```markdown
       <!-- Every entry of the plan's Departures section, then each departure the log missed: a changed
       file that no batch lists. Each with its reason. "Nothing" is a valid answer. -->
       ```

  3. Write `test_a_template_names_the_marker_only_in_code`.
  4. Run `sdlc batch green --batch 3 --message "feat(templates)!: non-goals, decisions, contracts, a tier 1 context and a departures log"`.

### Batch 4: the skills

- **Mark:** red-first
- **Files:**
  - `skills/brainstorm/SKILL.md`: the two blocks and the self-check line in step 2.
  - `skills/build/SKILL.md`: the departure changes in step 3.
  - `skills/ship/SKILL.md`: the changed bullet in step 4.
  - `skills/grill/SKILL.md`: the changed sentence in step 5 (PD6).
  - `tests/test_templates.py`: the five tests below.
- **Tests:**
  - `tests/test_templates.py::test_the_brainstorm_skill_states_the_writing_rules` proves R22. The skill holds `"ASD-STE100"`, `"20 words"`, `"25 words"` and `"descriptive rules"`, and `"complian"` doesn't appear in its lower-cased text.
  - `tests/test_templates.py::test_the_brainstorm_skill_says_how_to_use_the_marker` proves R23. The skill holds ``"`[NEEDS DECISION]`"``, `"Deferred to the plan"`, `"follow-up issue"` and `"**Open decisions:**"`.
  - `tests/test_templates.py::test_the_build_skill_logs_departures` proves R24. The skill holds `"## Departures"`, ``"replaces `None.`"``, `"sdlc accept plan"` and `"Contracts or Decisions"`.
  - `tests/test_templates.py::test_the_ship_skill_lists_the_departures` proves R25. The skill holds `"Departures section"`, `"--name-only"`, `"...HEAD"` and ``"Don't change `plan.md`"``.
  - `tests/test_templates.py::test_the_grill_skill_handles_an_open_decision_refusal` proves PD6. The grill skill holds `"holds open decisions"` and `"is not a grill branch"`.
- **Steps:**
  1. Write the tests. Run `sdlc batch red --batch 4` with one `--test` for each test, and `--path tests/test_templates.py`.
  2. In `skills/brainstorm/SKILL.md`:
     - In section 4, after the list "Rules that the later stages depend on", add this text:

       ````markdown
       **Open decisions.** Start a question that this document must answer before acceptance with `[NEEDS DECISION]`. Put it at the start of the item, in the section where the answer belongs. `sdlc accept` refuses the document while the marker stands outside code. When the question is settled, rewrite the item and remove the marker. To mention the marker in the text, put it in backticks.

       A question that a later document answers is deferred, not open: name that document, without the marker. Put it in the intent's Open questions or the spec's Decisions. A plan has no later document, so it can't defer: settle every question, or name a follow-up issue for work outside this ticket.

       ```text
       - **D3.** [NEEDS DECISION] Which file name: grill-spec.md or spec-grill.md?   <- open
       - **D3.** The file is grill-spec.md. Rejected: spec-grill.md, because ...     <- settled
       - Deferred to the plan: which batch adds the hook.                            <- deferred
       ```

       **Writing rules.** A builder executes the plan, and the spec's Requirements, Contracts and Failure handling, literally. Those parts follow rules taken from the ASD-STE100 writing standard. Its dictionary is not used.

       | Document | STE rules | Descriptive rules | Exempt |
       | --- | --- | --- | --- |
       | Intent | | | All of it |
       | Spec | Requirements, Contracts, Failure handling | Summary, Approach, Decisions, Testing, Out of scope, Risks | |
       | Plan | All of it | | |

       The STE rules. An *instruction* tells the reader to do something, such as a plan's step. A *description* says what is or what happens, such as a requirement or a contract.

       1. One instruction, or one behaviour, per sentence.
       2. An instruction has 20 words at most. A description has 25 words at most.
       3. Active voice: name who or what acts.
       4. Instructions are in the imperative.
       5. One name for each thing, taken from the code, the accepted documents, or the project's glossary where it has one. No synonyms.
       6. Required behaviour uses "shall". No "should", "may", "appropriate", "as needed", "etc." or "and/or" in a requirement.

       The descriptive rules: one topic per paragraph, active voice where something acts, and one name for each thing. No limit on sentence length.
       ````

     - In section 5, add this bullet after **Scope:**:

       ```markdown
       - **Open decisions:** search for `[NEEDS DECISION]`. Settle each one with the author, or defer it as section 4 says, before you hand over.
       ```
  3. In `skills/build/SKILL.md`, step 3:
     - In the bullet **Don't edit the red tests.**, replace "that is a departure from the plan: say so to the author, change `plan.md` to match in the same batch, and note it for the summary." with "that is a departure: follow **A departure** below."
     - In the bullet **Don't build what the plan doesn't list.**, replace "stop and say so, rather than quietly adding it." with "follow **A departure** below, rather than quietly adding it."
     - In the bullet **Touch only the files the batch lists.**, replace "that is a finding about the plan. Tell the author, and add the file to the plan." with "that is a departure: follow **A departure** below, and add the file to the batch's **Files:**."
     - After the bullet that starts "For a batch marked `after`", and before the paragraph that starts "If the work turns out bigger or riskier", add:

       ```markdown
       **A departure** is any way the build differs from the accepted plan: a changed step, a changed test, a file the plan didn't list, or work it didn't describe. For each one:

       1. Add one line to the plan's `## Departures` section, in this batch: `- Batch <N>: <what changed>. Why: <reason>. Affects: <R or step>.` The first entry replaces `None.`. A plan written from the old template has no Departures section: add `## Departures` with the entry, just before `## How to revert`, or at the end when there is none.
       2. When the departure changes anything in the spec's Requirements, Contracts or Decisions, change `spec.md` in this batch too.
       3. Stop and tell the author. They agree to the departure, or refuse it, now, before the green commit.
       4. If they refuse, undo the departure. Put `plan.md` and `spec.md` back exactly as they were accepted: `None.` back when the line was the only entry, or the whole `## Departures` section removed when you added it.
       5. Until the green commit, ignore the warnings from `sdlc next` and the gate hook that the plan changed since it was accepted. `sdlc accept` refuses at the build stage while the batch has a working commit.
       6. After the green commit, run `sdlc accept plan`, and `sdlc accept spec` when the spec changed. This records the consent the author gave in item 3.
       ```

     - In step 4, after the paragraph that starts "It runs the project's gate commands", add: "If the batch made a departure, run `sdlc accept plan` now, and `sdlc accept spec` when the spec changed, before the push."
  4. In `skills/ship/SKILL.md`, section 2, replace the bullet **What changed from the plan:** with:

     ```markdown
     - **What changed from the plan:** every entry of the plan's `## Departures` section. A plan with no Departures section counts as `None.`. Then find the departures the log missed. List the files the ticket changed with `git diff --name-only <base>...HEAD`, where `<base>` is `main`, or `master` when there is no `main`. Leave out the ticket's feature folder. Name each remaining file that no batch lists under **Files:**, as a departure the log missed. Don't change `plan.md`: the summary is the record of these.
     ```

  5. In `skills/grill/SKILL.md`, section 6, replace "If the command refuses, it lists what is still open. Go back to `sdlc grill next`." with:

     ```markdown
     If the command refuses, it says why. When it lists grill branches, go back to `sdlc grill next`. When it says the document holds open decisions, settle each listed line with the author, edit the document, and run the command again. Such a change is not a grill branch, and needs no `sdlc grill apply`.
     ```

  6. Run `sdlc batch green --batch 4 --message "feat(skills)!: writing rules, the open-decision marker and the departures log"`.

### Batch 5: the design document

- **Mark:** none. `docs/design.md` has no test; spec R26 is checked by reading.
- **Files:**
  - `docs/design.md`: the bullet on templates under **`brainstorm`**, a new bullet after it, and a new row in "Decisions taken".
- **Tests:** none.
- **Steps:**
  1. In the **`brainstorm`** list, replace "`intent.md` has the playbook's five sections: problem, proposed outcome, affected users and systems, constraints, open questions." with "`intent.md` has six sections: problem, proposed outcome, affected users and systems, constraints, non-goals and open questions. The first five are the playbook's."
  2. In the same bullet, after "so that the plan, the grill and the tests can point at them.", add: "It also has numbered decisions (D1, D2 and so on), each naming the alternative it rejected, and an optional Contracts section with the exact form of each changed interface."
  3. In the same bullet, after "A T3 plan has a section on how to revert the change.", add: "A T1 plan has a Context section in place of a spec. For a bug it gives what was observed, what was expected, and the confirmed root cause. For a small change it gives the change, why, and one acceptance criterion. Every plan has a Departures section: the build logs each departure there, one line each, and the author accepts the plan again."
  4. After that bullet, add this bullet: "- Any of the three documents may hold the marker `[NEEDS DECISION]` while it is a draft. `sdlc accept` refuses a document that holds it outside code, and names the lines. `sdlc advance` only warns. A question for a later document is deferred, without the marker; a plan can't defer. The plan, and the spec's Requirements, Contracts and Failure handling, follow writing rules taken from ASD-STE100. The intent is exempt."
  5. After the "Code review" row of "Decisions taken", add: "| Open decisions and writing rules | A `[NEEDS DECISION]` marker that `sdlc accept` refuses. Writing rules taken from ASD-STE100 for the parts of a document an agent executes literally (issue #27) |"
  6. Run `sdlc batch green --batch 5 --message "docs(design): the marker, the writing rules and the new sections" --last`.

## The gate

From `.claude/sdlc.yaml`, for every batch:

- `uv run ruff check`
- `uv run pytest -q`

This work adds no gate.

## Decisions

- **PD1. The R27 tests live in `tests/test_build.py`.** That file has the `building()`, `red_then_code()` and `working()` helpers that make a build stage and a working commit. Rejected: `tests/test_accept.py`, which would copy those helpers.
- **PD2. `refusal()` and `advance_warning()` are public functions in `sdlc/accept.py`.** The command and the tests share one text. Rejected: building the text inside `cli.py`, which `accept()` can't reach.
- **PD3. Five batches.** The templates and the skills are separate commits, because each is a breaking change with its own scope. The design document is its own `docs` commit. Rejected: one batch for templates and skills, which mixes two scopes in one breaking commit.
- **PD4. A test that passes before the code exists is written after the code, in the same batch.** Five tests in batch 2 and one in batch 3 pin behaviour that must not change. `sdlc batch red` refuses a test that passes, so these tests can't be red. Rejected: separate `after` batches for them, which split one behaviour across two commits.
- **PD6. Batch 4 also changes the grill skill.** The spec's R22 to R25 name the brainstorm, build and ship skills only. But R18 adds a refusal that can come after a grill settles, and the grill skill's present text then sends the agent back to `sdlc grill next`, which has nothing open. Rejected: leaving the grill skill unchanged, which lets that loop happen. A decision settled at that point needs no new grill round: the author decides each listed line in the conversation, and `sdlc accept` records their word, as at any acceptance. Rejected: recording each settled line as a grill branch, which adds a round for a choice the author has already made.
- **PD5. `open_decisions()` splits the text on `\n` and removes a trailing `\r` from each line.** So `\r\n` line endings give the same line numbers as `\n`, and the numbers match an editor's. Rejected: `str.splitlines()`, which also splits on a form feed, `\x85`, U+2028 and other separators, so its line numbers can differ from an editor's.

## Departures

<!-- One line per departure from this plan during the build, added in the batch that makes it:
"- Batch <N>: <what changed>. Why: <reason>. Affects: <R or step>." The first entry replaces
`None.`, and `None.` comes back when the last entry is removed. -->

None.

## How to revert

- Revert the five batch commits, newest first, with `git revert`. No data or schema changes, so nothing else needs undoing.
- Revert the ticket as a whole. Don't revert only the code: batch 3's R28 test calls `accept.open_decisions()`, and the build skill describes the R27 guard, so both would be wrong without batches 1 and 2.
- Documents written in the new shape stay readable after a revert: the extra sections do no harm.
