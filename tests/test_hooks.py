"""The hook scripts and the `sdlc` command, run as Claude Code runs them: as processes."""

import json
import subprocess
import sys
import time
from pathlib import Path

from sdlc import status
from tests.conftest import git

ROOT = Path(__file__).resolve().parent.parent
GATE = ROOT / "hooks" / "gate.py"
SESSION_START = ROOT / "hooks" / "session_start.py"
SDLC = ROOT / "bin" / "sdlc"


def run(script: Path, *args: str, stdin: str = "", cwd: Path | None = None):
    return subprocess.run(
        [sys.executable, str(script), *args], input=stdin, cwd=cwd, capture_output=True, text=True
    )


def edit_event(cwd: Path, file_path: str | None, tool: str = "Edit", session: str = "s1") -> str:
    tool_input = {} if file_path is None else {"file_path": file_path}
    return json.dumps(
        {
            "session_id": session,
            "cwd": str(cwd),
            "hook_event_name": "PreToolUse",
            "tool_name": tool,
            "tool_input": tool_input,
        }
    )


def at_spec(feature: Path) -> Path:
    data = status.load(feature)
    status.set_stage(data, "spec")
    status.save(feature, data)
    return feature.parents[2]


def test_hooks_json_wires_both_hooks():
    hooks = json.loads((ROOT / "hooks" / "hooks.json").read_text())["hooks"]
    pre = hooks["PreToolUse"][0]
    assert pre["matcher"] == "Edit|Write|MultiEdit|NotebookEdit"
    assert "${CLAUDE_PLUGIN_ROOT}/hooks/gate.py" in pre["hooks"][0]["command"]
    assert "${CLAUDE_PLUGIN_ROOT}/hooks/session_start.py" in (
        hooks["SessionStart"][0]["hooks"][0]["command"]
    )


def test_the_gate_hook_blocks_with_exit_code_two_and_a_reason(feature: Path):
    repo = at_spec(feature)
    result = run(GATE, stdin=edit_event(repo, str(repo / "src" / "app.py")))
    assert result.returncode == 2
    assert "plan is accepted" in result.stderr
    assert result.stdout == ""


def test_the_gate_hook_blocks_a_ticketless_branch_with_exit_two(repo: Path):
    (repo / ".claude").mkdir()
    (repo / ".claude" / "sdlc.yaml").write_text("require_ticket: true\n")
    git(repo, "switch", "-q", "-c", "fix-wheels")
    result = run(GATE, stdin=edit_event(repo, str(repo / "src" / "app.py")))
    assert result.returncode == 2
    assert "/sdlc:triage" in result.stderr


def test_the_gate_hook_passes_an_open_file(feature: Path):
    repo = at_spec(feature)
    result = run(GATE, stdin=edit_event(repo, str(feature / "spec.md"), tool="Write"))
    assert result.returncode == 0
    assert result.stderr == ""


def test_the_gate_hook_reads_a_notebook_path(feature: Path):
    repo = at_spec(feature)
    event = json.loads(edit_event(repo, None, tool="NotebookEdit"))
    event["tool_input"] = {"notebook_path": str(repo / "analysis.ipynb")}
    assert run(GATE, stdin=json.dumps(event)).returncode == 2


def test_the_gate_hook_lets_through_an_event_with_no_path(feature: Path):
    repo = at_spec(feature)
    result = run(GATE, stdin=edit_event(repo, None, tool="MultiEdit"))
    assert result.returncode == 0
    assert "no file path" in result.stderr


def test_the_gate_hook_lets_through_input_that_is_not_json(feature: Path):
    result = run(GATE, stdin="not json")
    assert result.returncode == 0
    assert "sdlc gate" in result.stderr


def test_the_gate_hook_warns_on_a_broken_status_file(feature: Path):
    repo = at_spec(feature)
    (feature / "status.yaml").write_text("stage: |\n  x\n")
    result = run(GATE, stdin=edit_event(repo, str(repo / "src" / "app.py")))
    assert result.returncode == 0
    assert "status.yaml" in result.stderr


def test_the_gate_hook_answers_quickly(feature: Path):
    repo = at_spec(feature)
    event = edit_event(repo, str(repo / "src" / "app.py"))
    run(GATE, stdin=event)
    started = time.perf_counter()
    for _ in range(5):
        run(GATE, stdin=event)
    assert (time.perf_counter() - started) / 5 < 0.5


def test_the_bypass_command_opens_the_gate_for_the_session(feature: Path):
    repo = at_spec(feature)
    event = edit_event(repo, str(repo / "src" / "app.py"))
    assert run(GATE, stdin=event).returncode == 2
    granted = run(SDLC, "bypass", "--session", "s1", "--reason", "hotfix for prod", cwd=repo)
    assert granted.returncode == 0, granted.stderr
    assert "hotfix for prod" in granted.stdout
    assert run(GATE, stdin=event).returncode == 0
    other = edit_event(repo, str(repo / "src" / "app.py"), session="s2")
    assert run(GATE, stdin=other).returncode == 2
    assert status.load(feature)["bypasses"][0]["reason"] == "hotfix for prod"
    assert ".sdlc" not in git(repo, "status", "--short", "--untracked-files=all", "--ignored=no")


def test_the_bypass_command_refuses_with_no_reason(feature: Path):
    repo = at_spec(feature)
    result = run(SDLC, "bypass", "--session", "s1", "--reason", "", cwd=repo)
    assert result.returncode == 1
    assert "reason" in result.stderr


def test_the_bypass_command_refuses_off_a_ticket_branch(repo: Path):
    result = run(SDLC, "bypass", "--session", "s1", "--reason", "x", cwd=repo)
    assert result.returncode == 1
    assert "no feature folder" in result.stderr


def test_the_gate_command_reports_like_the_hook(feature: Path):
    repo = at_spec(feature)
    blocked = run(SDLC, "gate", "--file", "src/app.py", cwd=repo)
    assert blocked.returncode == 2
    assert "plan is accepted" in blocked.stderr
    assert run(SDLC, "gate", "--file", "docs/notes.md", cwd=repo).returncode == 0


def test_session_start_prints_the_state(feature: Path):
    repo = at_spec(feature)
    data = status.load(feature)
    data["grill"] = {"spec": {"round": 1, "open": 2, "deferred": 0, "not_run": []}}
    status.save(feature, data)
    result = run(SESSION_START, stdin=json.dumps({"cwd": str(repo), "source": "startup"}))
    assert result.returncode == 0
    assert "#34" in result.stdout
    assert "build-mode" in result.stdout
    assert "tier 2" in result.stdout
    assert "stage spec" in result.stdout
    assert "2 open" in result.stdout


def test_session_start_says_nothing_off_a_ticket_branch(repo: Path):
    result = run(SESSION_START, stdin=json.dumps({"cwd": str(repo), "source": "startup"}))
    assert result.returncode == 0
    assert result.stdout == ""


def test_session_start_reports_a_broken_status_file_and_does_not_fail(feature: Path):
    repo = feature.parents[2]
    (feature / "status.yaml").write_text("stage: |\n  x\n")
    result = run(SESSION_START, stdin=json.dumps({"cwd": str(repo), "source": "startup"}))
    assert result.returncode == 0
    assert "status.yaml" in result.stdout


def test_session_start_names_an_accepted_artifact_that_changed(feature: Path):
    repo = feature.parents[2]
    (feature / "spec.md").write_text("spec\n")
    data = status.load(feature)
    status.record_acceptance(data, feature, "spec", date="2026-11-16")
    status.save(feature, data)
    (feature / "spec.md").write_text("spec, changed\n")
    result = run(SESSION_START, stdin=json.dumps({"cwd": str(repo), "source": "startup"}))
    assert "spec" in result.stdout
    assert "changed since it was accepted" in result.stdout


def test_the_status_command_prints_the_same_line(feature: Path):
    repo = at_spec(feature)
    result = run(SDLC, "status", cwd=repo)
    assert result.returncode == 0
    assert "tier 2" in result.stdout


def test_the_bypass_skill_is_author_only_and_passes_the_session():
    text = (ROOT / "skills" / "bypass" / "SKILL.md").read_text()
    front = text.split("---")[1]
    assert "disable-model-invocation: true" in front
    assert "${CLAUDE_SESSION_ID}" in text
    assert "sdlc bypass" in text
