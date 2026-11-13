import pytest

from sdlc import config, tiers


def cfg(**over):
    out = config.load("/nonexistent")
    out.update(over)
    return out


BRICKS = dict(
    tier_rules=[
        {"paths": ["packages/**/schemas/**"], "min_tier": 3},
        {"needs_adr": True, "min_tier": 3},
    ],
    protected_paths=["config/parts.yaml"],
)


@pytest.mark.parametrize("rubric", [0, 1, 2, 3])
def test_a_schema_path_gives_tier_three_from_any_start(rubric):
    result = tiers.apply_rules(
        rubric, ["packages/engine/src/brickgen/schemas/part.py"], False, cfg(**BRICKS)
    )
    assert result.tier == 3
    named = any("packages/**/schemas/**" in reason for reason in result.raised_by)
    assert named is (rubric < 3)


@pytest.mark.parametrize(("rubric", "expected"), [(0, 2), (1, 2), (2, 2), (3, 3)])
def test_a_protected_path_gives_at_least_tier_two(rubric, expected):
    result = tiers.apply_rules(rubric, ["config/parts.yaml"], False, cfg(**BRICKS))
    assert result.tier == expected
    assert bool(result.raised_by) is (rubric < 2)


def test_needing_an_adr_gives_tier_three():
    result = tiers.apply_rules(1, [], True, cfg(**BRICKS))
    assert result.tier == 3
    assert any("ADR" in reason for reason in result.raised_by)


@pytest.mark.parametrize("rubric", [0, 1, 2, 3])
def test_no_matching_rule_leaves_the_rubrics_tier(rubric):
    result = tiers.apply_rules(rubric, ["packages/viewer/src/app.ts"], False, cfg(**BRICKS))
    assert result.tier == rubric
    assert result.raised_by == []


def test_a_rule_never_lowers_the_tier():
    rules = cfg(tier_rules=[{"paths": ["docs/**"], "min_tier": 1}])
    assert tiers.apply_rules(3, ["docs/a.md"], False, rules).tier == 3


def test_a_project_with_no_rules_keeps_the_rubric():
    assert tiers.apply_rules(2, ["anything"], True, cfg()).tier == 2


@pytest.mark.parametrize(
    "rule",
    [{"paths": ["a/**"]}, {"paths": ["a/**"], "min_tier": 4}, {"min_tier": 2}, "paths"],
)
def test_a_malformed_rule_is_refused(rule):
    with pytest.raises(tiers.TierError):
        tiers.apply_rules(1, ["a/b"], False, cfg(tier_rules=[rule]))


@pytest.mark.parametrize("rubric", [-1, 4, "2"])
def test_a_rubric_tier_outside_zero_to_three_is_refused(rubric):
    with pytest.raises(tiers.TierError):
        tiers.apply_rules(rubric, [], False, cfg())


@pytest.mark.parametrize(
    ("tier", "stages"),
    [
        (0, ["triage", "build", "review", "done"]),
        (1, ["triage", "plan", "build", "review", "done"]),
        (2, ["triage", "intent", "spec", "plan", "grill-plan", "build", "review", "done"]),
        (
            3,
            [
                "triage",
                "intent",
                "spec",
                "grill-spec",
                "plan",
                "grill-plan",
                "build",
                "review",
                "done",
            ],
        ),
    ],
)
def test_each_tier_has_its_stages(tier, stages):
    assert tiers.stages_for(tier) == stages


@pytest.mark.parametrize(
    ("tier", "stage", "following"),
    [
        (0, "triage", "build"),
        (1, "triage", "plan"),
        (1, "plan", "build"),
        (2, "spec", "plan"),
        (2, "plan", "grill-plan"),
        (3, "spec", "grill-spec"),
        (3, "grill-plan", "build"),
        (2, "review", "done"),
        (2, "done", None),
    ],
)
def test_the_next_stage_follows_the_tier(tier, stage, following):
    assert tiers.next_stage(tier, stage) == following


def test_a_stage_the_tier_skips_moves_on_to_the_next_one_it_has():
    assert tiers.next_stage(1, "intent") == "plan"
    assert tiers.next_stage(0, "spec") == "build"


@pytest.mark.parametrize(
    ("tier", "artifacts"),
    [(0, []), (1, ["plan"]), (2, ["intent", "spec", "plan"]), (3, ["intent", "spec", "plan"])],
)
def test_each_tier_has_its_mandatory_artifacts(tier, artifacts):
    assert tiers.artifacts_for(tier) == artifacts


def started(tier: int, stage: str, accepted=()):
    from sdlc import status

    data = status.new(issue="34", slug="x", tier=tier, reasons=["first"])
    status.set_stage(data, stage)
    for artifact in accepted:
        data["accepted"][artifact] = {"hash": "00", "date": "2026-11-16"}
    return data


def test_raising_a_tier_in_build_goes_back_to_the_first_missing_document():
    data = started(1, "build", accepted=["plan"])
    tiers.retier(data, 2, "it grew a new behaviour")
    assert data["tier"] == 2
    assert data["stage"] == "intent"
    assert data["tier_reasons"] == ["first", "re-triaged from T1 to T2: it grew a new behaviour"]


def test_raising_from_two_to_three_with_everything_accepted_grills_the_spec():
    data = started(2, "build", accepted=["intent", "spec", "plan"])
    tiers.retier(data, 3, "it touches a schema")
    assert data["stage"] == "build"


def test_raising_early_keeps_an_earlier_stage():
    data = started(2, "intent")
    tiers.retier(data, 3, "needs an ADR")
    assert data["stage"] == "intent"


def test_lowering_needs_the_authors_word():
    data = started(2, "spec", accepted=["intent"])
    with pytest.raises(tiers.TierError, match="lower"):
        tiers.retier(data, 1, "smaller than thought")
    tiers.retier(data, 1, "smaller than thought", lower=True)
    assert data["tier"] == 1
    assert data["stage"] == "plan"


def test_retier_to_the_same_tier_is_refused():
    with pytest.raises(tiers.TierError, match="already"):
        tiers.retier(started(2, "spec"), 2, "no change")


def test_retier_needs_a_reason():
    with pytest.raises(tiers.TierError, match="reason"):
        tiers.retier(started(1, "plan"), 2, " ")
