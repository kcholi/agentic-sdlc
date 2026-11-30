# Add a LICENSE and bring NOTICE up to date

Issue #69, tier 1.

## Why and what

The repo is about to go public, and without a license nobody else may use it. [#69](https://github.com/kcholi/agentic-sdlc/issues/69) asks for a `LICENSE` and a `NOTICE` that credits only what the plugin still contains. `NOTICE` still credits `skills/brainstorm` and `skills/grill`, which #40 removed.

What the repo holds now: `agents/reviewer.md` and the design review in `docs/design.md` (section "Design review") adapt the idea of a fresh-context reader from Google's Elephant-Goldfish Model, Apache-2.0. Nothing follows the Superpowers brainstorming text any more.

Non-goals: no change to code, skills or behaviour; no per-file license headers.

## Decisions

- D1. MIT over Apache-2.0 and GPL-3.0, because it is short, permissive and compatible with the one Apache-2.0 idea credited. Chosen by the author. Copyright line: `Copyright (c) 2026 Itamar Kcholi`.
- D2. Drop the Superpowers entry over re-aiming it at `skills/design`, because no file in the repo follows that project's text. Chosen by the author.

## Behaviour

- **R1.** `LICENSE` at the root holds the standard MIT text with `Copyright (c) 2026 Itamar Kcholi`.
- **R2.** `.claude-plugin/plugin.json` has `"license": "MIT"`.
- **R3.** `README.md` names the license and links `LICENSE`.
- **R4.** `NOTICE` has no entry for `skills/brainstorm` or Superpowers, and none for `skills/grill`. Its one entry credits the Elephant-Goldfish Model for the fresh-context reviewer idea, and points at `agents/reviewer.md` and `docs/design.md`, both of which exist.

## Plan

### Batch 1: license and notice

- **Mark:** none. The change is documents and plugin metadata only; there is no behaviour a test could fail on first. The checks (`ruff`, `pytest`) still run, and `plugin.json` must stay valid JSON.
- **Files:** `LICENSE`, `NOTICE`, `README.md`, `.claude-plugin/plugin.json`
- **Tests:** none new. R1 to R4 are checked by reading the diff; the existing test suite proves `plugin.json` still loads.

## Risk and revert

A license, once the repo is public, can't be taken back for copies already made. Reverting the commit only stops future grants.
