"""A tier-0 ticket: a folder that holds only `status.yaml`, routed to build and ship from it."""

import subprocess
import sys
from pathlib import Path

import pytest

from sdlc import gate, status
from tests.conftest import git, hook_config

ROOT = Path(__file__).resolve().parent.parent
SDLC = ROOT / "bin" / "sdlc"


def sdlc(*args: str, cwd: Path):
    return subprocess.run([sys.executable, str(SDLC), *args], cwd=cwd, capture_output=True, text=True)


def ok(*args: str, cwd: Path) -> str:
    result = sdlc(*args, cwd=cwd)
    assert result.returncode == 0, result.stderr + result.stdout
    return result.stdout


def count(repo: Path) -> int:
    return int(git(repo, "rev-list", "--count", "HEAD"))


def working(repo: Path, name: str) -> None:
    (repo / name).write_text(name)
    git(repo, "add", name)
    git(repo, "commit", "-q", "-m", f"test: wip {name}\n\nWorking: wip\nRefs: #34")


@pytest.fixture(autouse=True)
def _hook_tool(hook_tool):
    hook_tool("prek")


def tier_zero(repo: Path, gates: list[str] | None = None) -> Path:
    """The repo on branch 34-typo, started at tier 0, with its status file committed."""
    (repo / ".claude").mkdir(exist_ok=True)
    (repo / ".claude" / "sdlc.yaml").write_text("ship_tidy: false\n")
    (repo / ".fake-checks").write_text("".join(f"{gate}\n" for gate in gates or ["true"]))
    hook_config(repo)
    git(repo, "add", ".")
    git(repo, "commit", "-q", "-m", "chore: settings")
    ok("start", "--ticket", "34", "--slug", "typo", "--tier", "0", "--reason", "a typo", cwd=repo)
    folder = repo / "docs" / "features" / "34-typo"
    git(repo, "add", str(folder / status.FILE))
    git(repo, "commit", "-q", "-m", "docs: triage as tier 0\n\nRefs: #34")
    return folder


def to_review(folder: Path) -> None:
    repo = folder.parents[2]
    data = status.load(folder)
    status.set_stage(data, "review")
    status.save(folder, data)
    git(repo, "add", str(folder / status.FILE))
    git(repo, "commit", "-q", "-m", "docs: built\n\nRefs: #34")


def test_start_at_tier_zero_makes_a_folder_with_only_status(repo: Path):
    result = sdlc("start", "--ticket", "34", "--slug", "typo", "--tier", "0", "--reason", "a typo", cwd=repo)
    assert result.returncode == 0, result.stderr
    folder = repo / "docs" / "features" / "34-typo"
    assert sorted(path.name for path in folder.iterdir()) == [status.FILE]
    data = status.load(folder)
    assert data["tier"] == 0
    assert data["stage"] == "build"
    assert data["tier_reasons"] == ["a typo"]
    assert str(folder) in result.stdout
    assert "stage: build" in result.stdout


def test_next_on_a_tier_zero_branch_names_build(repo: Path, gh):
    tier_zero(repo)
    out = ok("next", cwd=repo)
    assert "tier: 0" in out
    assert "stage: build" in out
    assert "skill: sdlc:build" in out


def test_next_on_a_tier_zero_branch_at_review_names_ship(repo: Path, gh):
    to_review(tier_zero(repo))
    out = ok("next", cwd=repo)
    assert "stage: review" in out
    assert "skill: sdlc:ship" in out


def test_status_on_a_tier_zero_branch_gives_tier_and_stage(repo: Path):
    tier_zero(repo)
    out = ok("status", cwd=repo)
    assert "issue #34" in out
    assert "tier 0" in out
    assert "stage build" in out
    assert "no ticket folder" not in out


def test_the_last_batch_at_tier_zero_moves_it_to_review_without_a_design(repo: Path, gh):
    folder = tier_zero(repo)
    before = count(repo)
    (repo / "fixed.txt").write_text("fixed\n")
    ok("batch", "green", "--batch", "1", "--message", "docs: fix a typo", "--last", cwd=repo)
    assert status.load(folder)["stage"] == "review"
    assert count(repo) == before + 1
    assert not (folder / "design.md").exists()


def test_ship_at_tier_zero_needs_no_summary(repo: Path, gh, tmp_path_factory):
    folder = tier_zero(repo)
    to_review(folder)
    body = tmp_path_factory.mktemp("body") / "pr-body.md"
    body.write_text("Closes #34\n\n## Testing\nran it\n")
    out = ok("ship", "--pr-body", str(body), "--no-push", cwd=repo)
    assert status.load(folder)["stage"] == "done"
    assert git(repo, "log", "-1", "--format=%B").splitlines()[0] == "docs: ship the tier-0 work"
    files = git(repo, "show", "--name-only", "--format=", "HEAD").splitlines()
    assert files == ["docs/features/34-typo/status.yaml"]
    assert ["pr", "ready", "34-typo"] in gh()
    assert "shipped: the checks pass, and the PR is ready for the author" in out
    assert "summary" not in out
    assert git(repo, "status", "--porcelain") == ""


def test_ship_at_tier_zero_commits_a_summary_that_is_there(repo: Path, gh):
    folder = tier_zero(repo)
    to_review(folder)
    (folder / "summary.md").write_text("# Summary\n")
    out = ok("ship", "--no-push", cwd=repo)
    assert git(repo, "log", "-1", "--format=%B").splitlines()[0] == "docs: summary of the work"
    assert "the summary is committed" in out
    files = git(repo, "show", "--name-only", "--format=", "HEAD").splitlines()
    assert sorted(files) == ["docs/features/34-typo/status.yaml", "docs/features/34-typo/summary.md"]
    assert git(repo, "status", "--porcelain") == ""


def test_ship_at_tier_zero_refuses_before_review(repo: Path, gh):
    tier_zero(repo)
    result = sdlc("ship", "--no-push", cwd=repo)
    assert result.returncode == 1
    assert "review" in result.stderr


def test_ship_at_tier_zero_refuses_working_commits(repo: Path, gh):
    to_review(tier_zero(repo))
    working(repo, "a.txt")
    result = sdlc("ship", "--no-push", cwd=repo)
    assert result.returncode == 1
    assert "working commit" in result.stderr


def test_ship_at_tier_zero_refuses_a_failing_gate(repo: Path, gh):
    folder = tier_zero(repo, gates=["echo broke >&2; exit 2"])
    to_review(folder)
    result = sdlc("ship", "--no-push", cwd=repo)
    assert result.returncode == 1
    assert "broke" in result.stderr
    assert status.load(folder)["stage"] == "review"
    assert gh() == []


@pytest.mark.parametrize("kind", ["untracked", "modified", "staged", "deleted"])
def test_ship_at_tier_zero_refuses_uncommitted_changes(repo: Path, gh, hook_tool, kind):
    log = hook_tool("prek")
    folder = tier_zero(repo)
    to_review(folder)
    name = "fix.txt" if kind == "untracked" else "README.md"
    if kind == "deleted":
        (repo / name).unlink()
    else:
        (repo / name).write_text("not committed\n")
    if kind == "staged":
        git(repo, "add", name)
    head, before = git(repo, "rev-parse", "HEAD"), git(repo, "status", "--porcelain")
    result = sdlc("ship", "--no-push", cwd=repo)
    assert result.returncode == 1, result.stdout
    assert f": {name}. " in result.stderr
    assert git(repo, "rev-parse", "HEAD") == head
    assert git(repo, "status", "--porcelain") == before
    assert status.load(folder)["stage"] == "review"
    assert not log.exists() or log.read_text() == ""
    assert gh() == []


def test_ship_at_tier_zero_puts_the_status_back_when_its_commit_fails(repo: Path, gh, tmp_path: Path):
    folder = tier_zero(repo)
    to_review(folder)
    head, before = git(repo, "rev-parse", "HEAD"), (folder / status.FILE).read_bytes()
    hook = tmp_path / "no-hooks" / "pre-commit"
    hook.parent.mkdir()
    hook.write_text("#!/bin/sh\necho hook says no >&2\nexit 1\n")
    hook.chmod(0o755)
    result = sdlc("ship", "--no-push", cwd=repo)
    assert result.returncode == 1
    assert "hook says no" in result.stderr
    assert (folder / status.FILE).read_bytes() == before
    assert git(repo, "status", "--porcelain") == ""
    assert git(repo, "rev-parse", "HEAD") == head
    assert gh() == []
    hook.unlink()
    ok("ship", "--no-push", cwd=repo)
    assert status.load(folder)["stage"] == "done"


def test_ship_at_tier_zero_is_undone_when_its_push_fails(repo: Path, gh, tmp_path: Path):
    folder = tier_zero(repo)
    to_review(folder)
    remote = tmp_path / "remote.git"
    git(tmp_path, "init", "-q", "--bare", str(remote))
    git(repo, "remote", "add", "origin", str(remote))
    git(repo, "push", "-q", "-u", "origin", "34-typo")
    head, before = git(repo, "rev-parse", "HEAD"), (folder / status.FILE).read_bytes()
    hook = remote / "hooks" / "pre-receive"
    hook.parent.mkdir(exist_ok=True)
    hook.write_text("#!/bin/sh\necho remote says no >&2\nexit 1\n")
    hook.chmod(0o755)
    result = sdlc("ship", cwd=repo)
    assert result.returncode == 1
    assert "remote says no" in result.stderr
    assert result.stdout == ""
    assert gh() == []
    assert (folder / status.FILE).read_bytes() == before
    assert git(repo, "rev-parse", "HEAD") == head
    assert git(repo, "status", "--porcelain") == ""
    hook.unlink()
    ok("ship", cwd=repo)
    assert status.load(folder)["stage"] == "done"
    assert git(remote, "rev-parse", "34-typo") == git(repo, "rev-parse", "HEAD") != head
    assert ["pr", "ready", "34-typo"] in gh()


def test_retier_raises_a_tier_zero_ticket_to_design(repo: Path):
    folder = tier_zero(repo)
    out = ok("retier", "--tier", "1", "--reason", "it grew", cwd=repo)
    assert "stage: design" in out
    assert "owed: design" in out
    data = status.load(folder)
    assert data["tier"] == 1
    assert data["stage"] == "design"


def test_next_on_a_numbered_branch_with_no_folder_points_at_triage(repo: Path):
    git(repo, "switch", "-q", "-c", "34-typo")
    out = ok("next", cwd=repo)
    assert "stage: none" in out
    assert "skill: sdlc:triage" in out


@pytest.mark.parametrize("stage", ["triage", "build"])
def test_the_gate_leaves_tier_zero_open(repo: Path, stage):
    folder = tier_zero(repo)
    data = status.load(folder)
    status.set_stage(data, stage)
    status.save(folder, data)
    assert not gate.decide(repo, repo / "src" / "app.py", session_id="s1").blocked
