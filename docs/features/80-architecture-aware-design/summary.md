# Summary: Check designs against a project's recorded architecture

Issue #80. As of 2026-11-30.

## What was built

- **Batch 1, the setting and the version:** `.claude/sdlc.yaml` takes an optional `architecture:` path. `sdlc/config.py` refuses anything that isn't an unpadded, relative path inside the repo. The settings template has the key, empty, with a comment. The plugin goes to 0.7.0, so the hook config and the CI ticket check pin `v0.7.0`.
- **Batch 2, the skills, the reviewer and the docs:**
  - The design skill reads the architecture document. A tier 2 design says where the change lands, and only at tier 2 does the reviewer's brief get a `The architecture:` line.
  - The reviewer checks components, calls between them and open-closed against that document. An abstraction with one user stands only when it encapsulates a volatility the document names.
  - Triage scores a new component, or a new kind of call between components, as 3 for newness.
  - Init offers the setting when it finds a document.
  - `docs/design.md` records all of this and credits IDesign.
- **Code review fixes (two commits):**
  - The reviewer makes no architecture check without the brief's line.
  - A tier that rises to 2 in autopilot owes the tier 2 sections and a second review, and the author accepts.
  - Init's refresh text and the docs say to rewrite an existing CI ticket check before the key is set.
  - The path check covers drives, backslashes, `~/` and padding.
  - Shape tests pin each new rule.

## What changed from the design

- R3: the check also refuses a drive (`C:/`), a backslash, a leading `~/` and padded text. These name no path inside the repo. Names that only look like one, such as `a:b.md` and `~arch.md`, are still read.
- R9: the newness rule applies when the settings name an architecture document that can be read. This matches R9's rule of scoring without a missing document, and the design skill's autopilot re-score can use it too.
- The design skill's autopilot hand-over: a tier that rises to 2 owes the tier 2 sections, the Where it lands note and a second review, which replaces the `## Review` section. The design didn't cover this case.

## Flags

- **Breaking change:** a new settings key. A project that sets `architecture:` can't be read by sdlc older than 0.7.0. That includes its own git hooks and CI ticket check while they pin an older `rev`. After the merge, push the tag `v0.7.0`.
- **Protected path:** `sdlc/config.py`, which the tier already covered (tier 2).
- **Declined in code review:**
  - "`config.load` should tolerate unknown keys rather than bumping the version." This changes how the plugin is released and versioned, which [docs/design.md](../../design.md) (Releases) decides and #80 doesn't touch. It is worth its own issue.
  - "Resolve the path against the repo root instead of listing bad spellings." The design kept `config.load` from depending on the files in the checkout, because every hook loads it. The check catches typos, not attacks: the path comes from the repo's own committed settings and is read only by the agent.
- **Design review:** 6 findings (1 blocker, 2 majors, 3 nits). All were fixed and none declined.
- No bypasses, and the design was accepted by the author.

## Evidence

On the final commit:

```text
sdlc pre-push............................................................Passed
uv run ruff check........................................................Passed
uv run ruff format --check...............................................Passed
uv run pytest -q.........................................................Passed
1147 passed, 3 skipped in 56.78s
```

Reviews on the diff: `/code-review high`, with 8 findings (7 fixed, 1 declined). One re-review of the fixes found 10 (8 fixed, 1 declined, and 1 settled by another fix). `/security-review` found nothing.
