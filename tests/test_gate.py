from pathlib import Path

import pytest

from sdlc import bypass, gate, paths, status
from tests.conftest import git

BEFORE_BUILD = ["triage", "design"]
FROM_BUILD = ["build", "review", "done"]


def put(folder: Path, tier: int, stage: str) -> None:
    data = status.new(issue="34", slug="build-mode", tier=tier, reasons=[])
    status.set_stage(data, stage)
    status.save(folder, data)


@pytest.mark.parametrize(
    ("path", "pattern", "expected"),
    [
        ("docs/a.md", "docs/**", True),
        ("docs/deep/er/a.md", "docs/**", True),
        ("docsx/a.md", "docs/**", False),
        ("src/a.py", "docs/**", False),
        ("packages/engine/tests/test_a.py", "**/tests/**", True),
        ("tests/test_a.py", "**/tests/**", True),
        ("packages/engine/src/schemas/part.py", "packages/**/schemas/**", True),
        ("packages/schemas/part.json", "packages/**/schemas/**", True),
        ("README.md", "*.md", True),
        ("docs/README.md", "*.md", False),
        ("a.py", "?.py", True),
        ("a+b.py", "a+b.py", True),
    ],
)
def test_globs_match_whole_paths(path, pattern, expected):
    assert paths.matches(path, pattern) is expected


@pytest.mark.parametrize("tier", [1, 2])
@pytest.mark.parametrize("stage", BEFORE_BUILD)
def test_a_source_edit_is_blocked_before_build(feature: Path, tier, stage):
    repo = feature.parents[2]
    put(feature, tier, stage)
    decision = gate.decide(repo, repo / "src" / "app.py", session_id="s1")
    assert decision.blocked
    assert "34" in decision.message
    assert stage in decision.message
    assert "src/app.py" in decision.message
    assert "/sdlc:next" in decision.message
    assert "/sdlc:bypass" in decision.message


@pytest.mark.parametrize("tier", [1, 2])
@pytest.mark.parametrize("stage", FROM_BUILD)
def test_a_source_edit_passes_from_build_on(feature: Path, tier, stage):
    repo = feature.parents[2]
    put(feature, tier, stage)
    assert not gate.decide(repo, repo / "src" / "app.py", session_id="s1").blocked


@pytest.mark.parametrize("stage", BEFORE_BUILD)
def test_tier_zero_is_never_blocked(feature: Path, stage):
    repo = feature.parents[2]
    put(feature, 0, stage)
    assert not gate.decide(repo, repo / "src" / "app.py", session_id="s1").blocked


def test_a_tag_with_the_branchs_name_does_not_open_the_gate(feature: Path):
    repo = feature.parents[2]
    put(feature, 2, "design")
    git(repo, "tag", "34-build-mode")
    assert gate.decide(repo, repo / "src" / "app.py", session_id="s1").blocked


def test_the_feature_folder_is_always_open(feature: Path):
    repo = feature.parents[2]
    put(feature, 2, "design")
    assert not gate.decide(repo, feature / "spec.md", session_id="s1").blocked


def test_an_open_path_is_open(feature: Path):
    repo = feature.parents[2]
    put(feature, 2, "design")
    assert not gate.decide(repo, repo / "docs" / "adr" / "0020.md", session_id="s1").blocked


def test_a_relative_path_is_read_from_the_working_directory(feature: Path):
    repo = feature.parents[2]
    put(feature, 2, "design")
    assert gate.decide(repo, Path("src/app.py"), session_id="s1").blocked
    assert not gate.decide(repo, Path("docs/notes.md"), session_id="s1").blocked


def test_a_file_outside_the_repo_is_not_the_gates_business(feature: Path, tmp_path: Path):
    repo = feature.parents[2]
    put(feature, 2, "design")
    assert not gate.decide(repo, tmp_path / "elsewhere.txt", session_id="s1").blocked


def test_a_branch_with_no_number_is_left_alone(repo: Path):
    assert not gate.decide(repo, repo / "src" / "app.py", session_id="s1").blocked


def test_a_ticket_branch_with_no_folder_is_left_alone(repo: Path):
    git(repo, "switch", "-q", "-c", "35-typo")
    assert not gate.decide(repo, repo / "src" / "app.py", session_id="s1").blocked


def test_outside_a_repo_nothing_is_blocked(tmp_path: Path):
    assert not gate.decide(tmp_path, tmp_path / "a.py", session_id="s1").blocked


def test_a_missing_status_file_warns_and_lets_the_edit_through(feature: Path):
    repo = feature.parents[2]
    (feature / "status.yaml").unlink()
    decision = gate.decide(repo, repo / "src" / "app.py", session_id="s1")
    assert not decision.blocked
    assert "status.yaml" in decision.warning


def test_a_malformed_status_file_warns_and_lets_the_edit_through(feature: Path):
    repo = feature.parents[2]
    (feature / "status.yaml").write_text("issue: 34\nstage: |\n  plan\n")
    decision = gate.decide(repo, repo / "src" / "app.py", session_id="s1")
    assert not decision.blocked
    assert "status.yaml" in decision.warning


def test_a_malformed_settings_file_warns_and_lets_the_edit_through(feature: Path):
    repo = feature.parents[2]
    put(feature, 2, "design")
    (repo / ".claude").mkdir()
    (repo / ".claude" / "sdlc.yaml").write_text("nonsense: true\n")
    decision = gate.decide(repo, repo / "src" / "app.py", session_id="s1")
    assert not decision.blocked
    assert "sdlc.yaml" in decision.warning


def test_a_bypass_opens_the_gate_for_its_session_only(feature: Path):
    repo = feature.parents[2]
    put(feature, 2, "design")
    bypass.grant(repo, feature, session_id="s1", reason="hotfix", date="2026-11-17")
    assert not gate.decide(repo, repo / "src" / "app.py", session_id="s1").blocked
    assert gate.decide(repo, repo / "src" / "app.py", session_id="s2").blocked
    assert gate.decide(repo, repo / "src" / "app.py", session_id=None).blocked
    assert status.load(feature)["bypasses"] == [{"date": "2026-11-17", "stage": "design", "reason": "hotfix"}]


@pytest.mark.parametrize("session", ["", "../../etc", "a/b", "a b", None])
def test_a_bypass_refuses_a_session_id_that_is_not_a_plain_name(feature: Path, session):
    repo = feature.parents[2]
    with pytest.raises(bypass.BypassError):
        bypass.grant(repo, feature, session_id=session, reason="x", date="2026-11-17")


def test_a_bypass_with_no_reason_is_refused_and_leaves_no_marker(feature: Path):
    repo = feature.parents[2]
    put(feature, 2, "design")
    with pytest.raises(status.StatusError):
        bypass.grant(repo, feature, session_id="s1", reason=" ", date="2026-11-17")
    assert gate.decide(repo, repo / "src" / "app.py", session_id="s1").blocked


def test_an_edited_accepted_artifact_gives_a_warning_not_a_block(feature: Path):
    repo = feature.parents[2]
    (feature / "plan.md").write_text("plan\n")
    data = status.new(issue="34", slug="build-mode", tier=1, reasons=[])
    status.record_acceptance(data, feature, "plan", date="2026-11-16")
    status.set_stage(data, "build")
    status.save(feature, data)
    assert gate.decide(repo, repo / "src" / "app.py", session_id="s1").warning is None
    (feature / "plan.md").write_text("plan, changed\n")
    decision = gate.decide(repo, repo / "src" / "app.py", session_id="s1")
    assert not decision.blocked
    assert "plan" in decision.warning
    assert "accepted" in decision.warning


def test_the_gate_holds_inside_a_worktree(feature: Path, tmp_path: Path):
    repo = feature.parents[2]
    put(feature, 2, "design")
    git(repo, "add", ".")
    git(repo, "commit", "-q", "-m", "docs: status")
    git(repo, "switch", "-q", "main")
    tree = tmp_path / "trees" / "34-build-mode"
    git(repo, "worktree", "add", "-q", str(tree), "34-build-mode")
    assert gate.decide(tree, tree / "src" / "app.py", session_id="s1").blocked
    assert not gate.decide(tree, tree / "docs" / "features" / "34-build-mode" / "spec.md", session_id="s1").blocked
    assert not gate.decide(repo, repo / "src" / "app.py", session_id="s1").blocked


def require(repo: Path, exempt: str | None = None, value: str = "true") -> None:
    """Write a settings file that turns the ticket rule on."""
    text = f"require_ticket: {value}\n"
    if exempt:
        text += f"exempt_branches: [{exempt}]\n"
    (repo / ".claude").mkdir(exist_ok=True)
    (repo / ".claude" / "sdlc.yaml").write_text(text)


def on_branch(repo: Path, name: str) -> None:
    git(repo, "switch", "-q", "-c", name)


@pytest.mark.parametrize("branch", ["main", "fix-wheels"])
def test_with_the_setting_off_a_ticketless_branch_is_not_checked(repo: Path, branch):
    if branch != "main":
        on_branch(repo, branch)
    assert not gate.decide(repo, repo / "src" / "app.py", session_id="s1").blocked


@pytest.mark.parametrize("branch", ["main", "fix-wheels"])
def test_an_edit_outside_the_open_paths_is_blocked_without_a_ticket(repo: Path, branch):
    require(repo)
    if branch != "main":
        on_branch(repo, branch)
    decision = gate.decide(repo, repo / "src" / "app.py", session_id="s1")
    assert decision.blocked
    for text in (branch, "no ticket", "/sdlc:triage", "/sdlc:bypass", ".claude/sdlc.yaml"):
        assert text in decision.message


def test_the_settings_file_is_refused_without_a_ticket(repo: Path):
    require(repo)
    on_branch(repo, "fix-wheels")
    decision = gate.decide(repo, repo / ".claude" / "sdlc.yaml", session_id="s1")
    assert decision.blocked


def test_an_open_path_is_allowed_without_a_ticket(repo: Path):
    require(repo)
    on_branch(repo, "fix-wheels")
    assert not gate.decide(repo, repo / "docs" / "notes.md", session_id="s1").blocked


def test_a_granted_bypass_opens_the_gate_without_a_ticket(repo: Path):
    require(repo)
    on_branch(repo, "fix-wheels")
    (repo / ".sdlc" / "bypass").mkdir(parents=True)
    (repo / ".sdlc" / "bypass" / "s1").write_text("why\n")
    assert not gate.decide(repo, repo / "src" / "app.py", session_id="s1").blocked
    assert gate.decide(repo, repo / "src" / "app.py", session_id="s2").blocked


def test_an_exempt_branch_is_not_blocked(repo: Path):
    require(repo, exempt="main")
    assert not gate.decide(repo, repo / "src" / "app.py", session_id="s1").blocked


def test_a_numbered_branch_with_no_folder_is_not_blocked(repo: Path):
    require(repo)
    on_branch(repo, "34-typo")
    assert not gate.decide(repo, repo / "src" / "app.py", session_id="s1").blocked


def test_a_ticketed_branch_is_gated_as_before(feature: Path):
    repo = feature.parents[2]
    require(repo)
    put(feature, 2, "design")
    decision = gate.decide(repo, repo / "src" / "app.py", session_id="s1")
    assert decision.blocked
    assert "design is accepted" in decision.message


def test_a_detached_head_and_a_repo_with_no_commits_are_not_blocked(repo: Path, tmp_path: Path):
    require(repo)
    git(repo, "switch", "-q", "--detach")
    assert not gate.decide(repo, repo / "src" / "app.py", session_id="s1").blocked
    fresh = tmp_path / "fresh"
    fresh.mkdir()
    git(fresh, "init", "-q", "-b", "main")
    require(fresh)
    assert not gate.decide(fresh, fresh / "src" / "app.py", session_id="s1").blocked


def test_a_path_outside_the_repository_is_not_blocked(repo: Path, tmp_path: Path):
    require(repo)
    on_branch(repo, "fix-wheels")
    assert not gate.decide(repo, tmp_path / "elsewhere.py", session_id="s1").blocked


def test_open_paths_are_judged_from_a_linked_worktree(repo: Path, tmp_path: Path):
    require(repo)
    git(repo, "add", ".")
    git(repo, "commit", "-q", "-m", "chore: settings")
    tree = tmp_path / "trees" / "fix-wheels"
    git(repo, "worktree", "add", "-q", "-b", "fix-wheels", str(tree))
    assert not gate.decide(tree, tree / "docs" / "a.md", session_id="s1").blocked
    assert gate.decide(tree, tree / "src" / "a.py", session_id="s1").blocked


def test_a_bad_require_ticket_warns_and_does_not_block(repo: Path):
    require(repo, value="maybe")
    on_branch(repo, "fix-wheels")
    decision = gate.decide(repo, repo / "src" / "app.py", session_id="s1")
    assert not decision.blocked
    assert "require_ticket" in decision.warning


def test_gate_blocks_at_design_opens_at_build(feature: Path):
    repo = feature.parents[2]
    put(feature, 2, "design")
    decision = gate.decide(repo, repo / "src" / "app.py", session_id="s1")
    assert decision.blocked
    assert "design is accepted" in decision.message
    assert "plan" not in decision.message
    put(feature, 2, "build")
    assert not gate.decide(repo, repo / "src" / "app.py", session_id="s1").blocked


# #86 R9
def test_the_gate_holds_under_settings_for_a_newer_sdlc(feature: Path):
    repo = feature.parents[2]
    put(feature, 2, "design")
    (repo / ".claude").mkdir()
    (repo / ".claude" / "sdlc.yaml").write_text("sdlc_version: 99.0.0\nreview_depth: deep\n")
    decision = gate.decide(repo, repo / "src" / "app.py", session_id="s1")
    assert decision.blocked
    assert "design is accepted" in decision.message
    assert decision.warning is None
