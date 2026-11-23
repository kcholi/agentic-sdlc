from pathlib import Path

import pytest

from sdlc import status


def test_new_status_starts_at_triage(tmp_path: Path):
    data = status.new(issue="34", slug="build-mode", tier=2, reasons=["new behaviour"])
    assert data["issue"] == "34"
    assert data["stage"] == "triage"
    assert data["accepted"] == {}
    assert data["bypasses"] == []
    assert data["reviewed_patch"] is None
    assert data["brief_url"] is None


def test_save_then_load_round_trips(tmp_path: Path):
    data = status.new(issue="34", slug="build-mode", tier=2, reasons=["new behaviour"])
    status.save(tmp_path, data)
    assert (tmp_path / "status.yaml").exists()
    assert status.load(tmp_path) == data


def test_a_numeric_issue_is_kept_as_text(tmp_path: Path):
    status.save(tmp_path, status.new(issue="34", slug="x", tier=1, reasons=[]))
    assert status.load(tmp_path)["issue"] == "34"


def test_a_jira_style_issue_round_trips(tmp_path: Path):
    status.save(tmp_path, status.new(issue="PROJ-123", slug="x", tier=1, reasons=[]))
    assert status.load(tmp_path)["issue"] == "PROJ-123"


@pytest.mark.parametrize("tier", [-1, 3, 4, "2", None])
def test_a_tier_outside_zero_to_two_is_refused(tier):
    with pytest.raises(status.StatusError, match="tier"):
        status.new(issue="34", slug="x", tier=tier, reasons=[])


def test_set_stage_moves_the_stage(tmp_path: Path):
    data = status.new(issue="34", slug="x", tier=2, reasons=[])
    status.set_stage(data, "design")
    assert data["stage"] == "design"


def test_an_unknown_stage_is_refused():
    data = status.new(issue="34", slug="x", tier=2, reasons=[])
    with pytest.raises(status.StatusError, match="stage"):
        status.set_stage(data, "shipping")


def test_load_refuses_a_file_with_an_unknown_stage(tmp_path: Path):
    (tmp_path / "status.yaml").write_text("issue: 34\nslug: x\ntier: 2\nstage: shipping\n")
    with pytest.raises(status.StatusError, match="stage"):
        status.load(tmp_path)


def test_load_refuses_a_file_outside_the_simple_form(tmp_path: Path):
    (tmp_path / "status.yaml").write_text("issue: 34\nstage: |\n  plan\n")
    with pytest.raises(status.StatusError):
        status.load(tmp_path)


def test_load_refuses_a_missing_file(tmp_path: Path):
    with pytest.raises(status.StatusError, match="no status.yaml"):
        status.load(tmp_path)


def test_an_acceptance_records_the_content_hash_and_the_date(tmp_path: Path):
    (tmp_path / "spec.md").write_text("# Spec\n\nR1. It works.\n")
    data = status.new(issue="34", slug="x", tier=2, reasons=[])
    status.record_acceptance(data, tmp_path, "spec", date="2026-11-16")
    entry = data["accepted"]["spec"]
    assert entry["date"] == "2026-11-16"
    assert entry["hash"] == status.content_hash(tmp_path / "spec.md")
    assert len(entry["hash"]) == 16


def test_an_acceptance_of_an_unknown_artifact_is_refused(tmp_path: Path):
    data = status.new(issue="34", slug="x", tier=2, reasons=[])
    with pytest.raises(status.StatusError, match="artifact"):
        status.record_acceptance(data, tmp_path, "summary", date="2026-11-16")


def test_an_acceptance_of_a_missing_file_is_refused(tmp_path: Path):
    data = status.new(issue="34", slug="x", tier=2, reasons=[])
    with pytest.raises(status.StatusError, match="spec.md"):
        status.record_acceptance(data, tmp_path, "spec", date="2026-11-16")


def test_the_hash_ignores_how_lines_end(tmp_path: Path):
    (tmp_path / "a.md").write_bytes(b"one\ntwo\n")
    (tmp_path / "b.md").write_bytes(b"one\r\ntwo\r\n")
    assert status.content_hash(tmp_path / "a.md") == status.content_hash(tmp_path / "b.md")


def test_an_edit_after_acceptance_is_a_mismatch(tmp_path: Path):
    (tmp_path / "spec.md").write_text("first\n")
    data = status.new(issue="34", slug="x", tier=2, reasons=[])
    status.record_acceptance(data, tmp_path, "spec", date="2026-11-16")
    assert status.mismatches(data, tmp_path) == []
    (tmp_path / "spec.md").write_text("second\n")
    assert status.mismatches(data, tmp_path) == ["spec"]


def test_a_deleted_accepted_artifact_is_a_mismatch(tmp_path: Path):
    (tmp_path / "spec.md").write_text("first\n")
    data = status.new(issue="34", slug="x", tier=2, reasons=[])
    status.record_acceptance(data, tmp_path, "spec", date="2026-11-16")
    (tmp_path / "spec.md").unlink()
    assert status.mismatches(data, tmp_path) == ["spec"]


def test_a_bypass_is_appended_with_its_reason():
    data = status.new(issue="34", slug="x", tier=2, reasons=[])
    status.record_bypass(data, reason="hotfix", date="2026-11-17")
    status.record_bypass(data, reason="again", date="2026-11-18")
    assert data["bypasses"] == [
        {"date": "2026-11-17", "stage": "triage", "reason": "hotfix"},
        {"date": "2026-11-18", "stage": "triage", "reason": "again"},
    ]


def test_a_bypass_with_no_reason_is_refused():
    data = status.new(issue="34", slug="x", tier=2, reasons=[])
    with pytest.raises(status.StatusError, match="reason"):
        status.record_bypass(data, reason="  ", date="2026-11-17")


def test_a_batch_phase_is_recorded_with_the_tests_that_failed():
    data = status.new(issue="34", slug="x", tier=2, reasons=[])
    status.set_batch(data, batch=2, phase="red", failed=["tests/test_a.py::test_x"])
    assert data["build"] == {"batch": 2, "phase": "red", "failed": ["tests/test_a.py::test_x"]}
    status.set_batch(data, batch=2, phase="green")
    assert data["build"] == {"batch": 2, "phase": "green", "failed": []}


def test_an_unknown_batch_phase_is_refused():
    data = status.new(issue="34", slug="x", tier=2, reasons=[])
    with pytest.raises(status.StatusError, match="phase"):
        status.set_batch(data, batch=1, phase="amber")


def test_plan_is_accepted_only_once_recorded(tmp_path: Path):
    (tmp_path / "plan.md").write_text("plan\n")
    data = status.new(issue="34", slug="x", tier=1, reasons=[])
    assert not status.is_accepted(data, "plan")
    status.record_acceptance(data, tmp_path, "plan", date="2026-11-16")
    assert status.is_accepted(data, "plan")


# Issue #40: one document, stages triage, design, build, review, done, tiers 0 to 2.


def test_stages_and_artifacts():
    assert status.STAGES == ("triage", "design", "build", "review", "done")
    assert status.ARTIFACTS == ("design",)


def test_new_status_has_no_grill_key():
    assert "grill" not in status.new(issue="34", slug="x", tier=2, reasons=[])


@pytest.mark.parametrize("stage", ["intent", "spec", "grill-spec", "plan", "grill-plan"])
def test_legacy_tier_and_stage_load_as_new(tmp_path: Path, stage):
    (tmp_path / "status.yaml").write_text(f"issue: 34\nslug: x\ntier: 3\nstage: {stage}\n")
    data = status.load(tmp_path)
    assert data["tier"] == 2
    assert data["stage"] == "design"
    status.save(tmp_path, data)
    text = (tmp_path / "status.yaml").read_text()
    assert "tier: 2" in text
    assert "stage: design" in text


def test_legacy_grill_key_is_ignored(tmp_path: Path):
    (tmp_path / "status.yaml").write_text(
        "issue: 34\nslug: x\ntier: 2\nstage: build\ngrill:\n  plan: {round: 3, open: 0, deferred: 0, not_run: []}\n"
    )
    data = status.load(tmp_path)
    assert "grill" not in data
    status.save(tmp_path, data)
    assert "grill" not in (tmp_path / "status.yaml").read_text()


def test_a_legacy_document_can_still_be_recorded(tmp_path: Path):
    (tmp_path / "plan.md").write_text("plan\n")
    data = status.new(issue="34", slug="x", tier=1, reasons=[])
    status.record_acceptance(data, tmp_path, "plan", date="2026-11-18")
    assert "plan" in data["accepted"]


def test_autopilot_and_scores_round_trip(tmp_path: Path):
    data = status.new(issue="34", slug="x", tier=1, reasons=[])
    assert data["autopilot"] is False
    assert data["scores"] is None
    data["autopilot"], data["scores"] = True, [1, 2, 0]
    status.save(tmp_path, data)
    loaded = status.load(tmp_path)
    assert loaded["autopilot"] is True
    assert loaded["scores"] == [1, 2, 0]
    (tmp_path / "status.yaml").write_text("issue: 34\ntier: 1\nstage: build\n")
    loaded = status.load(tmp_path)
    assert loaded["autopilot"] is False
    assert loaded["scores"] is None


@pytest.mark.parametrize("mode", ["yes", "1", '"true"', "[true]", "null"])
@pytest.mark.parametrize("scores", ["[3, 3]", "[4, 0, 0]", "[-1, 0, 0]", "[true, 0, 0]", '["1", 0, 0]', "high", "3"])
def test_malformed_autopilot_or_scores_load_as_unset(tmp_path: Path, mode, scores):
    (tmp_path / "status.yaml").write_text(f"issue: 34\ntier: 1\nstage: build\nautopilot: {mode}\nscores: {scores}\n")
    data = status.load(tmp_path)
    assert data["autopilot"] is False
    assert data["scores"] is None
