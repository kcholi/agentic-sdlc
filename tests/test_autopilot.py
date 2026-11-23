import subprocess
import sys
from pathlib import Path

import pytest

from sdlc import session, status
from tests.conftest import git

ROOT = Path(__file__).resolve().parent.parent
SDLC = ROOT / "bin" / "sdlc"


def sdlc(*args: str, cwd: Path):
    return subprocess.run([sys.executable, str(SDLC), *args], cwd=cwd, capture_output=True, text=True)


def ok(*args: str, cwd: Path) -> str:
    result = sdlc(*args, cwd=cwd)
    assert result.returncode == 0, result.stderr
    return result.stdout


def put(folder: Path, tier: int = 1, stage: str = "design", **keys) -> Path:
    """Commit the ticket's status, with any of its keys set, and return the repo."""
    data = status.new(issue="34", slug="build-mode", tier=tier, reasons=[])
    data.update(keys)
    status.set_stage(data, stage)
    status.save(folder, data)
    repo = folder.parents[2]
    git(repo, "add", ".")
    git(repo, "commit", "-q", "-m", "docs: set up")
    return repo


START = ("start", "--ticket", "34", "--slug", "x", "--tier", "2")


def test_start_records_the_mode_and_scores(repo: Path):
    ok(*START, "--scores", "1,2,1", "--autopilot", cwd=repo)
    data = status.load(repo / "docs" / "features" / "34-x")
    assert data["autopilot"] is True
    assert data["scores"] == [1, 2, 1]


@pytest.mark.parametrize(
    "extra",
    [
        ["--autopilot"],
        ["--scores", "1,2"],
        ["--scores", "1,2,4"],
        ["--scores", "1,2,x"],
        ["--scores", "", "--autopilot"],
    ],
)
def test_start_refuses_autopilot_without_valid_scores(repo: Path, extra):
    result = sdlc(*START, *extra, cwd=repo)
    assert result.returncode == 1
    assert "scores" in result.stderr
    assert not git(repo, "branch", "--list", "34-x")


def test_retier_sets_or_clears_the_scores(feature: Path):
    repo = put(feature, tier=1, scores=[1, 1, 1])
    ok("retier", "--tier", "1", "--reason", "riskier", "--scores", "1,3,1", cwd=repo)
    data = status.load(feature)
    assert data["tier"] == 1
    assert data["scores"] == [1, 3, 1]
    assert "riskier" in data["tier_reasons"][-1]
    assert sdlc("retier", "--tier", "1", "--reason", "same", cwd=repo).returncode == 1
    assert status.load(feature)["scores"] == [1, 3, 1]
    assert sdlc("retier", "--tier", "2", "--reason", "bad", "--scores", "9,9,9", cwd=repo).returncode == 1
    assert status.load(feature)["tier"] == 1
    ok("retier", "--tier", "2", "--reason", "bigger", cwd=repo)
    assert status.load(feature)["scores"] is None


def test_the_autopilot_command_saves_without_a_commit(feature: Path):
    repo = put(feature)
    head = git(repo, "rev-parse", "HEAD")
    for value in ("on", "on", "off", "off"):
        assert f"autopilot: {value}" in ok("autopilot", value, cwd=repo)
        assert status.load(feature)["autopilot"] is (value == "on")
    ok("autopilot", "on", cwd=repo)
    assert git(repo, "rev-parse", "HEAD") == head


def test_the_autopilot_command_refusals(feature: Path):
    repo = put(feature, stage="done")
    result = sdlc("autopilot", "on", cwd=repo)
    assert result.returncode == 1
    assert "done" in result.stderr
    assert status.load(feature)["autopilot"] is False
    git(repo, "switch", "-q", "main")
    for value in ("on", "off"):
        result = sdlc("autopilot", value, cwd=repo)
        assert result.returncode == 1
        assert "no feature folder" in result.stderr


def test_next_and_the_summary_name_the_mode(feature: Path, gh):
    repo = put(feature)
    assert "autopilot: off" in ok("next", cwd=repo)
    assert "autopilot" not in session.summary(repo)
    ok("autopilot", "on", cwd=repo)
    assert "autopilot: on" in ok("next", cwd=repo)
    assert "stage design, autopilot on." in session.summary(repo)
