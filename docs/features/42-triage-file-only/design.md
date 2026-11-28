# Triage: file an issue without starting it

Issue #42, tier 2.

## Why and what

The issue: `sdlc issue view 42`. Today `/sdlc:triage <description>` drafts an issue, creates it and goes straight on to give it a tier and make its branch, worktree and draft PR. An author who only wants to capture an idea has no way to stop after the issue exists.

This ticket adds a file-only path to the triage skill: draft the issue, check the open issues for one that already covers it, create it on the author's word, and stop. To check for duplicates, the `sdlc` command gets a search of open issues, because the skill never calls `gh` itself.

**Non-goals:**

- No interview. The draft comes from the description and the code, as the design stage does since #40.
- No tier, branch, worktree, folder, `status.yaml`, draft PR or labels for a filed-only issue. Triaging it later is the usual `/sdlc:triage <number>`.
- No change to `/sdlc:triage <number>`, or to what happens after the issue exists on the usual path.
- No fuzzy or semantic matching. The search is GitHub's issue search; the skill judges whether a hit really covers the idea.
- No new label such as `idea` or `untriaged`.

## Design

**The skill.** `skills/triage/SKILL.md`, section 2, "A description was given", becomes:

1. Draft the title and four-part body from the description and the code, as today.
2. Search the open issues with `sdlc issue search "<a few key words from the draft>"`. If a hit covers the idea, name it, and say that the work goes there. Create nothing unless the author says the new issue is still wanted. If the search fails, say so, and ask whether to create the issue anyway.
3. Show the draft. In the question dialog, the author chooses: **Create it and start** (first; today's path), **File it, don't start**, or **Change it**. With `--file-only` in the arguments, the dialog offers only **File it** and **Change it**. After **Change it**, step 2 runs again if the change moved the draft's subject.
4. On **File it**, run `sdlc issue create`, tell the author the new number and that `/sdlc:triage <number>` starts it later, and stop. The skill runs no other command: no `git`, no `sdlc start`, no `sdlc pr`, no `sdlc labels`. So it can run in the middle of other work on any branch, in any checkout.

**Reading the arguments.** `--file-only` is taken out of the arguments first, and what is left is read as a number, a description or nothing, as today:

- `--file-only` with a number: the issue already exists, so there is nothing to file. The skill says so, names the issue, and stops without starting it.
- `--file-only` alone: the skill asks what the idea is, then goes on file-only.

The argument hint in the skill's front matter gains `[--file-only]`. Its `description` and its opening paragraph say that triage can also file an issue without starting it. Today both say it always ends with a branch, a folder and a PR. `docs/design.md`'s account of triage gains the same sentence. The duplicate search runs on both paths, because it costs one call and a duplicate is as unwanted when starting as when filing.

**A known limit.** GitHub's search index can lag a newly created issue by a short time. An idea filed twice within that window may not be caught as a duplicate. This is accepted; the skill doesn't wait or retry.

**The tracker.** `sdlc/tracker.py`, class `GitHub`, gains one method:

```python
def search_issues(self, query: str, limit: int = 10) -> list[Issue]:
    """Open issues that GitHub's issue search matches for `query`, best match first."""
```

It runs `gh issue list --state open --search <query> --json number,title,body,state,labels --limit <limit>`, and reads each entry the way `get_issue` does: the reading of one entry is shared between the two. A reply that can't be read raises `TrackerError`, and the message names the `gh` call that gave it (`gh issue list` here, `gh issue view` there). A failing `gh` raises `TrackerError` through `_run`, as everywhere else.

**The command.** `sdlc issue` takes a third action, `search`:

```
sdlc issue search <words...>
```

The parser's single optional `id` positional becomes `terms`, with `nargs="*"`, and `cmd_issue` branches on each action explicitly:

- `view` needs exactly one term, the id. Zero or more than one is refused with `UsageError`: "`issue view` takes one issue id". Today two ids are an argparse error, exit 2. Now they are exit 1 with that message.
- `create` takes no terms. Any term is refused: "`issue create` takes `--title` and `--body`, not words".
- `search` joins the terms with spaces into one query. With no terms it refuses: "give the words to search the open issues for". It calls no tracker then.
- `search` prints one line per hit, `#<id> <title>`, best match first, at most 10. With no hit it prints `no open issue matches`, and exits 0.
- A tracker error is printed as `sdlc: ...` with exit 1, as for the other actions.

`issue create`, `issue view` and `issue search` read `.claude/sdlc.yaml` and talk to the tracker. They don't read `status.yaml`. The only `git` they run is `git rev-parse` in `_root()`, to find the repo's root; no command that changes the checkout. A test pins that for all three.

## Decisions

- **D1 (autopilot).** A `search` action on `sdlc issue` over a separate `sdlc issue list` with filters, because the skill needs exactly one thing (open issues matching some words) and the existing `issue` command already groups the tracker calls the skills make.
- **D2 (autopilot).** The duplicate search runs on both description paths over only on `--file-only`, because a duplicate is as unwanted when starting work. It is one call, and it changes nothing when there is no hit.
- **D3 (autopilot).** The file-only choice is both an argument (`--file-only`) and a choice in the draft's dialog, over the argument alone, as the issue asks for both. The argument only removes the "start" option.
- **D4 (autopilot).** The skill judges whether a hit covers the idea, over a similarity score in `sdlc`, because GitHub's search ranking is good enough to list candidates, and judging overlap is reading, not arithmetic.

## Behaviour

- **R1.** `GitHub.search_issues(query)` calls `gh issue list --state open --search <query> --json number,title,body,state,labels --limit 10` and returns the hits as `Issue` values, in GitHub's order.
- **R2.** A `search_issues` reply that isn't a JSON list of issues raises `TrackerError` that says the `gh issue list` reply can't be read. A failing `gh` raises `TrackerError` with its message.
- **R3.** `sdlc issue search <words...>` prints `#<id> <title>` for each hit, one per line, and exits 0. For example, `sdlc issue search triage file` with one hit, #42, prints `#42 Triage: file an issue without starting it`.
- **R4.** `sdlc issue search` with no hit prints `no open issue matches`, and exits 0.
- **R5.** `sdlc issue search` with no words exits 1 with "give the words to search the open issues for", and calls no tracker.
- **R6.** `sdlc issue create`, `view` and `search` leave the checkout as they found it. In a repo on a ticket branch with uncommitted changes, the branch, `HEAD`, `git status --porcelain` and the list of worktrees are the same before and after. That holds whatever the branch: it may be `main`, or another ticket's.
- **R7.** The triage skill states the file-only path: the `--file-only` argument, the **File it, don't start** choice, `sdlc issue search` before the draft is shown, reporting a covering issue before anything is created, and stopping after `sdlc issue create` with no `git`, `sdlc start`, `sdlc pr` or `sdlc labels`. Its argument hint names `--file-only`, and its `description` says it can file an issue without starting it.
- **R8.** `sdlc issue view` with no id, or with two, exits 1 with "`issue view` takes one issue id". With one id it prints the issue as today.
- **R9.** The triage skill says what `--file-only` does with a number (the issue exists; stop without starting it) and with nothing else (ask for the idea, then stay file-only).

## Plan

### Batch 1: search the open issues

- **Mark:** red-first
- **Files:** `sdlc/tracker.py`, `sdlc/cli.py`, `tests/conftest.py`, `tests/test_tracker.py`
- **Tests:**
  - `tests/test_tracker.py::test_searching_lists_the_open_issues_that_match` (R1)
  - `tests/test_tracker.py::test_an_unreadable_search_reply_is_a_tracker_error` (R2)
  - `tests/test_tracker.py::test_a_failing_search_is_an_error_with_its_message` (R2)
  - `tests/test_tracker.py::test_issue_search_prints_each_hit` (R3)
  - `tests/test_tracker.py::test_issue_search_with_no_hit_says_so` (R4)
  - `tests/test_tracker.py::test_issue_search_needs_words` (R5)
  - `tests/test_tracker.py::test_the_issue_commands_leave_the_checkout_alone` (R6)
  - `tests/test_tracker.py::test_issue_view_takes_one_id` (R8)

`tests/conftest.py`'s fake `gh` answers `issue list` by printing `FAKE_GH_SEARCH`, a JSON list of issues, and `[]` when that variable is unset. An unreadable reply is a value of `FAKE_GH_SEARCH` that isn't such a list. `FAKE_GH_ISSUE_RAW` stays for `issue view` only.

### Batch 2: the file-only path in the triage skill

- **Mark:** red-first
- **Files:** `skills/triage/SKILL.md`, `docs/design.md`, `tests/test_templates.py`
- **Tests:**
  - `tests/test_templates.py::test_triage_can_file_an_issue_without_starting_it` (R7)
  - `tests/test_templates.py::test_file_only_with_a_number_or_nothing` (R9)

The commit is marked breaking (`feat!:`), as `breaking_paths` asks for `skills/**`.

## Review

Reviewer: 6 findings (0 blockers, 2 majors, 4 nits), 2026-11-28
