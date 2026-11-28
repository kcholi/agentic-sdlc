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


HITS = (
    '[{"number": 42, "title": "Triage: file an issue without starting it", "body": "b", "state": "OPEN",'
    ' "labels": [{"name": "tier:2"}]},'
    ' {"number": 12, "title": "Capture an idea", "body": "", "state": "OPEN", "labels": []}]'
)


def run_sdlc(*args: str, cwd: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable, str(SDLC), *args], cwd=cwd, capture_output=True, text=True)


def test_searching_lists_the_open_issues_that_match(gh, tmp_path: Path, monkeypatch):
    monkeypatch.setenv("FAKE_GH_SEARCH", HITS)
    hits = tracker.get(cfg(), tmp_path).search_issues("triage file")
    assert gh()[0] == [
        "issue", "list", "--state", "open", "--search", "triage file",
        "--json", "number,title,body,state,labels", "--limit", "10",
    ]  # fmt: skip
    assert [(hit.id, hit.title) for hit in hits] == [
        ("42", "Triage: file an issue without starting it"),
        ("12", "Capture an idea"),
    ]
    assert hits[0].labels == ["tier:2"]


@pytest.mark.parametrize("reply", ["not json", "{}", "null", '[{"title": "no number"}]', "[1]"])
def test_an_unreadable_search_reply_is_a_tracker_error(gh, tmp_path, monkeypatch, reply):
    monkeypatch.setenv("FAKE_GH_SEARCH", reply)
    with pytest.raises(tracker.TrackerError, match="`gh issue list`.*can't be read"):
        tracker.get(cfg(), tmp_path).search_issues("triage")


def test_a_failing_search_is_an_error_with_its_message(gh, tmp_path: Path, monkeypatch):
    monkeypatch.setenv("FAKE_GH_FAIL", "1")
    with pytest.raises(tracker.TrackerError, match="could not reach github.com"):
        tracker.get(cfg(), tmp_path).search_issues("triage")


def test_issue_search_prints_each_hit(gh, repo: Path, monkeypatch):
    monkeypatch.setenv("FAKE_GH_SEARCH", HITS)
    ran = run_sdlc("issue", "search", "triage", "file", cwd=repo)
    assert ran.returncode == 0, ran.stderr
    assert ran.stdout.splitlines() == ["#42 Triage: file an issue without starting it", "#12 Capture an idea"]
    assert gh()[0][gh()[0].index("--search") + 1] == "triage file"


def test_issue_search_with_no_hit_says_so(gh, repo: Path):
    ran = run_sdlc("issue", "search", "nothing", "like", "it", cwd=repo)
    assert ran.returncode == 0, ran.stderr
    assert ran.stdout.strip() == "no open issue matches"


def test_issue_search_needs_words(gh, repo: Path):
    ran = run_sdlc("issue", "search", cwd=repo)
    assert ran.returncode == 1
    assert "give the words to search the open issues for" in ran.stderr
    assert gh() == []


def checkout(repo: Path) -> tuple[str, ...]:
    return (
        git(repo, "branch", "--show-current"),
        git(repo, "rev-parse", "HEAD"),
        git(repo, "status", "--porcelain", "--untracked-files=all"),
        git(repo, "worktree", "list", "--porcelain"),
    )


@pytest.mark.parametrize("branch", ["main", "51-other-work"])
def test_the_issue_commands_leave_the_checkout_alone(gh, repo: Path, monkeypatch, branch):
    monkeypatch.setenv("FAKE_GH_SEARCH", HITS)
    if branch != "main":
        git(repo, "switch", "-q", "-c", branch)
    (repo / "README.md").write_text("changed\n")
    (repo / "new.txt").write_text("untracked\n")
    git(repo, "add", "new.txt")
    (repo / "other.txt").write_text("untracked too\n")
    before = checkout(repo)
    for args in (
        ("issue", "create", "--title", "An idea", "--body", "Four parts."),
        ("issue", "view", "34"),
        ("issue", "search", "an", "idea"),
    ):
        ran = run_sdlc(*args, cwd=repo)
        assert ran.returncode == 0, (args, ran.stderr)
        assert checkout(repo) == before, args


@pytest.mark.parametrize("ids", [(), ("34", "35")])
def test_issue_view_takes_one_id(gh, repo: Path, ids):
    ran = run_sdlc("issue", "view", *ids, cwd=repo)
    assert ran.returncode == 1
    assert "`issue view` takes one issue id" in ran.stderr
    one = run_sdlc("issue", "view", "34", cwd=repo)
    assert one.returncode == 0, one.stderr
    assert "title: Build mode" in one.stdout


def test_issue_create_needs_a_title(gh, repo: Path):
    ran = run_sdlc("issue", "create", "--body", "Four parts.", cwd=repo)
    assert ran.returncode == 1
    assert "`issue create` needs `--title`" in ran.stderr
    assert gh() == []


def test_a_search_hit_without_a_text_title_is_a_tracker_error(gh, tmp_path, monkeypatch):
    monkeypatch.setenv("FAKE_GH_SEARCH", '[{"number": 42, "title": null, "state": "OPEN", "labels": []}]')
    with pytest.raises(tracker.TrackerError, match="title"):
        tracker.get(cfg(), tmp_path).search_issues("triage")


def test_find_issue_tells_a_missing_issue_from_a_failure(gh, tmp_path: Path, monkeypatch):
    remote = tracker.get(cfg(), tmp_path)
    found = remote.find_issue("34")
    assert found is not None and found.id == "34"
    monkeypatch.setenv("FAKE_GH_ISSUE_MISSING", "1")
    assert remote.find_issue("34") is None
    monkeypatch.delenv("FAKE_GH_ISSUE_MISSING")
    monkeypatch.setenv("FAKE_GH_FAIL", "1")
    with pytest.raises(tracker.TrackerError, match="could not reach"):
        remote.find_issue("34")


def test_find_issue_reads_an_older_gh_s_missing_issue_wording(gh, tmp_path: Path, monkeypatch):
    monkeypatch.setenv("FAKE_GH_ISSUE_MISSING", "old")
    assert tracker.get(cfg(), tmp_path).find_issue("34") is None
