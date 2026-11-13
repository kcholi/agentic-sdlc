import json
import os
import stat
from pathlib import Path

import pytest

from sdlc import config, tracker

FAKE_GH = """#!/usr/bin/env python3
import json, os, sys
log = os.environ["FAKE_GH_LOG"]
with open(log, "a") as handle:
    handle.write(json.dumps(sys.argv[1:]) + "\\n")
args = sys.argv[1:]
if os.environ.get("FAKE_GH_FAIL"):
    sys.stderr.write("gh: could not reach github.com\\n")
    sys.exit(1)
if args[:2] == ["issue", "create"]:
    print("https://github.com/acme/app/issues/34")
elif args[:2] == ["issue", "view"]:
    print(json.dumps({
        "number": 34, "title": "Build mode", "body": "The phone shows steps.", "state": "OPEN",
        "labels": [{"name": "tier:1"}, {"name": "stage:triage"}, {"name": "bug"}],
    }))
elif args[:2] == ["pr", "create"]:
    print("https://github.com/acme/app/pull/40")
elif args[:2] == ["pr", "view"]:
    print(json.dumps({"number": 40, "state": os.environ.get("FAKE_PR_STATE", "OPEN"),
                      "isDraft": True, "url": "https://github.com/acme/app/pull/40"}))
"""


@pytest.fixture
def gh(tmp_path: Path, monkeypatch):
    bin_dir = tmp_path / "fake-bin"
    bin_dir.mkdir()
    script = bin_dir / "gh"
    script.write_text(FAKE_GH)
    script.chmod(script.stat().st_mode | stat.S_IEXEC)
    log = tmp_path / "gh.log"
    log.write_text("")
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.setenv("FAKE_GH_LOG", str(log))

    def calls() -> list[list[str]]:
        return [json.loads(line) for line in log.read_text().splitlines()]

    return calls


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


def test_ensuring_labels_creates_every_tier_and_stage(gh, tmp_path: Path):
    tracker.get(cfg(), tmp_path).ensure_labels()
    names = [call[2] for call in gh() if call[:2] == ["label", "create"]]
    assert names[:4] == ["tier:0", "tier:1", "tier:2", "tier:3"]
    assert "stage:grill-plan" in names
    assert "stage:done" in names
    assert all("--force" in call for call in gh())


def test_setting_tier_and_stage_replaces_the_old_labels_and_keeps_others(gh, tmp_path: Path):
    tracker.get(cfg(), tmp_path).set_labels("34", tier=2, stage="spec")
    edit = [call for call in gh() if call[:2] == ["issue", "edit"]][0]
    assert edit[edit.index("--add-label") + 1] == "tier:2,stage:spec"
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


@pytest.mark.parametrize(
    ("state", "merged"), [("OPEN", False), ("MERGED", True), ("CLOSED", False)]
)
def test_a_pr_is_merged_only_when_github_says_so(gh, tmp_path: Path, monkeypatch, state, merged):
    monkeypatch.setenv("FAKE_PR_STATE", state)
    assert tracker.get(cfg(), tmp_path).pr_merged("34-build-mode") is merged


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
