import subprocess
import sys
from pathlib import Path

import pytest

from sdlc import config, tracker
from tests.conftest import git

ROOT = Path(__file__).resolve().parent.parent
SDLC = ROOT / "bin" / "sdlc"


def cfg(**over):
    out = config.load("/nonexistent")
    out.update(over)
    return out


def test_only_github_is_built(tmp_path: Path):
    with pytest.raises(tracker.TrackerError, match="jira"):
        tracker.get(cfg(tracker="jira"), tmp_path)


def test_creating_an_issue_returns_its_id(gh, tmp_path: Path):
    issue = tracker.get(cfg(), tmp_path).create_issue("Build mode", "The phone shows steps.")
    assert issue == "34"
    assert gh()[0][:2] == ["issue", "create"]
    assert "Build mode" in gh()[0]


def test_reading_an_issue_gives_title_body_state_and_labels(gh, tmp_path: Path):
    issue = tracker.get(cfg(), tmp_path).get_issue("34")
    assert issue.title == "Build mode"
    assert issue.body == "The phone shows steps."
    assert issue.state == "OPEN"
    assert issue.labels == ["tier:1", "stage:triage", "bug"]


def test_labels_are_tiers_zero_to_two_and_new_stages(gh, tmp_path: Path):
    tracker.get(cfg(), tmp_path).ensure_labels()
    names = [call[2] for call in gh() if call[:2] == ["label", "create"]]
    assert names == [
        "tier:0", "tier:1", "tier:2",
        "stage:triage", "stage:design", "stage:build", "stage:review", "stage:done",
    ]  # fmt: skip
    assert all("--force" in call for call in gh())


def test_setting_tier_and_stage_replaces_the_old_labels_and_keeps_others(gh, tmp_path: Path):
    tracker.get(cfg(), tmp_path).set_labels("34", tier=2, stage="design")
    edit = [call for call in gh() if call[:2] == ["issue", "edit"]][0]
    assert edit[edit.index("--add-label") + 1] == "tier:2,stage:design"
    assert edit[edit.index("--remove-label") + 1] == "tier:1,stage:triage"
    assert "bug" not in " ".join(edit)


def test_setting_the_same_labels_changes_nothing(gh, tmp_path: Path):
    tracker.get(cfg(), tmp_path).set_labels("34", tier=1, stage="triage")
    assert [call for call in gh() if call[:2] == ["issue", "edit"]] == []


def test_a_draft_pr_links_the_issue(gh, tmp_path: Path):
    url = tracker.get(cfg(), tmp_path).create_draft_pr(
        branch="34-build-mode", base="main", title="Build mode", issue="34"
    )
    assert url == "https://github.com/acme/app/pull/40"
    call = gh()[0]
    assert "--draft" in call
    assert "Closes #34" in call[call.index("--body") + 1]


@pytest.mark.parametrize(("state", "merged"), [("OPEN", False), ("MERGED", True), ("CLOSED", False)])
def test_a_pr_is_merged_only_when_github_says_so(gh, tmp_path: Path, monkeypatch, state, merged):
    monkeypatch.setenv("FAKE_PR_STATE", state)
    assert tracker.get(cfg(), tmp_path).pr_merged("34-build-mode") is merged


def test_pr_names_the_branch_plainly_when_a_tag_shares_its_name(gh, repo: Path):
    git(repo, "switch", "-q", "-c", "34-build-mode")
    git(repo, "tag", "34-build-mode")
    ran = subprocess.run(
        [sys.executable, str(SDLC), "pr", "--title", "Build mode", "--issue", "34"],
        cwd=repo,
        capture_output=True,
        text=True,
    )
    assert ran.returncode == 0, ran.stderr
    call = gh()[0]
    assert call[call.index("--head") + 1] == "34-build-mode"


def test_marking_a_pr_ready(gh, tmp_path: Path):
    tracker.get(cfg(), tmp_path).mark_ready("34-build-mode")
    assert gh()[0][:3] == ["pr", "ready", "34-build-mode"]


def test_a_failing_gh_is_an_error_with_its_message(gh, tmp_path: Path, monkeypatch):
    monkeypatch.setenv("FAKE_GH_FAIL", "1")
    with pytest.raises(tracker.TrackerError, match="could not reach github.com"):
        tracker.get(cfg(), tmp_path).get_issue("34")


def test_a_missing_gh_is_an_error_that_says_so(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("PATH", str(tmp_path))
    with pytest.raises(tracker.TrackerError, match="gh"):
        tracker.get(cfg(), tmp_path).get_issue("34")


def test_no_other_module_calls_gh():
    root = Path(__file__).resolve().parent.parent / "sdlc"
    for path in root.glob("*.py"):
        if path.name != "tracker.py":
            assert '"gh"' not in path.read_text(), path.name


@pytest.mark.parametrize(
    ("reply", "mentions"),
    [
        ("not json", None),
        ("{}", None),
        ('{"number":34,"title":"t","labels":[]}', "state"),
        ('{"number":34,"title":"t","state":null,"labels":[]}', "state"),
        ("null", None),
        ("[]", None),
    ],
)
def test_an_unreadable_issue_reply_is_a_tracker_error(gh, tmp_path, monkeypatch, reply, mentions):
    monkeypatch.setenv("FAKE_GH_ISSUE_RAW", reply)
    with pytest.raises(tracker.TrackerError, match="can't be read") as caught:
        tracker.get(cfg(), tmp_path).get_issue("34")
    if mentions:
        assert mentions in str(caught.value)


def test_setting_labels_creates_missing_ones_and_retries_once(gh, tmp_path: Path, monkeypatch):
    monkeypatch.setenv("FAKE_GH_MISSING_LABELS", "1")
    tracker.get(cfg(), tmp_path).set_labels("34", tier=2, stage="design")
    kinds = [call[:2] for call in gh()]
    edits = [n for n, kind in enumerate(kinds) if kind == ["issue", "edit"]]
    creates = [n for n, kind in enumerate(kinds) if kind == ["label", "create"]]
    assert len(edits) == 2
    assert edits[0] < creates[0] and creates[-1] < edits[1]
    assert "stage:design" in [call[2] for call in gh() if call[:2] == ["label", "create"]]


def test_a_label_edit_that_fails_for_another_reason_is_not_retried(gh, tmp_path: Path, monkeypatch):
    monkeypatch.setenv("FAKE_GH_EDIT_ERROR", "HTTP 403: Resource not accessible by integration")
    with pytest.raises(tracker.TrackerError, match="403"):
        tracker.get(cfg(), tmp_path).set_labels("34", tier=2, stage="design")
    assert not [call for call in gh() if call[:2] == ["label", "create"]]
