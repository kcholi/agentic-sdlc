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


@pytest.mark.parametrize("rubric", [0, 1, 2])
def test_rule_min_tier_three_raises_to_two(rubric):
    result = tiers.apply_rules(rubric, ["packages/engine/src/brickgen/schemas/part.py"], False, cfg(**BRICKS))
    assert result.tier == 2
    named = any("packages/**/schemas/**" in reason for reason in result.raised_by)
    assert named is (rubric < 2)


@pytest.mark.parametrize(("rubric", "expected"), [(0, 2), (1, 2), (2, 2)])
def test_a_protected_path_gives_at_least_tier_two(rubric, expected):
    result = tiers.apply_rules(rubric, ["config/parts.yaml"], False, cfg(**BRICKS))
    assert result.tier == expected
    assert bool(result.raised_by) is (rubric < 2)


def test_needing_an_adr_gives_tier_two():
    result = tiers.apply_rules(1, [], True, cfg(**BRICKS))
    assert result.tier == 2
    assert any("ADR" in reason for reason in result.raised_by)


@pytest.mark.parametrize("rubric", [0, 1, 2])
def test_no_matching_rule_leaves_the_rubrics_tier(rubric):
    result = tiers.apply_rules(rubric, ["packages/viewer/src/app.ts"], False, cfg(**BRICKS))
    assert result.tier == rubric
    assert result.raised_by == []


def test_a_rule_never_lowers_the_tier():
    rules = cfg(tier_rules=[{"paths": ["docs/**"], "min_tier": 1}])
    assert tiers.apply_rules(2, ["docs/a.md"], False, rules).tier == 2


def test_a_project_with_no_rules_keeps_the_rubric():
    assert tiers.apply_rules(2, ["anything"], True, cfg()).tier == 2


@pytest.mark.parametrize(
    "rule",
    [{"paths": ["a/**"]}, {"paths": ["a/**"], "min_tier": 4}, {"min_tier": 2}, "paths"],
)
def test_a_malformed_rule_is_refused(rule):
    with pytest.raises(tiers.TierError):
        tiers.apply_rules(1, ["a/b"], False, cfg(tier_rules=[rule]))


@pytest.mark.parametrize("rubric", [-1, 3, 4, "2"])
def test_tier_three_is_refused(rubric):
    with pytest.raises(tiers.TierError):
        tiers.apply_rules(rubric, [], False, cfg())


@pytest.mark.parametrize(
    ("tier", "stages"),
    [
        (0, ["triage", "build", "review", "done"]),
        (1, ["triage", "design", "build", "review", "done"]),
        (2, ["triage", "design", "build", "review", "done"]),
    ],
)
def test_stages_per_tier(tier, stages):
    assert tiers.stages_for(tier) == stages


@pytest.mark.parametrize(
    ("tier", "stage", "following"),
    [
        (0, "triage", "build"),
        (1, "triage", "design"),
        (1, "design", "build"),
        (2, "design", "build"),
        (2, "review", "done"),
        (2, "done", None),
    ],
)
def test_the_next_stage_follows_the_tier(tier, stage, following):
    assert tiers.next_stage(tier, stage) == following


def test_a_stage_the_tier_skips_moves_on_to_the_next_one_it_has():
    assert tiers.next_stage(0, "design") == "build"


@pytest.mark.parametrize(("tier", "artifacts"), [(0, []), (1, ["design"]), (2, ["design"])])
def test_each_tier_has_its_mandatory_artifacts(tier, artifacts):
    assert tiers.artifacts_for(tier) == artifacts


def started(tier: int, stage: str, accepted=()):
    from sdlc import status

    data = status.new(issue="34", slug="x", tier=tier, reasons=["first"])
    status.set_stage(data, stage)
    for artifact in accepted:
        data["accepted"][artifact] = {"hash": "00", "date": "2026-11-16"}
    return data


def test_raising_a_tier_zero_ticket_in_build_goes_back_to_design():
    data = started(0, "build")
    tiers.retier(data, 1, "it grew a new behaviour")
    assert data["tier"] == 1
    assert data["stage"] == "design"
    assert data["tier_reasons"] == ["first", "re-triaged from T0 to T1: it grew a new behaviour"]


def test_raising_with_the_design_accepted_stays_in_build():
    data = started(1, "build", accepted=["design"])
    tiers.retier(data, 2, "it touches a format")
    assert data["stage"] == "build"


@pytest.mark.parametrize(("tier", "to", "lower"), [(1, 2, False), (2, 1, True)])
def test_retier_keeps_legacy_ticket_at_build(tier, to, lower):
    data = started(tier, "build", accepted=["plan"])
    tiers.retier(data, to, "changed", lower=lower)
    assert data["stage"] == "build"


def test_raising_early_keeps_an_earlier_stage():
    data = started(1, "design")
    tiers.retier(data, 2, "bigger")
    assert data["stage"] == "design"


def test_lowering_needs_the_authors_word():
    data = started(2, "design")
    with pytest.raises(tiers.TierError, match="lower"):
        tiers.retier(data, 1, "smaller than thought")
    tiers.retier(data, 1, "smaller than thought", lower=True)
    assert data["tier"] == 1
    assert data["stage"] == "design"


def test_retier_to_tier_three_is_refused():
    with pytest.raises(tiers.TierError):
        tiers.retier(started(2, "design"), 3, "huge")


def test_retier_to_the_same_tier_is_refused():
    with pytest.raises(tiers.TierError, match="already"):
        tiers.retier(started(2, "design"), 2, "no change")


def test_retier_needs_a_reason():
    with pytest.raises(tiers.TierError, match="reason"):
        tiers.retier(started(1, "design"), 2, " ")


@pytest.mark.parametrize(
    ("tier", "accepted", "owed"),
    [(0, [], []), (1, [], ["design"]), (2, ["design"], []), (2, ["plan"], [])],
)
def test_what_a_ticket_owes(tier, accepted, owed):
    assert tiers.owed(started(tier, "build", accepted=accepted), tier) == owed
