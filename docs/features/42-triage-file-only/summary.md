# Summary: Triage: file an issue without starting it

Issue #42. As of 2026-11-28.

## What was built

- **Batch 1, search the open issues.** A new command, `sdlc issue search <words>`, prints the open issues that match, one `#<id> <title>` per line, or `no open issue matches`. `GitHub.search_issues` and `get_issue` now read an issue through the same code. `sdlc issue view` takes exactly one id.
- **Batch 2, the file-only path in the triage skill.** `/sdlc:triage <description>` searches for a duplicate before showing the draft. It also offers **File it, don't start**, and `--file-only` leaves that as the only way forward. Filing creates the issue and stops: no `git`, no `sdlc start`, `pr` or `labels`. `--file-only` with a number stops without starting the issue. `--file-only` alone asks what the idea is. The skill's description and `docs/design.md` say the same.
- **Review fixes.** `issue create` needs `--title`, and all of `sdlc issue`'s usage checks run before the repo is read. An issue whose title isn't text is an unreadable reply. The search step uses plain words and reads a likely hit before judging it. It also says what follows a hit that covers the idea.

## What changed from the design

- Departure: `issue create` refuses a missing `--title` (found in the code review; no R changes).
- Departure: an issue whose title isn't text is an unreadable reply (from the code review). R2 is unchanged as written.
- Departure: R7: the skill's search step also says to use plain words, to read a likely hit, and what follows a covering hit. R7's listed points still hold.

## Flags

- **Breaking changes:** `feat(triage)!` and `fix(issue)!` change `skills/triage/SKILL.md`, which is a breaking path. `sdlc issue view` with no id, or with two, now exits 1 with a message, where before it was an argparse error (exit 2) or an unhandled call.
- **The design was accepted automatically** (`by: autopilot`). Scores 2/2/1, no protected path.
- **The design review** found 0 blockers and 2 majors, and both majors were fixed. None was declined.
- **Code review findings declined** (first round at `high`, then one re-review of the fixes):
  - *Search qualifiers and operators should be handled in code.* Declined: the design (R1, D4) sends the query to GitHub as given. The skill now says to search with plain words.
  - *A search word starting with `-` is read as an option.* Declined for the same reason. The skill avoids leading `-`.
  - *The bodies are fetched and not printed.* Declined: R1 names the fields. The skill reads a likely hit with `sdlc issue view`.
  - *`--title` and `--body` are ignored on `view` and `search`.* Declined: minor, and `view` already ignored them before this ticket.
  - *A null `number` or label name gets past the check.* Declined: `gh` doesn't return those as null, and label reading predates this ticket.
  - *A title of only whitespace reaches `gh`.* Declined: `gh` refuses it, and the refusal comes back as a clear `sdlc:` error.
  - *No test pins that the usage checks run before the repo is read.* Declined as a nit.
  - *The skill test pins a loose phrase ("names it").* Declined as a nit. The other phrases it pins are specific.
- **Security review:** no findings.

## Evidence

On the final commit:

```
$ prek run --all-files --hook-stage pre-commit
(no hooks at this stage)

$ prek run --all-files --hook-stage pre-push
sdlc pre-push............................................................Passed
uv run ruff check........................................................Passed
uv run ruff format --check...............................................Passed
uv run pytest -q.........................................................Passed

$ python -m pytest -q
908 passed, 3 skipped
```
