import json
import os
import shutil
import stat
import subprocess
import sys
from pathlib import Path

import pytest

from sdlc import accept, build, cli, status, tiers
from tests.conftest import FAKE_HOOK_TOOL, git, hook_config

ROOT = Path(__file__).resolve().parent.parent
SDLC = ROOT / "bin" / "sdlc"

FAKE_GH = """#!/usr/bin/env python3
import json, os, sys
with open(os.environ["FAKE_GH_LOG"], "a") as handle:
    handle.write(json.dumps(sys.argv[1:]) + "\\n")
args = sys.argv[1:]
if args[:2] == ["issue", "view"]:
    print(json.dumps({"number": 34, "title": "Build mode", "body": "", "state": "OPEN",
                      "labels": [{"name": "tier:1"}, {"name": "stage:review"}]}))
elif args[:2] == ["pr", "view"]:
    print(json.dumps({"number": 40, "state": "OPEN", "isDraft": True, "url": "u"}))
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
    return lambda: [json.loads(line) for line in log.read_text().splitlines()]


def sdlc(*args: str, cwd: Path):
    return subprocess.run([sys.executable, str(SDLC), *args], cwd=cwd, capture_output=True, text=True)


def ok(*args: str, cwd: Path) -> str:
    result = sdlc(*args, cwd=cwd)
    assert result.returncode == 0, result.stderr + result.stdout
    return result.stdout


@pytest.fixture(autouse=True)
def _hook_tool(hook_tool):
    hook_tool("prek")


def building(feature: Path, gates: list[str] | None = None, tier: int = 1) -> Path:
    """The ticket at its build stage, with a plan accepted and the project's checks set: the fake hook
    tool runs each of `gates` from `.fake-checks`."""
    repo = feature.parents[2]
    (feature / "plan.md").write_text("# plan\n")
    data = status.new(issue="34", slug="build-mode", tier=tier, reasons=[])
    status.record_acceptance(data, feature, "plan", date="2026-11-15")
    status.set_stage(data, "build")
    status.save(feature, data)
    (repo / ".claude").mkdir(exist_ok=True)
    (repo / ".claude" / "sdlc.yaml").write_text("ship_tidy: false\n")
    (repo / ".fake-checks").write_text("".join(f"{gate}\n" for gate in gates or ["test -f src/app.py"]))
    hook_config(repo)
    (repo / "src").mkdir()
    (repo / "tests").mkdir()
    git(repo, "add", ".")
    git(repo, "commit", "-q", "-m", "docs(plan): accept the plan\n\nAccepted: plan\nRefs: #34")
    return repo


def count(repo: Path) -> int:
    return int(git(repo, "rev-list", "--count", "HEAD"))


RED = "test -f src/app.py"  # fails until the code exists


def test_red_records_the_failing_tests_in_a_working_commit(feature: Path):
    repo = building(feature)
    (repo / "tests" / "test_app.sh").write_text(RED + "\n")
    (repo / "stray.txt").write_text("not part of the batch\n")
    before = count(repo)
    out = ok("batch", "red", "--batch", "1", "--test", RED, "--path", "tests/test_app.sh", cwd=repo)
    assert "red" in out
    assert count(repo) == before + 1
    message = git(repo, "log", "-1", "--format=%B")
    assert message.splitlines()[0] == "test: red tests for batch 1"
    assert "Working: red" in message
    assert "Refs: #34" in message
    files = git(repo, "show", "--name-only", "--format=", "HEAD").splitlines()
    assert sorted(files) == ["docs/features/34-build-mode/status.yaml", "tests/test_app.sh"]
    assert status.load(feature)["build"] == {"batch": 1, "phase": "red", "failed": [RED]}


def test_red_refuses_a_test_that_passes_before_the_code_exists(feature: Path):
    repo = building(feature)
    (repo / "tests" / "test_app.sh").write_text("true\n")
    before = count(repo)
    result = sdlc(
        "batch", "red", "--batch", "1", "--test", "true", "--test", RED,
        "--path", "tests/test_app.sh", cwd=repo,
    )  # fmt: skip
    assert result.returncode == 1
    assert "passes before the code exists" in result.stderr
    assert "`true`" in result.stderr
    assert count(repo) == before
    assert status.load(feature)["build"] == {}


def test_red_needs_a_test_and_a_path(feature: Path):
    repo = building(feature)
    assert sdlc("batch", "red", "--batch", "1", cwd=repo).returncode != 0


def test_red_is_refused_outside_the_build_stage(feature: Path):
    repo = building(feature)
    data = status.load(feature)
    status.set_stage(data, "design")
    status.save(feature, data)
    result = sdlc("batch", "red", "--batch", "1", "--test", RED, "--path", "tests", cwd=repo)
    assert result.returncode == 1
    assert "build" in result.stderr


def red_then_code(repo: Path) -> None:
    (repo / "tests" / "test_app.sh").write_text(RED + "\n")
    ok("batch", "red", "--batch", "1", "--test", RED, "--path", "tests/test_app.sh", cwd=repo)
    (repo / "src" / "app.py").write_text("x = 2\n")


def test_green_folds_the_batch_into_one_commit(feature: Path):
    repo = building(feature)
    before = count(repo)
    red_then_code(repo)
    out = ok("batch", "green", "--batch", "1", "--message", "feat(app): set x to 2", cwd=repo)
    assert "one commit" in out
    assert count(repo) == before + 1
    message = git(repo, "log", "-1", "--format=%B")
    assert message.splitlines()[0] == "feat(app): set x to 2"
    assert "Refs: #34" in message
    assert "Working:" not in message
    files = git(repo, "show", "--name-only", "--format=", "HEAD").splitlines()
    assert sorted(files) == [
        "docs/features/34-build-mode/status.yaml", "src/app.py", "tests/test_app.sh",
    ]  # fmt: skip
    assert git(repo, "status", "--porcelain") == ""
    assert status.load(feature)["build"] == {"batch": 1, "phase": "green", "failed": []}
    assert status.load(feature)["stage"] == "build"
    assert sdlc("commit-check", "--range", "main..HEAD", cwd=repo).returncode == 0


def test_green_refuses_a_failing_gate_and_changes_nothing(feature: Path):
    repo = building(feature, gates=["true", "echo lint broke >&2; exit 4", "true"])
    red_then_code(repo)
    before = git(repo, "rev-parse", "HEAD")
    result = sdlc("batch", "green", "--batch", "1", "--message", "feat(app): set x", cwd=repo)
    assert result.returncode == 1
    assert "exit 4" in result.stderr
    assert "lint broke" in result.stderr
    assert "pre-push checks failed" in result.stderr
    assert git(repo, "rev-parse", "HEAD") == before
    assert status.load(feature)["build"]["phase"] == "red"
    assert (repo / "src" / "app.py").exists()


def test_green_refuses_a_message_outside_the_form_before_doing_anything(feature: Path):
    repo = building(feature)
    red_then_code(repo)
    before = git(repo, "rev-parse", "HEAD")
    result = sdlc("batch", "green", "--batch", "1", "--message", "set x to 2", cwd=repo)
    assert result.returncode == 1
    assert "conventional" in result.stderr
    assert git(repo, "rev-parse", "HEAD") == before


def test_green_with_only_sdlcs_hooks_says_so_and_goes_on(feature: Path):
    from sdlc import githooks

    repo = building(feature)
    hook_config(repo, githooks.render([]))
    git(repo, "commit", "-qam", "chore: no checks\n\nRefs: #34")
    red_then_code(repo)
    result = sdlc("batch", "green", "--batch", "1", "--message", "feat(app): set x", cwd=repo)
    assert result.returncode == 0, result.stderr
    assert "no checks besides sdlc's own" in result.stderr


def test_the_last_batch_moves_the_ticket_to_review(feature: Path):
    repo = building(feature)
    red_then_code(repo)
    out = ok("batch", "green", "--batch", "1", "--message", "feat(app): set x", "--last", cwd=repo)
    assert "stage: review" in out
    assert status.load(feature)["stage"] == "review"


def test_a_batch_with_tests_after_or_none_is_one_plain_commit(feature: Path):
    repo = building(feature)
    before = count(repo)
    (repo / "src" / "app.py").write_text("x = 2\n")
    ok("batch", "green", "--batch", "1", "--message", "docs(app): explain x", cwd=repo)
    assert count(repo) == before + 1


def test_green_with_nothing_to_commit_is_refused(feature: Path):
    repo = building(feature, gates=["true"])
    result = sdlc("batch", "green", "--batch", "1", "--message", "feat(app): nothing", cwd=repo)
    assert result.returncode == 1
    assert "nothing to commit" in result.stderr


def working(repo: Path, name: str) -> None:
    (repo / name).write_text(name)
    git(repo, "add", name)
    git(repo, "commit", "-q", "-m", f"test: wip {name}\n\nWorking: wip\nRefs: #34")


def test_working_commits_on_main_count_as_unpushed(repo: Path):
    git(repo, "update-ref", "refs/remotes/origin/main", git(repo, "rev-parse", "HEAD"))
    working(repo, "a.txt")
    assert build.has_working_commits(repo)
    assert build.working_run(repo) == (1, None)


def test_a_local_mains_working_commit_is_not_the_branchs(repo: Path):
    git(repo, "update-ref", "refs/remotes/origin/main", git(repo, "rev-parse", "HEAD"))
    working(repo, "m.txt")
    git(repo, "switch", "-q", "-c", "34-x")
    (repo / "b.txt").write_text("b")
    git(repo, "add", "b.txt")
    git(repo, "commit", "-q", "-m", "feat: b\n\nRefs: #34")
    assert not build.has_working_commits(repo)
    assert build.working_run(repo) == (0, None)


def test_tidy_folds_several_working_commits(feature: Path):
    repo = building(feature)
    before = count(repo)
    working(repo, "a.txt")
    working(repo, "b.txt")
    git(repo, "commit", "-q", "--allow-empty", "-m", "fixup! test: wip a.txt")
    ok("tidy", "--message", "feat(app): a and b", cwd=repo)
    assert count(repo) == before + 1
    assert sorted(git(repo, "show", "--name-only", "--format=", "HEAD").splitlines()) == [
        "a.txt", "b.txt",
    ]  # fmt: skip


def test_tidy_finds_the_ticket_when_a_tag_shares_the_branchs_name(feature: Path):
    repo = building(feature)
    git(repo, "tag", "34-build-mode")
    working(repo, "a.txt")
    ok("tidy", "--message", "feat(app): a", cwd=repo)
    assert "Refs: #34" in git(repo, "show", "-s", "--format=%B", "HEAD")


def test_tidy_leaves_a_pushed_commit_alone(feature: Path, tmp_path: Path):
    repo = building(feature)
    remote = tmp_path / "remote.git"
    git(tmp_path, "init", "-q", "--bare", str(remote))
    git(repo, "remote", "add", "origin", str(remote))
    working(repo, "a.txt")
    git(repo, "push", "-q", "-u", "origin", "34-build-mode")
    pushed = git(repo, "rev-parse", "HEAD")
    working(repo, "b.txt")
    ok("tidy", "--message", "feat(app): b", cwd=repo)
    assert git(repo, "rev-parse", "HEAD~1") == pushed
    assert git(repo, "show", "--name-only", "--format=", "HEAD").splitlines() == ["b.txt"]


def test_tidy_refuses_when_an_acceptance_commit_sits_among_the_working_ones(feature: Path):
    repo = building(feature)
    working(repo, "a.txt")
    (feature / "plan.md").write_text("# plan, changed\n")
    git(repo, "add", ".")
    git(repo, "commit", "-q", "-m",
        "docs(plan): accept the changed plan\n\nAccepted: plan\nRefs: #34")  # fmt: skip
    kept = git(repo, "rev-parse", "--short", "HEAD")
    working(repo, "b.txt")
    before = git(repo, "rev-parse", "HEAD")
    result = sdlc("tidy", "--message", "feat(app): a and b", cwd=repo)
    assert result.returncode == 1
    assert kept in result.stderr
    assert "accept the changed plan" in result.stderr
    assert git(repo, "rev-parse", "HEAD") == before


def test_a_tidy_whose_commit_fails_is_undone(feature: Path, tmp_path: Path):
    repo = building(feature)
    working(repo, "a.txt")
    before = git(repo, "rev-parse", "HEAD")
    hooks = tmp_path / "failing-hooks"
    hooks.mkdir()
    hook = hooks / "pre-commit"
    hook.write_text("#!/bin/sh\necho hook says no >&2\nexit 1\n")
    hook.chmod(hook.stat().st_mode | stat.S_IEXEC)
    git(repo, "config", "core.hooksPath", str(hooks))
    result = sdlc("tidy", "--message", "feat(app): a", cwd=repo)
    assert result.returncode == 1
    assert "hook says no" in result.stderr
    assert "undone" in result.stderr
    assert git(repo, "rev-parse", "HEAD") == before
    assert git(repo, "status", "--porcelain") == ""


def test_tidy_with_no_working_commits_and_a_clean_tree_is_refused(feature: Path):
    repo = building(feature)
    result = sdlc("tidy", "--message", "feat(app): nothing", cwd=repo)
    assert result.returncode == 1
    assert "nothing to" in result.stderr


@pytest.mark.parametrize(
    ("stage", "skill"),
    [
        ("triage", "triage"),
        ("design", "design"),
        ("build", "build"),
        ("review", "ship"),
    ],
)
def test_next_names_design_skill(feature: Path, gh, stage, skill):
    repo = feature.parents[2]
    data = status.new(issue="34", slug="build-mode", tier=2, reasons=[])
    status.set_stage(data, stage)
    status.save(feature, data)
    out = ok("next", cwd=repo)
    assert f"skill: sdlc:{skill}" in out
    assert f"stage: {stage}" in out


def test_next_at_done_has_nothing_to_run(feature: Path, gh):
    repo = feature.parents[2]
    data = status.new(issue="34", slug="build-mode", tier=1, reasons=[])
    status.set_stage(data, "done")
    status.save(feature, data)
    assert "skill: none" in ok("next", cwd=repo)


def test_next_off_a_ticket_branch_points_at_triage(repo: Path):
    assert "skill: sdlc:triage" in ok("next", cwd=repo)


def test_next_puts_a_stage_the_tier_lacks_right(feature: Path, gh):
    repo = feature.parents[2]
    data = status.new(issue="34", slug="build-mode", tier=0, reasons=[])
    status.set_stage(data, "design")
    status.save(feature, data)
    out = ok("next", cwd=repo)
    assert "stage: build" in out
    assert status.load(feature)["stage"] == "build"


def test_next_rewrites_labels_that_disagree_with_the_file(feature: Path, gh):
    repo = feature.parents[2]
    data = status.new(issue="34", slug="build-mode", tier=2, reasons=[])
    status.set_stage(data, "design")
    status.save(feature, data)
    ok("next", cwd=repo)
    edit = [call for call in gh() if call[:2] == ["issue", "edit"]][0]
    assert edit[edit.index("--add-label") + 1] == "tier:2,stage:design"
    assert edit[edit.index("--remove-label") + 1] == "tier:1,stage:review"


def test_next_names_a_changed_accepted_artifact_first(feature: Path, gh):
    repo = building(feature)
    (feature / "plan.md").write_text("# plan, changed\n")
    out = ok("next", cwd=repo)
    assert "plan.md changed since it was accepted" in out


def at_review(feature: Path, gates: list[str] | None = None, tier: int = 1, reviewed: bool = True) -> Path:
    repo = building(feature, gates=gates or ["true"], tier=tier)
    data = status.load(feature)
    status.set_stage(data, "review")
    status.save(feature, data)
    git(repo, "commit", "-qam", "feat(app): the work\n\nRefs: #34")
    if reviewed:
        ok("review", cwd=repo)
    return repo


def test_ship_commits_the_summary_marks_the_pr_ready_and_finishes(feature: Path, gh):
    repo = at_review(feature)
    (feature / "summary.md").write_text("# Summary\n")
    with (repo / ".git" / "info" / "exclude").open("a") as exclude:
        exclude.write(".sdlc/\n")
    (repo / ".sdlc").mkdir()
    (repo / ".sdlc" / "pr-body.md").write_text("Closes #34\n\n## Testing\nran it\n")
    out = ok("ship", "--pr-body", ".sdlc/pr-body.md", "--no-push", cwd=repo)
    assert "stage: done" in out
    assert "pr: u" in out
    assert status.load(feature)["stage"] == "done"
    message = git(repo, "log", "-1", "--format=%B")
    assert message.splitlines()[0] == "docs: summary of the work"
    files = git(repo, "show", "--name-only", "--format=", "HEAD").splitlines()
    assert sorted(files) == [
        "docs/features/34-build-mode/status.yaml", "docs/features/34-build-mode/summary.md",
    ]  # fmt: skip
    calls = gh()
    assert ["pr", "ready", "34-build-mode"] in calls
    assert any(call[0] == "api" and "PATCH" in call for call in calls)


def test_ship_refuses_an_untracked_pr_body_in_the_repo(feature: Path, gh):
    repo = at_review(feature)
    (feature / "summary.md").write_text("# Summary\n")
    (repo / "pr-body.md").write_text("Closes #34\n")
    result = sdlc("ship", "--pr-body", "pr-body.md", "--no-push", cwd=repo)
    assert result.returncode == 1
    assert "pr-body.md" in result.stderr
    assert status.load(feature)["stage"] == "review"
    assert gh() == []


@pytest.mark.parametrize("content", [None, b"\xff\xfeb\x00"], ids=["missing", "not utf-8"])
def test_ship_refuses_a_pr_body_it_cannot_read(feature: Path, gh, tmp_path_factory, content):
    repo = at_review(feature)
    body = tmp_path_factory.mktemp("body") / "pr-body.md"
    if content is not None:
        body.write_bytes(content)
    (feature / "summary.md").write_text("# Summary\n")
    head = git(repo, "rev-parse", "HEAD")
    result = sdlc("ship", "--pr-body", str(body), "--no-push", cwd=repo)
    assert result.returncode == 1
    assert "pr-body.md" in result.stderr
    assert "can't be read" in result.stderr
    assert "Traceback" not in result.stderr
    assert status.load(feature)["stage"] == "review"
    assert git(repo, "rev-parse", "HEAD") == head
    assert gh() == []


def test_ship_refuses_a_failing_gate(feature: Path, gh):
    repo = at_review(feature, gates=["echo tests broke >&2; exit 2"])
    (feature / "summary.md").write_text("# Summary\n")
    result = sdlc("ship", "--no-push", cwd=repo)
    assert result.returncode == 1
    assert "tests broke" in result.stderr
    assert status.load(feature)["stage"] == "review"
    assert gh() == []


@pytest.mark.parametrize("tier", [1, 2])
def test_ship_needs_the_summary(feature: Path, gh, tier):
    repo = at_review(feature, tier=tier)
    result = sdlc("ship", "--no-push", cwd=repo)
    assert result.returncode == 1
    assert "summary.md" in result.stderr


def test_ship_refuses_before_review(feature: Path, gh):
    repo = building(feature)
    (feature / "summary.md").write_text("# Summary\n")
    result = sdlc("ship", "--no-push", cwd=repo)
    assert result.returncode == 1
    assert "review" in result.stderr


def test_ship_refuses_an_accepted_artifact_that_changed(feature: Path, gh):
    repo = at_review(feature)
    (feature / "summary.md").write_text("# Summary\n")
    (feature / "plan.md").write_text("# plan, changed\n")
    result = sdlc("ship", "--no-push", cwd=repo)
    assert result.returncode == 1
    assert "plan.md" in result.stderr
    assert "accepted" in result.stderr


def test_ship_refuses_working_commits(feature: Path, gh):
    repo = at_review(feature)
    working(repo, "a.txt")
    (feature / "summary.md").write_text("# Summary\n")
    result = sdlc("ship", "--no-push", cwd=repo)
    assert result.returncode == 1
    assert "working commit" in result.stderr


def test_ship_goes_on_when_github_is_unreachable(feature: Path, monkeypatch, tmp_path: Path):
    repo = at_review(feature)
    (feature / "summary.md").write_text("# Summary\n")
    empty = tmp_path / "empty-bin"
    empty.mkdir()
    git_dir = str(Path(subprocess.run(["which", "git"], capture_output=True, text=True).stdout
                       .strip()).parent)  # fmt: skip
    path = os.pathsep.join([str(empty), git_dir, "/usr/bin", "/bin"])
    env = {**os.environ, "PATH": path}
    (empty / "gh").write_text("#!/bin/sh\necho offline >&2\nexit 1\n")
    (empty / "gh").chmod(0o755)
    (empty / "prek").write_text(FAKE_HOOK_TOOL)
    (empty / "prek").chmod(0o755)
    result = subprocess.run(
        [sys.executable, str(SDLC), "ship", "--no-push"], cwd=repo, capture_output=True, text=True,
        env=env,
    )  # fmt: skip
    assert result.returncode == 0, result.stderr
    assert status.load(feature)["stage"] == "done"
    assert "offline" in result.stderr


def test_ship_puts_the_status_back_when_its_commit_fails(feature: Path, gh, tmp_path: Path):
    repo = at_review(feature)
    remote = tmp_path / "remote.git"
    git(tmp_path, "init", "-q", "--bare", str(remote))
    git(repo, "remote", "add", "origin", str(remote))
    git(repo, "push", "-q", "-u", "origin", "34-build-mode")
    (feature / "summary.md").write_text("# Summary\n")
    head, before = git(repo, "rev-parse", "HEAD"), (feature / "status.yaml").read_bytes()
    hook = tmp_path / "no-hooks" / "pre-commit"
    hook.parent.mkdir()
    hook.write_text("#!/bin/sh\necho hook says no >&2\nexit 1\n")
    hook.chmod(0o755)
    result = sdlc("ship", cwd=repo)
    assert result.returncode == 1
    assert "hook says no" in result.stderr
    assert (feature / "status.yaml").read_bytes() == before
    assert (feature / "summary.md").read_text() == "# Summary\n"
    assert git(repo, "diff", "--cached", "--name-only") == ""
    assert git(repo, "rev-parse", "HEAD") == head
    assert git(remote, "rev-parse", "34-build-mode") == head
    assert gh() == []
    hook.unlink()
    ok("ship", cwd=repo)
    assert status.load(feature)["stage"] == "done"
    assert git(remote, "rev-parse", "34-build-mode") == git(repo, "rev-parse", "HEAD") != head


def test_ship_puts_the_status_back_when_the_index_is_locked(feature: Path, gh):
    repo = at_review(feature)
    (feature / "summary.md").write_text("# Summary\n")
    before = (feature / "status.yaml").read_bytes()
    lock = repo / ".git" / "index.lock"
    lock.write_text("")
    result = sdlc("ship", "--no-push", cwd=repo)
    assert result.returncode == 1
    assert "index.lock" in result.stderr
    assert (feature / "status.yaml").read_bytes() == before
    lock.unlink()
    ok("ship", "--no-push", cwd=repo)
    assert status.load(feature)["stage"] == "done"


@pytest.fixture
def interrupted_ship(feature: Path, gh, monkeypatch):
    """Ship in this process, interrupted as its commit starts or just after it is made."""

    def run(committed: bool) -> Path:
        repo = at_review(feature)
        (feature / "summary.md").write_text("# Summary\n")
        commit = accept.commit

        def interrupt(*args):
            if committed:
                commit(*args)
            else:  # git was stopped in a commit hook, after the files were staged
                git(repo, "add", "--", str(feature))
            raise KeyboardInterrupt

        monkeypatch.setattr(accept, "commit", interrupt)
        monkeypatch.chdir(repo)
        with pytest.raises(KeyboardInterrupt):
            cli.main(["ship", "--no-push"])
        return repo

    return run


def test_ship_interrupted_before_its_commit_puts_the_status_back(feature: Path, interrupted_ship):
    repo = interrupted_ship(committed=False)
    assert status.load(feature)["stage"] == "review"
    assert git(repo, "diff", "--cached", "--name-only") == ""
    assert git(repo, "status", "--porcelain", "--", str(feature / "status.yaml")) == ""


def test_ship_puts_the_status_back_when_another_commit_lands_as_its_own_fails(feature: Path, gh, tmp_path: Path):
    repo = at_review(feature)
    (feature / "summary.md").write_text("# Summary\n")
    before = (feature / "status.yaml").read_bytes()
    hook = tmp_path / "no-hooks" / "pre-commit"
    hook.parent.mkdir()
    hook.write_text(
        "#!/bin/sh\n"
        "git update-ref HEAD $(git commit-tree -p HEAD -m 'chore: other' 'HEAD^{tree}')\n"
        "echo hook says no >&2\nexit 1\n"
    )
    hook.chmod(0o755)
    result = sdlc("ship", "--no-push", cwd=repo)
    assert result.returncode == 1
    assert "hook says no" in result.stderr
    assert git(repo, "log", "-1", "--format=%s") == "chore: other"
    assert (feature / "status.yaml").read_bytes() == before
    assert git(repo, "diff", "--cached", "--name-only") == ""


def test_ship_puts_the_status_back_when_the_last_commit_already_says_done(feature: Path, gh, tmp_path: Path):
    repo = at_review(feature)
    (feature / "summary.md").write_text("# Summary\n")
    before = (feature / "status.yaml").read_bytes()
    ok("ship", "--no-push", cwd=repo)
    (feature / "status.yaml").write_bytes(before)
    hook = tmp_path / "no-hooks" / "pre-commit"
    hook.parent.mkdir()
    hook.write_text("#!/bin/sh\nexit 1\n")
    hook.chmod(0o755)
    assert sdlc("ship", "--no-push", cwd=repo).returncode == 1
    assert (feature / "status.yaml").read_bytes() == before


def test_ship_interrupted_after_its_commit_stays_done(feature: Path, interrupted_ship):
    repo = interrupted_ship(committed=True)
    assert status.load(feature)["stage"] == "done"
    assert git(repo, "status", "--porcelain") == ""


def hook_script(path: Path, body: str) -> Path:
    path.parent.mkdir(exist_ok=True)
    path.write_text(f"#!/bin/sh\n{body}")
    path.chmod(0o755)
    return path


ADD_A_COMMIT = "git update-ref HEAD $(git commit-tree -p HEAD -m 'chore: other' 'HEAD^{tree}')\n"


def with_remote(repo: Path, tmp_path: Path) -> Path:
    """A bare `origin` that has the ticket's branch."""
    remote = tmp_path / "remote.git"
    git(tmp_path, "init", "-q", "--bare", str(remote))
    git(repo, "remote", "add", "origin", str(remote))
    git(repo, "push", "-q", "-u", "origin", "34-build-mode")
    return remote


def fail_after_push(tmp_path: Path, then: str = "") -> None:
    """A `git` that pushes, runs `then`, and reports that the push failed."""
    real = shutil.which("git")
    hook_script(
        tmp_path / "fake-bin" / "git",
        f'if [ "$1" = push ]; then "{real}" "$@"; {then} echo the line dropped >&2; exit 1; fi\nexec "{real}" "$@"\n',
    )


def test_ship_pushes_the_branch_when_a_tag_shares_its_name(feature: Path, gh, tmp_path: Path):
    repo = at_review(feature)
    remote = with_remote(repo, tmp_path)
    git(repo, "tag", "34-build-mode")
    git(repo, "config", "--unset", "branch.34-build-mode.merge")
    (feature / "summary.md").write_text("# Summary\n")
    assert "shipped" in ok("ship", cwd=repo)
    tip = git(repo, "rev-parse", "HEAD")
    assert git(remote, "for-each-ref", "--format=%(objectname) %(refname)") == f"{tip} refs/heads/34-build-mode"
    assert git(repo, "config", "branch.34-build-mode.merge") == "refs/heads/34-build-mode"
    assert ["pr", "ready", "34-build-mode"] in gh()


def test_ship_is_undone_when_its_push_fails(feature: Path, gh, tmp_path: Path):
    repo = at_review(feature)
    remote = with_remote(repo, tmp_path)
    (feature / "summary.md").write_text("# Summary\n")
    (tmp_path / "pr-body.md").write_text("the work")
    head, before = git(repo, "rev-parse", "HEAD"), (feature / "status.yaml").read_bytes()
    hook = hook_script(remote / "hooks" / "pre-receive", "echo remote says no >&2\nexit 1\n")
    result = sdlc("ship", "--pr-body", str(tmp_path / "pr-body.md"), cwd=repo)
    assert result.returncode == 1
    assert "remote says no" in result.stderr
    assert "run `sdlc ship` again" in result.stderr
    assert "couldn't be checked" not in result.stderr
    assert result.stdout == ""
    assert gh() == []
    assert git(repo, "rev-parse", "HEAD") == git(remote, "rev-parse", "34-build-mode") == head
    assert (feature / "status.yaml").read_bytes() == before
    assert (feature / "summary.md").read_text() == "# Summary\n"
    assert git(repo, "diff", "--cached", "--name-only") == ""
    hook.unlink()
    out = ok("ship", "--pr-body", str(tmp_path / "pr-body.md"), cwd=repo)
    assert "shipped" in out
    assert status.load(feature)["stage"] == "done"
    assert git(remote, "rev-parse", "34-build-mode") == git(repo, "rev-parse", "HEAD") != head
    assert ["pr", "ready", "34-build-mode"] in gh()


@pytest.mark.parametrize("past", [False, True])
def test_ship_goes_on_when_the_push_landed_despite_its_failure(feature: Path, gh, tmp_path: Path, past):
    repo = at_review(feature)
    remote = with_remote(repo, tmp_path)
    (feature / "summary.md").write_text("# Summary\n")
    at = f'git -C "{remote}"'
    commit = "commit-tree -p 34-build-mode -m 'chore: other' '34-build-mode^{tree}'"
    new = f"$({at} -c user.name=T -c user.email=t@e.invalid {commit})"
    fail_after_push(tmp_path, f"{at} update-ref refs/heads/34-build-mode {new};" if past else "")
    result = sdlc("ship", cwd=repo)
    assert result.returncode == 0, result.stderr
    assert "the line dropped" in result.stderr
    assert "the remote has the commit" in result.stderr
    assert "shipped" in result.stdout
    assert status.load(feature)["stage"] == "done"
    tip = "34-build-mode^" if past else "34-build-mode"
    assert git(remote, "rev-parse", tip) == git(repo, "rev-parse", "HEAD")
    assert ["pr", "ready", "34-build-mode"] in gh()


@pytest.mark.parametrize("hook", ["post-commit", "pre-push"])
def test_ship_removes_no_commit_when_another_is_on_top_of_its_own(feature: Path, gh, tmp_path: Path, hook):
    repo = at_review(feature)
    remote = with_remote(repo, tmp_path)
    (feature / "summary.md").write_text("# Summary\n")
    head = git(repo, "rev-parse", "HEAD")
    hook_script(remote / "hooks" / "pre-receive", "exit 1\n")
    hook_script(tmp_path / "no-hooks" / hook, ADD_A_COMMIT + ("exit 1\n" if hook == "pre-push" else ""))
    result = sdlc("ship", cwd=repo)
    assert result.returncode == 1
    assert "couldn't be undone" in result.stderr
    assert "git push -u origin refs/heads/34-build-mode" in result.stderr
    assert result.stdout == ""
    assert git(repo, "log", "-1", "--format=%s") == "chore: other"
    assert git(repo, "log", "-1", "--format=%s", "HEAD^") == "docs: summary of the work"
    assert git(repo, "rev-parse", "HEAD~2") == head
    assert status.load(feature)["stage"] == "done"
    assert git(repo, "status", "--porcelain") == ""
    assert gh() == []


def test_ship_is_undone_when_the_remote_cannot_be_reached(feature: Path, gh, tmp_path: Path):
    repo = at_review(feature)
    git(repo, "remote", "add", "origin", str(tmp_path / "nowhere.git"))
    (feature / "summary.md").write_text("# Summary\n")
    head, before = git(repo, "rev-parse", "HEAD"), (feature / "status.yaml").read_bytes()
    result = sdlc("ship", cwd=repo)
    assert result.returncode == 1
    assert "couldn't be checked" in result.stderr
    assert result.stdout == ""
    assert git(repo, "rev-parse", "HEAD") == head
    assert (feature / "status.yaml").read_bytes() == before
    assert (feature / "summary.md").read_text() == "# Summary\n"
    assert git(repo, "diff", "--cached", "--name-only") == ""
    assert gh() == []


def test_ship_names_the_failing_pre_push_check(feature: Path, gh, tmp_path: Path):
    repo = at_review(feature)
    with_remote(repo, tmp_path)
    (feature / "summary.md").write_text("# Summary\n")
    hook_script(tmp_path / "no-hooks" / "pre-push", "echo ruff found 2 errors\nexit 1\n")
    result = sdlc("ship", cwd=repo)
    assert result.returncode == 1
    assert "ruff found 2 errors" in result.stderr


def test_ship_is_undone_when_the_failed_push_prints_bytes_that_are_not_utf8(feature: Path, gh, tmp_path: Path):
    repo = at_review(feature)
    with_remote(repo, tmp_path)
    (feature / "summary.md").write_text("# Summary\n")
    head = git(repo, "rev-parse", "HEAD")
    hook_script(tmp_path / "no-hooks" / "pre-push", "printf 'caf\\351' >&2\nexit 1\n")
    result = sdlc("ship", cwd=repo)
    assert result.returncode == 1
    assert "The ship was undone" in result.stderr
    assert git(repo, "rev-parse", "HEAD") == head
    assert status.load(feature)["stage"] == "review"


def test_ship_is_undone_when_a_hook_already_removed_its_commit(feature: Path, gh, tmp_path: Path):
    repo = at_review(feature)
    with_remote(repo, tmp_path)
    (feature / "summary.md").write_text("# Summary\n")
    head = git(repo, "rev-parse", "HEAD")
    hook_script(tmp_path / "no-hooks" / "pre-push", "git reset -q --soft HEAD^\nexit 1\n")
    result = sdlc("ship", cwd=repo)
    assert result.returncode == 1
    assert "The ship was undone" in result.stderr
    assert git(repo, "rev-parse", "HEAD") == head
    assert status.load(feature)["stage"] == "review"
    assert git(repo, "diff", "--cached", "--name-only") == ""


def test_ship_touches_no_other_branch_when_it_was_switched_during_the_push(feature: Path, gh, tmp_path: Path):
    repo = at_review(feature)
    with_remote(repo, tmp_path)
    (feature / "summary.md").write_text("# Summary\n")
    hook_script(tmp_path / "no-hooks" / "pre-push", "git switch -q -c other\nexit 1\n")
    result = sdlc("ship", cwd=repo)
    assert result.returncode == 1
    assert "couldn't be undone" in result.stderr
    assert git(repo, "rev-parse", "other") == git(repo, "rev-parse", "34-build-mode")
    assert git(repo, "status", "--porcelain") == ""
    assert gh() == []


def test_ship_is_sure_the_push_did_not_land_when_the_remote_lacks_the_branch(feature: Path, gh, tmp_path: Path):
    repo = at_review(feature)
    remote = with_remote(repo, tmp_path)
    git(remote, "update-ref", "-d", "refs/heads/34-build-mode")
    (feature / "summary.md").write_text("# Summary\n")
    hook_script(remote / "hooks" / "pre-receive", "exit 1\n")
    result = sdlc("ship", cwd=repo)
    assert result.returncode == 1
    assert "couldn't be checked" not in result.stderr


def test_ship_is_unsure_when_there_is_no_remote(feature: Path, gh):
    repo = at_review(feature)
    (feature / "summary.md").write_text("# Summary\n")
    result = sdlc("ship", cwd=repo)
    assert result.returncode == 1
    assert "couldn't be checked" in result.stderr
    assert status.load(feature)["stage"] == "review"


@pytest.mark.parametrize("fetch_works", [False, True])
def test_ship_is_undone_when_the_remote_has_moved_on_without_its_commit(feature: Path, gh, tmp_path: Path, fetch_works):
    repo = at_review(feature)
    remote = with_remote(repo, tmp_path)
    (feature / "summary.md").write_text("# Summary\n")
    head = git(repo, "rev-parse", "HEAD")
    who = ("-c", "user.name=T", "-c", "user.email=t@e.invalid")
    other = git(remote, *who, "commit-tree", "-p", head, "-m", "chore: other", "34-build-mode^{tree}")
    git(remote, "update-ref", "refs/heads/34-build-mode", other)
    if not fetch_works:
        real = shutil.which("git")
        hook_script(tmp_path / "fake-bin" / "git", f'[ "$1" = fetch ] && exit 1\nexec "{real}" "$@"\n')
    result = sdlc("ship", cwd=repo)
    assert result.returncode == 1
    assert "The ship was undone" in result.stderr
    assert ("couldn't be checked" in result.stderr) is not fetch_works
    assert git(repo, "rev-parse", "HEAD") == head


def test_ship_needs_no_fetch_to_know_a_rejected_push_did_not_land(feature: Path, gh, tmp_path: Path):
    repo = at_review(feature)
    remote = with_remote(repo, tmp_path)
    (feature / "summary.md").write_text("# Summary\n")
    hook_script(remote / "hooks" / "pre-receive", "exit 1\n")
    real = shutil.which("git")
    hook_script(tmp_path / "fake-bin" / "git", f'[ "$1" = fetch ] && exit 1\nexec "{real}" "$@"\n')
    result = sdlc("ship", cwd=repo)
    assert result.returncode == 1
    assert "couldn't be checked" not in result.stderr


def test_ship_is_undone_when_its_commit_and_the_one_on_top_were_already_removed(feature: Path, gh, tmp_path: Path):
    repo = at_review(feature)
    with_remote(repo, tmp_path)
    (feature / "summary.md").write_text("# Summary\n")
    head = git(repo, "rev-parse", "HEAD")
    hook_script(tmp_path / "no-hooks" / "post-commit", ADD_A_COMMIT)
    hook_script(tmp_path / "no-hooks" / "pre-push", "git reset -q --soft HEAD~2\nexit 1\n")
    result = sdlc("ship", cwd=repo)
    assert result.returncode == 1
    assert "The ship was undone" in result.stderr
    assert git(repo, "rev-parse", "HEAD") == head
    assert status.load(feature)["stage"] == "review"


def test_ship_shows_only_the_end_of_a_long_push_failure(feature: Path, gh, tmp_path: Path):
    repo = at_review(feature)
    with_remote(repo, tmp_path)
    (feature / "summary.md").write_text("# Summary\n")
    hook_script(tmp_path / "no-hooks" / "pre-push", "seq 1 20000\necho the last line\nexit 1\n")
    result = sdlc("ship", cwd=repo)
    assert "the last line" in result.stderr
    assert len(result.stderr) < build.TAIL + 1000


@pytest.mark.parametrize("removed", [False, True])
def test_ship_interrupted_in_its_undo_agrees_with_head(feature: Path, gh, tmp_path: Path, monkeypatch, removed):
    repo = at_review(feature)
    remote = with_remote(repo, tmp_path)
    (feature / "summary.md").write_text("# Summary\n")
    head = git(repo, "rev-parse", "HEAD")
    hook_script(remote / "hooks" / "pre-receive", "exit 1\n")
    run = build.git

    def interrupt(root, *args):
        if args[0] != "update-ref":
            return run(root, *args)
        if removed:
            run(root, *args)
        raise KeyboardInterrupt

    monkeypatch.setattr(build, "git", interrupt)
    monkeypatch.chdir(repo)
    with pytest.raises(KeyboardInterrupt):
        cli.main(["ship"])
    assert (git(repo, "rev-parse", "HEAD") == head) is removed
    assert status.load(feature)["stage"] == ("review" if removed else "done")
    assert gh() == []


def test_ship_pushes_and_goes_on_when_only_github_fails(feature: Path, gh, tmp_path: Path):
    repo = at_review(feature)
    remote = with_remote(repo, tmp_path)
    (feature / "summary.md").write_text("# Summary\n")
    hook_script(tmp_path / "fake-bin" / "gh", "echo offline >&2\nexit 1\n")
    result = sdlc("ship", cwd=repo)
    assert result.returncode == 0
    assert "offline" in result.stderr
    assert status.load(feature)["stage"] == "done"
    assert git(remote, "rev-parse", "34-build-mode") == git(repo, "rev-parse", "HEAD")


def test_the_ship_skill_says_what_a_failed_push_does():
    text = (ROOT / "skills" / "ship" / "SKILL.md").read_text()
    section = text.split("## 4. Ship")[1].split("## 5.")[0]
    assert "If the push fails" in section
    for words in ("back at `review`", "run it again", "non-fast-forward", "authentication", "by hand", "aside"):
        assert words in section, words


def test_every_stage_of_every_tier_leads_somewhere():
    for tier in range(status.MAX_TIER + 1):
        for stage in tiers.stages_for(tier):
            assert stage in status.STAGES
