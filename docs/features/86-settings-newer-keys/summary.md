# Summary: let an older sdlc read settings written for a newer one

Issue #86. As of 2026-12-05.

## What was built

- **Batch 1, the version line and the rule.** `.claude/sdlc.yaml` can name the sdlc version it was written for, as `sdlc_version`. An sdlc older than that leaves out the keys it doesn't know, top-level and under `worktrees` and `mutation`, and names them once on stderr. That version or a newer one refuses an unknown key, as every sdlc does when no version is named. The refusal now names this sdlc's version and the ways out. The plugin goes from 0.7.0 to 0.8.0.
- **Batch 2, the session-start line.** The session-start hook names the settings' version, the plugin's version and each ignored key. `sdlc status` keeps its output, because the skills read it.
- **Batch 3, the product's design.** `docs/design.md` records the decision, the key in the example settings, how a project adopts a newer key, and the failure case.

## What changed from the design

- **R12:** the template carries `sdlc_version` commented out, not empty, because sdlc 0.7.0 and older refuse the key itself. It was found in code review, the author chose it, and the design was accepted again with the change.
- **The version's form:** each of the three numbers has at most nine digits. A longer one ended in Python's own error instead of a refusal. The design's Form line says so now.

## Flags

- **Breaking change:** a new settings key. A project that sets `sdlc_version` can't be read by sdlc 0.7.0 or older. That includes its git hooks and CI ticket check while they pin an older `rev`. After the merge, the `release` workflow pushes the tag `v0.8.0`.
- **A misspelled key is caught only in part.** Once the settings' version is above the hook and CI `rev`, those readers ignore a misspelled key like any newer one, so it can merge. The first up-to-date plugin then refuses the file by name. The author accepted the design knowing this.
- **Protected path:** `sdlc/config.py`, which the tier already covered (tier 2). `sdlc/gate.py` and `hooks/**` were named at triage and turned out to need no change.
- **Not touched, though the issue listed it:** `skills/init/SKILL.md`. Init asks nothing new and leaves the key out.
- **Design review:** 7 findings (3 majors, 4 nits). All were fixed and none declined.
- **Declined in code review:**
  - "A non-text entry in a path list turns the edit gate off." It was there before this ticket. Filed as #89.
  - "A `worktrees.setup` written as one command is split into characters." It was there before this ticket. Filed as #89.
  - "The session-start line is dropped when a ticket has two folders." R11 names the four cases that get the line, and this isn't one. With two folders the project's state can't be read at all, the summary says so, and the line returns once that is fixed.
  - "A blocked edit's reason is preceded by the ignored-keys notice every time." R6 has the notice once in a process, and each gate hook is a new process. The design leaves `sdlc/gate.py` and the hook scripts untouched.
  - "`sdlc_version: ''` is refused, though empty means none." Empty means no value, as for `architecture`, where `''` is refused too (`_inside_repo` in `sdlc/config.py`).
- **Declined in the re-review:**
  - "One very long whole number as a value still ends in Python's own error." That is `yamlish._scalar`, which was there before this ticket and is a protected path the design doesn't list. Added to #89.
  - "The refusal of a number over nine digits doesn't say why, and echoes the whole value." The design gives the message's text, and such a value is no real version.
  - "R8 doesn't state the nine-digit bound." The design's Form line states it, and R8 refuses whatever isn't that form.
  - "Deleting only the `#` from the template's example leaves a space, which the reader refuses." The refusal names the line and says it is indented. The design gives the example line as it is.
- No bypasses, and the design was accepted by the author, twice: first as drafted, then with R12 changed.

## Evidence

On `a879cc8`, the last commit that changes code or tests:

```text
$ prek run --all-files --hook-stage pre-commit
(no output; exit 0)

$ prek run --all-files --hook-stage pre-push
sdlc pre-push............................................................Passed
uv run ruff check........................................................Passed
uv run ruff format --check...............................................Passed
uv run pytest -q.........................................................Passed

$ uv run pytest -q
1201 passed, 3 skipped in 59.81s
```

Reviews on the diff: `/code-review high`, with 7 findings (2 fixed, 5 declined). One re-review of the fixes found 5 (1 fixed, 4 declined) and no blocker. `/security-review` found nothing.
