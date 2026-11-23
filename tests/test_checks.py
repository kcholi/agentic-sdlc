"""`gates` is gone: `batch green` and `ship` run the project's checks through the hook tool (#50)."""

import subprocess
import sys
from pathlib import Path

import pytest

from sdlc import build, config, githooks, status
from tests.conftest import git, hook_config

ROOT = Path(__file__).resolve().parent.parent
SDLC = ROOT / "bin" / "sdlc"
RUNS = ["{t} run --all-files --hook-stage pre-commit", "{t} run --all-files --hook-stage pre-push"]


def sdlc(*args: str, cwd: Path):
    return subprocess.run([sys.executable, str(SDLC), *args], cwd=cwd, capture_output=True, text=True)


def settings(repo: Path, text: str = "") -> None:
    (repo / ".claude").mkdir(exist_ok=True)
    (repo / ".claude" / "sdlc.yaml").write_text(text)


# R1


@pytest.mark.parametrize("with_config", [False, True], ids=["no-config", "config"])
def test_gates_in_the_settings_is_ignored_with_a_warning(repo: Path, with_config):
    settings(repo, "gates:\n  - uv run pytest -q\n")
    if with_config:
        hook_config(repo)
    cfg = config.load(repo)
    assert "gates" not in cfg
    assert cfg["legacy_gates"] == ["uv run pytest -q"]
    code = "from sdlc import config; import sys; config.load(sys.argv[1]); config.load(sys.argv[1])"
    ran = subprocess.run([sys.executable, "-c", code, str(repo)], cwd=ROOT, capture_output=True, text=True)
    assert ran.returncode == 0, ran.stderr
    assert ran.stderr.count("no longer read") == 1
    if with_config:
        assert "Add any that are missing there" in ran.stderr
    else:
        assert "run `sdlc hooks install`" in ran.stderr


# R2


@pytest.mark.parametrize("tool", ["prek", "pre-commit"])
def test_run_checks_runs_both_stages_with_the_tool(repo: Path, hook_tool, tool, monkeypatch, tmp_path: Path):
    log = hook_tool("pre-commit") if tool == "pre-commit" else hook_tool("prek", "pre-commit")
    seen = tmp_path / "seen-files"
    monkeypatch.setenv("FAKE_TOOL_FILES", str(seen))
    hook_config(repo)
    (repo / "new.py").write_text("x = 1\n")
    assert build.run_checks(repo) == []
    assert log.read_text().splitlines() == [run.format(t=tool) for run in RUNS]
    assert "new.py" in seen.read_text().splitlines()  # the tool saw the new file during the run
    assert git(repo, "ls-files", "new.py") == ""  # and the intent-to-add mark is taken off after it


# R3


def test_a_failing_stage_stops_the_checks(repo: Path, hook_tool, monkeypatch):
    log = hook_tool("prek")
    hook_config(repo)
    monkeypatch.setenv("FAKE_TOOL_FAIL_STAGE", "pre-commit")
    with pytest.raises(build.BuildError) as failed:
        build.run_checks(repo)
    assert "pre-commit" in str(failed.value)
    assert "boom at pre-commit" in str(failed.value)
    assert log.read_text().splitlines() == [RUNS[0].format(t="prek")]


# R4


def test_run_checks_needs_a_tool_and_a_config(repo: Path, hook_tool, monkeypatch):
    hook_tool()
    hook_config(repo)
    with monkeypatch.context() as patched:  # a system-wide pre-commit in /usr/bin would be found
        patched.setattr(githooks, "find_tool", lambda: None)
        with pytest.raises(build.BuildError, match="prek"):
            build.run_checks(repo)

    hook_tool("prek")
    (repo / ".pre-commit-config.yaml").unlink()
    with pytest.raises(build.BuildError, match="sdlc hooks install --check"):
        build.run_checks(repo)

    (repo / "lefthook.yml").write_text("pre-commit: {}\n")
    with pytest.raises(build.BuildError, match="lefthook or husky"):
        build.run_checks(repo)
    (repo / "lefthook.yml").unlink()

    hook_config(repo, githooks.render([]))
    notes = build.run_checks(repo)
    assert any("no checks besides sdlc's own" in note for note in notes)


# R5


def at_build(repo: Path, tier: int = 2, stage: str = "build") -> Path:
    settings(repo)
    hook_config(repo)
    git(repo, "add", ".")
    git(repo, "commit", "-q", "-m", "chore: settings")
    git(repo, "switch", "-q", "-c", "34-x")
    folder = repo / "docs" / "features" / "34-x"
    folder.mkdir(parents=True)
    data = status.new(issue="34", slug="x", tier=tier, reasons=[])
    status.set_stage(data, stage)
    status.save(folder, data)
    git(repo, "add", ".")
    git(repo, "commit", "-q", "-m", "docs: triage\n\nRefs: #34")
    return folder


def test_batch_green_runs_the_checks(repo: Path, hook_tool, monkeypatch):
    log = hook_tool("prek")
    folder = at_build(repo)
    (repo / "src.py").write_text("x = 1\n")
    head = git(repo, "rev-parse", "HEAD")
    monkeypatch.setenv("FAKE_TOOL_FAIL", "1")
    refused = sdlc("batch", "green", "--batch", "1", "--message", "feat: a thing\n\nRefs: #34", cwd=repo)
    assert refused.returncode == 1
    assert "boom from prek" in refused.stderr
    assert git(repo, "rev-parse", "HEAD") == head
    assert status.load(folder)["build"] == {}

    monkeypatch.delenv("FAKE_TOOL_FAIL")
    log.write_text("")
    passed = sdlc("batch", "green", "--batch", "1", "--message", "feat: a thing\n\nRefs: #34", cwd=repo)
    assert passed.returncode == 0, passed.stderr
    assert "the checks pass" in passed.stdout
    assert log.read_text().splitlines() == [run.format(t="prek") for run in RUNS]


# R6


def test_ship_runs_the_checks(repo: Path, hook_tool, gh, monkeypatch):
    hook_tool("prek")
    folder = at_build(repo, tier=0, stage="review")
    monkeypatch.setenv("FAKE_TOOL_FAIL", "1")
    head = git(repo, "rev-parse", "HEAD")
    refused = sdlc("ship", "--no-push", cwd=repo)
    assert refused.returncode == 1
    assert "boom from prek" in refused.stderr
    assert git(repo, "rev-parse", "HEAD") == head
    assert status.load(folder)["stage"] == "review"
    assert gh() == []
    monkeypatch.delenv("FAKE_TOOL_FAIL")
    shipped = sdlc("ship", "--no-push", cwd=repo)
    assert shipped.returncode == 0, shipped.stderr
    assert "the checks pass" in shipped.stdout
