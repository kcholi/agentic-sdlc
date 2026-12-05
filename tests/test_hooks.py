"""The hook scripts and the `sdlc` command, run as Claude Code runs them: as processes."""

import json
import subprocess
import sys
import time
from pathlib import Path

import pytest

import sdlc
from sdlc import status
from tests.conftest import git

ROOT = Path(__file__).resolve().parent.parent
GATE = ROOT / "hooks" / "gate.py"
SESSION_START = ROOT / "hooks" / "session_start.py"
SDLC = ROOT / "bin" / "sdlc"


def run(script: Path, *args: str, stdin: str = "", cwd: Path | None = None):
    return subprocess.run([sys.executable, str(script), *args], input=stdin, cwd=cwd, capture_output=True, text=True)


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
    status.set_stage(data, "design")
    status.save(feature, data)
    return feature.parents[2]


def test_hooks_json_wires_both_hooks():
    hooks = json.loads((ROOT / "hooks" / "hooks.json").read_text())["hooks"]
    pre = hooks["PreToolUse"][0]
    assert pre["matcher"] == "Edit|Write|MultiEdit|NotebookEdit"
    assert "${CLAUDE_PLUGIN_ROOT}/hooks/gate.py" in pre["hooks"][0]["command"]
    assert "${CLAUDE_PLUGIN_ROOT}/hooks/session_start.py" in (hooks["SessionStart"][0]["hooks"][0]["command"])


def test_the_gate_hook_blocks_with_exit_code_two_and_a_reason(feature: Path):
    repo = at_spec(feature)
    result = run(GATE, stdin=edit_event(repo, str(repo / "src" / "app.py")))
    assert result.returncode == 2
    assert "design is accepted" in result.stderr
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


def ticketless(repo: Path, setting: bool = True, branch: str = "fix-wheels") -> None:
    """A repo on a branch with no ticket, with the ticket rule on unless said otherwise."""
    if setting:
        (repo / ".claude").mkdir()
        (repo / ".claude" / "sdlc.yaml").write_text("require_ticket: true\n")
    git(repo, "switch", "-q", "-c", branch)


def test_bypass_on_a_ticketless_branch_writes_only_the_marker(repo: Path):
    ticketless(repo)
    result = run(SDLC, "bypass", "--session", "s1", "--reason", "set up", cwd=repo)
    assert result.returncode == 0, result.stderr
    assert (repo / ".sdlc" / "bypass" / "s1").read_text().strip() == "set up"
    assert list(repo.rglob("status.yaml")) == []
    assert ".sdlc" not in git(repo, "status", "--short", "--untracked-files=all", "--ignored=no")


def test_that_bypass_opens_the_gate_for_that_session_only(repo: Path):
    ticketless(repo)
    event = edit_event(repo, str(repo / "src" / "app.py"))
    assert run(GATE, stdin=event).returncode == 2
    run(SDLC, "bypass", "--session", "s1", "--reason", "set up", cwd=repo)
    assert run(GATE, stdin=event).returncode == 0
    other = edit_event(repo, str(repo / "src" / "app.py"), session="s2")
    assert run(GATE, stdin=other).returncode == 2


def test_bypass_with_no_reason_is_refused_without_a_ticket(repo: Path):
    ticketless(repo)
    result = run(SDLC, "bypass", "--session", "s1", "--reason", "", cwd=repo)
    assert result.returncode == 1
    assert "reason" in result.stderr


def test_bypass_still_refuses_with_the_setting_off(repo: Path):
    ticketless(repo, setting=False)
    result = run(SDLC, "bypass", "--session", "s1", "--reason", "x", cwd=repo)
    assert result.returncode == 1
    assert "no feature folder" in result.stderr


def test_bypass_still_refuses_on_a_numbered_branch_with_no_folder(repo: Path):
    ticketless(repo, branch="34-typo")
    result = run(SDLC, "bypass", "--session", "s1", "--reason", "x", cwd=repo)
    assert result.returncode == 1
    assert "no feature folder" in result.stderr


def test_a_bad_session_id_changes_nothing(feature: Path):
    repo = at_spec(feature)
    before = (feature / "status.yaml").read_bytes()
    result = run(SDLC, "bypass", "--session", "bad id", "--reason", "x", cwd=repo)
    assert result.returncode == 1
    assert "session id" in result.stderr
    assert (feature / "status.yaml").read_bytes() == before
    assert not (repo / ".sdlc" / "bypass").exists()


def test_a_bad_session_id_leaves_no_marker_without_a_ticket(repo: Path):
    ticketless(repo)
    result = run(SDLC, "bypass", "--session", "bad id", "--reason", "x", cwd=repo)
    assert result.returncode == 1
    assert "session id" in result.stderr
    assert not (repo / ".sdlc" / "bypass").exists()


def test_bypass_on_a_ticketed_branch_still_records_the_reason(feature: Path):
    repo = at_spec(feature)
    (repo / ".claude").mkdir()
    (repo / ".claude" / "sdlc.yaml").write_text("require_ticket: true\n")
    granted = run(SDLC, "bypass", "--session", "s1", "--reason", "hotfix", cwd=repo)
    assert granted.returncode == 0, granted.stderr
    assert status.load(feature)["bypasses"][0]["reason"] == "hotfix"


def test_the_gate_command_reports_like_the_hook(feature: Path):
    repo = at_spec(feature)
    blocked = run(SDLC, "gate", "--file", "src/app.py", cwd=repo)
    assert blocked.returncode == 2
    assert "design is accepted" in blocked.stderr
    assert run(SDLC, "gate", "--file", "docs/notes.md", cwd=repo).returncode == 0


def test_session_start_prints_the_state(feature: Path):
    repo = at_spec(feature)
    result = run(SESSION_START, stdin=json.dumps({"cwd": str(repo), "source": "startup"}))
    assert result.returncode == 0
    assert "#34" in result.stdout
    assert "build-mode" in result.stdout
    assert "tier 2" in result.stdout
    assert "stage design" in result.stdout


def test_session_start_says_nothing_off_a_ticket_branch(repo: Path):
    result = run(SESSION_START, stdin=json.dumps({"cwd": str(repo), "source": "startup"}))
    assert result.returncode == 0
    assert result.stdout == ""


def start_output(repo: Path):
    return run(SESSION_START, stdin=json.dumps({"cwd": str(repo), "source": "startup"}))


def test_session_start_names_a_ticketless_branch(repo: Path):
    ticketless(repo)
    for install in (False, True):
        if install:
            run(SDLC, "hooks", "install", cwd=repo)
        result = start_output(repo)
        assert result.returncode == 0
        lines = result.stdout.strip().splitlines()
        assert len(lines) == 1, result.stdout
        for text in ("fix-wheels", "source edits", "/sdlc:triage"):
            assert text in lines[0]


def test_session_start_says_nothing_for_an_exempt_branch(repo: Path):
    (repo / ".claude").mkdir()
    (repo / ".claude" / "sdlc.yaml").write_text("require_ticket: true\nexempt_branches: [main]\n")
    assert start_output(repo).stdout == ""


def test_session_start_says_nothing_on_a_numbered_branch_with_no_folder(repo: Path):
    ticketless(repo, branch="34-typo")
    assert start_output(repo).stdout == ""


def test_session_start_says_nothing_with_the_setting_off(repo: Path):
    ticketless(repo, setting=False)
    assert start_output(repo).stdout == ""


def test_session_start_reports_a_bad_require_ticket_and_does_not_fail(repo: Path):
    (repo / ".claude").mkdir()
    (repo / ".claude" / "sdlc.yaml").write_text("require_ticket: maybe\n")
    result = start_output(repo)
    assert result.returncode == 0
    assert "can't read this project's state" in result.stdout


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


# #86 R11: the keys that this plugin ignores in settings written for a newer sdlc.
NEWER_SETTINGS = "sdlc_version: 99.0.0\nreview_depth: deep\n"
IGNORED_LINE = (
    f"sdlc: this project's settings are written for sdlc v99.0.0 and this plugin is v{sdlc.__version__}, "
    "so these keys are ignored: `review_depth`. Update the plugin."
)


def test_session_start_names_the_keys_an_older_plugin_ignores(feature: Path):
    repo = at_spec(feature)
    (repo / ".claude").mkdir()
    (repo / ".claude" / "sdlc.yaml").write_text(NEWER_SETTINGS)
    result = start_output(repo)
    assert result.returncode == 0
    lines = result.stdout.splitlines()
    assert "#34" in lines[0]
    assert "the git hooks aren't set up here" in lines[1]
    assert lines[2:] == [IGNORED_LINE]


def test_session_start_names_ignored_keys_without_a_ticket_line(feature: Path):
    repo = feature.parents[2]
    (repo / ".claude").mkdir()
    settings = repo / ".claude" / "sdlc.yaml"
    settings.write_text(NEWER_SETTINGS)

    # A status file that can't be read.
    (feature / "status.yaml").write_text("stage: |\n  x\n")
    broken = start_output(repo)
    assert broken.returncode == 0
    lines = broken.stdout.splitlines()
    assert "can't read this ticket's state" in lines[0]
    assert lines[1:] == [IGNORED_LINE]

    # A branch with no ticket folder: nothing else to say.
    git(repo, "switch", "-q", "main")
    alone = start_output(repo)
    assert alone.returncode == 0
    assert alone.stdout == IGNORED_LINE + "\n"

    # A branch with no ticket, in a project that requires one.
    settings.write_text("require_ticket: true\n" + NEWER_SETTINGS)
    git(repo, "switch", "-q", "-c", "fix-wheels")
    ticketless_branch = start_output(repo)
    assert ticketless_branch.returncode == 0
    lines = ticketless_branch.stdout.splitlines()
    assert "fix-wheels" in lines[0] and "/sdlc:triage" in lines[0]
    assert lines[1:] == [IGNORED_LINE]


# #86 R14
def test_the_status_command_keeps_its_output_under_a_newer_version(feature: Path):
    repo = at_spec(feature)
    plain = run(SDLC, "status", cwd=repo)
    (repo / ".claude").mkdir()
    (repo / ".claude" / "sdlc.yaml").write_text("sdlc_version: 99.0.0\nreview_depth: deep\n")
    newer = run(SDLC, "status", cwd=repo)
    assert newer.returncode == 0, newer.stderr
    assert "tier 2" in plain.stdout
    assert newer.stdout == plain.stdout
    assert "these keys are ignored: `review_depth`" in newer.stderr

    git(repo, "switch", "-q", "main")
    off_ticket = run(SDLC, "status", cwd=repo)
    assert off_ticket.returncode == 0, off_ticket.stderr
    assert off_ticket.stdout == "sdlc: this branch has no ticket folder.\n"
    assert "these keys are ignored: `review_depth`" in off_ticket.stderr


def test_the_bypass_skill_is_author_only_and_passes_the_session():
    text = (ROOT / "skills" / "bypass" / "SKILL.md").read_text()
    front = text.split("---")[1]
    assert "disable-model-invocation: true" in front
    assert "${CLAUDE_SESSION_ID}" in text
    assert "sdlc bypass" in text


def test_session_line_has_no_grill_count(feature: Path):
    repo = at_spec(feature)
    result = run(SESSION_START, stdin=json.dumps({"cwd": str(repo), "source": "startup"}))
    assert result.returncode == 0
    assert "grill" not in result.stdout


# #49: the git-hook line of the session start follows `sdlc hooks status`.


@pytest.mark.parametrize(
    "state, expected",
    [
        ("installed", None),
        ("other", None),
        ("missing", "the git hooks aren't set up here. Run `sdlc hooks install`."),
        ("old", "the old git hooks are in place here. Run `sdlc hooks install` to move to the pre-commit config."),
        ("stale", "the hook config's sdlc `rev` isn't the plugin's version (`v0.8.0`). Run `sdlc hooks install`."),
    ],
)  # fmt: skip
def test_session_start_names_the_hook_state(feature: Path, state, expected):
    from sdlc import githooks

    repo = at_spec(feature)
    folder = githooks.hooks_dir(repo)
    folder.mkdir(parents=True, exist_ok=True)
    config = repo / githooks.CONFIG
    if state in ("installed", "stale"):
        config.write_text(githooks.render([]).replace(githooks.REV, githooks.REV if state == "installed" else "v0.0.1"))
        for name in ("commit-msg", "pre-push"):
            (folder / name).write_text("#!/bin/sh\n# File generated by prek\n")
    elif state == "other":
        (repo / "lefthook.yml").write_text("pre-commit: {}\n")
    elif state == "old":
        for name in ("commit-msg", "pre-push"):
            (folder / name).write_text('#!/bin/sh\n# sdlc-managed\nexec python3 "/x/bin/sdlc" pre-push\n')
    result = run(SESSION_START, stdin=json.dumps({"cwd": str(repo), "source": "startup"}))
    assert result.returncode == 0
    if expected is None:
        assert "git hooks" not in result.stdout
        assert "hook config" not in result.stdout
    else:
        assert f"sdlc: {expected}" in result.stdout
