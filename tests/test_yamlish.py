import pytest

from sdlc import yamlish

DESIGN_STATUS = """\
issue: 34
slug: build-mode
tier: 2
tier_reasons: [new behaviour, one package]
stage: plan          # triage, intent, spec, grill-spec, plan, grill-plan, build, review, done
accepted:
  intent: {hash: 3f9a1c0e, date: 2026-11-15}   # the artifact's content hash, not a commit
  spec:   {hash: b72d4e61, date: 2026-11-16}
grill:
  spec: {round: 2, open: 0, deferred: 1, not_run: []}   # open counts blockers and majors
build: {batch: 2, phase: red}   # red, green or done, per batch
bypasses: []         # each: {date, stage, reason}
reviewed_patch: null # the patch id of the diff the review covered (milestone 3)
brief_url: null      # set by pr-brief (milestone 3)
"""

DESIGN_CONFIG = """\
tracker: github                  # the only one built
ticket_pattern: '\\d+'            # the id at the start of a branch and folder name
features_dir: docs/features
open_paths: [docs/**]
protected_paths: []
test_globs: ["**/tests/**"]
gates:
  - pnpm lint
  - pnpm schemas:check
tier_rules:
  - {paths: ["packages/**/schemas/**"], min_tier: 3}
  - {needs_adr: true, min_tier: 3}
worktrees:
  mode: when-busy
  dir: ../{repo}-worktrees
  setup:
    - cp {main}/.env .env
    - pnpm install
mutation:
  ci_only: true
  tools: []
models: {}
"""


def test_the_designs_status_example_parses():
    data = yamlish.loads(DESIGN_STATUS)
    assert data["issue"] == 34
    assert data["tier_reasons"] == ["new behaviour", "one package"]
    assert data["stage"] == "plan"
    assert data["accepted"]["spec"] == {"hash": "b72d4e61", "date": "2026-11-16"}
    assert data["grill"]["spec"] == {"round": 2, "open": 0, "deferred": 1, "not_run": []}
    assert data["build"] == {"batch": 2, "phase": "red"}
    assert data["bypasses"] == []
    assert data["reviewed_patch"] is None


def test_the_designs_config_example_parses():
    data = yamlish.loads(DESIGN_CONFIG)
    assert data["ticket_pattern"] == r"\d+"
    assert data["open_paths"] == ["docs/**"]
    assert data["gates"] == ["pnpm lint", "pnpm schemas:check"]
    assert data["tier_rules"] == [
        {"paths": ["packages/**/schemas/**"], "min_tier": 3},
        {"needs_adr": True, "min_tier": 3},
    ]
    assert data["worktrees"] == {
        "mode": "when-busy",
        "dir": "../{repo}-worktrees",
        "setup": ["cp {main}/.env .env", "pnpm install"],
    }
    assert data["mutation"] == {"ci_only": True, "tools": []}
    assert data["models"] == {}


@pytest.mark.parametrize(
    "value",
    [
        {"issue": 34, "slug": "build-mode", "none": None, "flag": True},
        {"reasons": ["new behaviour", "one package"], "empty": [], "map": {}},
        {"accepted": {"intent": {"hash": "00ab", "date": "2026-11-15"}}},
        {"bypasses": [{"date": "2026-11-15", "stage": "plan", "reason": "hotfix: prod, now"}]},
        {"awkward": ["a, b", "x: y", "# not a comment", "007", "true", "", " padded "]},
        {"id": "PROJ-123", "quote": 'say "hi"', "back": "a\\b"},
        {"build": {"batch": 2, "phase": "red", "failed": ["tests/test_a.py::test_x"]}},
    ],
)
def test_dump_then_load_round_trips(value):
    assert yamlish.loads(yamlish.dumps(value)) == value


def test_dump_is_stable():
    data = yamlish.loads(DESIGN_STATUS)
    once = yamlish.dumps(data)
    assert yamlish.dumps(yamlish.loads(once)) == once


@pytest.mark.parametrize(
    "text",
    [
        "key: |\n  block scalar\n",
        "key: >\n  folded\n",
        "key: &anchor value\n",
        "key: *alias\n",
        "\tkey: tab indent\n",
        "key: [unclosed\n",
        "key: {a: 1\n",
        "just a line with no colon\n",
        "a: 1\na: 2\n",
        "a:\n  b: 1\n c: 2\n",
    ],
)
def test_text_outside_the_simple_form_is_refused(text):
    with pytest.raises(yamlish.YamlishError):
        yamlish.loads(text)


def test_a_refusal_names_the_line():
    with pytest.raises(yamlish.YamlishError, match="line 2"):
        yamlish.loads("ok: 1\nkey: |\n  text\n")
