import subprocess
import sys
from pathlib import Path

import pytest

from sdlc import config, status, worktree
from tests.conftest import git

ROOT = Path(__file__).resolve().parent.parent
SDLC = ROOT / "bin" / "sdlc"


def cfg(mode: str, **over):
    out = config.load("/nonexistent")
    out["worktrees"] = {"mode": mode, "dir": "../{repo}-worktrees", "setup": [], **over}
    return out


def on_other_ticket(repo: Path, stage: str) -> None:
    git(repo, "switch", "-q", "-c", "12-other")
    folder = repo / "docs" / "features" / "12-other"
    folder.mkdir(parents=True)
    data = status.new(issue="12", slug="other", tier=1, reasons=[])
    status.set_stage(data, stage)
    status.save(folder, data)
    git(repo, "add", ".")
    git(repo, "commit", "-q", "-m", "docs: other")


@pytest.mark.parametrize("state", ["clean", "dirty", "busy"])
def test_never_always_uses_the_main_checkout(repo: Path, state):
    if state == "dirty":
        (repo / "x.txt").write_text("x")
    if state == "busy":
        on_other_ticket(repo, "build")
    assert not worktree.decide(repo, cfg("never")).use_worktree


@pytest.mark.parametrize("state", ["clean", "dirty", "busy"])
def test_always_always_uses_a_worktree(repo: Path, state):
    if state == "dirty":
        (repo / "x.txt").write_text("x")
    if state == "busy":
        on_other_ticket(repo, "build")
    assert worktree.decide(repo, cfg("always")).use_worktree


def test_when_busy_uses_the_checkout_when_it_is_clean_and_free(repo: Path):
    choice = worktree.decide(repo, cfg("when-busy"))
    assert not choice.use_worktree
    assert "clean" in choice.reason


def test_when_busy_uses_a_worktree_when_the_checkout_is_dirty(repo: Path):
    (repo / "x.txt").write_text("x")
    choice = worktree.decide(repo, cfg("when-busy"))
    assert choice.use_worktree
    assert "uncommitted" in choice.reason


def test_when_busy_uses_a_worktree_when_another_ticket_is_unfinished(repo: Path):
    on_other_ticket(repo, "build")
    choice = worktree.decide(repo, cfg("when-busy"))
    assert choice.use_worktree
    assert "12-other" in choice.reason


def test_when_busy_sees_the_ticket_when_a_tag_shares_the_branchs_name(repo: Path):
    on_other_ticket(repo, "build")
    git(repo, "tag", "12-other")
    choice = worktree.decide(repo, cfg("when-busy"))
    assert choice.use_worktree
    assert "`12-other`" in choice.reason


def test_when_busy_uses_the_checkout_when_the_other_ticket_is_done(repo: Path):
    on_other_ticket(repo, "done")
    assert not worktree.decide(repo, cfg("when-busy")).use_worktree


def test_the_worktree_sits_beside_the_repo(repo: Path):
    path = worktree.path_for(repo, cfg("always"), "34-build-mode")
    assert path == repo.parent / "repo-worktrees" / "34-build-mode"


def test_the_path_is_named_after_the_main_checkout_even_from_a_worktree(repo: Path):
    first = worktree.create(repo, cfg("always"), "34-build-mode", base="main")
    path = worktree.path_for(first, cfg("always"), "35-next")
    assert path == repo.parent / "repo-worktrees" / "35-next"


def test_create_makes_the_branch_in_a_worktree_and_runs_setup(repo: Path):
    (repo / ".env").write_text("KEY=1\n")
    settings = cfg("always", setup=["cp {main}/.env .env", "touch installed"])
    path = worktree.create(repo, settings, "34-build-mode", base="main")
    assert git(path, "rev-parse", "--abbrev-ref", "HEAD") == "34-build-mode"
    assert (path / ".env").read_text() == "KEY=1\n"
    assert (path / "installed").exists()
    assert git(repo, "rev-parse", "--abbrev-ref", "HEAD") == "main"


def test_a_failing_setup_command_reports_and_leaves_the_worktree(repo: Path):
    settings = cfg("always", setup=["touch first", "echo broke >&2; exit 3", "touch never"])
    with pytest.raises(worktree.WorktreeError) as caught:
        worktree.create(repo, settings, "34-build-mode", base="main")
    message = str(caught.value)
    assert "exit 3" in message or "broke" in message
    path = repo.parent / "repo-worktrees" / "34-build-mode"
    assert message.count(str(path)) >= 1
    assert (path / "first").exists()
    assert not (path / "never").exists()


def test_a_branch_that_exists_is_refused(repo: Path):
    git(repo, "branch", "34-build-mode")
    with pytest.raises(worktree.WorktreeError, match="34-build-mode"):
        worktree.create(repo, cfg("always"), "34-build-mode", base="main")


def sdlc(*args: str, cwd: Path):
    return subprocess.run([sys.executable, str(SDLC), *args], cwd=cwd, capture_output=True, text=True)


def test_start_in_the_main_checkout_makes_branch_folder_and_status(repo: Path):
    result = sdlc(
        "start",
        "--ticket",
        "34",
        "--slug",
        "build-mode",
        "--tier",
        "2",
        "--reason",
        "new behaviour",
        "--reason",
        "one package",
        cwd=repo,
    )
    assert result.returncode == 0, result.stderr
    assert git(repo, "rev-parse", "--abbrev-ref", "HEAD") == "34-build-mode"
    folder = repo / "docs" / "features" / "34-build-mode"
    data = status.load(folder)
    assert data["tier"] == 2
    assert data["tier_reasons"] == ["new behaviour", "one package"]
    assert data["stage"] == "design"
    assert str(folder) in result.stdout


@pytest.mark.parametrize(("tier", "stage"), [(0, "build"), (1, "design"), (2, "design")])
def test_start_leaves_tier_one_and_two_at_design(repo: Path, tier, stage):
    sdlc("start", "--ticket", "34", "--slug", "x", "--tier", str(tier), cwd=repo)
    assert status.load(repo / "docs" / "features" / "34-x")["stage"] == stage


def test_start_in_a_worktree_when_the_policy_says_so(repo: Path):
    (repo / ".claude").mkdir()
    (repo / ".claude" / "sdlc.yaml").write_text("worktrees:\n  mode: always\n")
    git(repo, "add", ".")
    git(repo, "commit", "-q", "-m", "chore: settings")
    result = sdlc("start", "--ticket", "34", "--slug", "build-mode", "--tier", "2", cwd=repo)
    assert result.returncode == 0, result.stderr
    tree = repo.parent / "repo-worktrees" / "34-build-mode"
    assert status.load(tree / "docs" / "features" / "34-build-mode")["tier"] == 2
    assert git(repo, "rev-parse", "--abbrev-ref", "HEAD") == "main"
    assert str(tree) in result.stdout
    assert "open a session there" in result.stdout


def test_start_refuses_a_ticket_that_does_not_match_the_pattern(repo: Path):
    result = sdlc("start", "--ticket", "PROJ-1", "--slug", "x", "--tier", "1", cwd=repo)
    assert result.returncode == 1
    assert "ticket_pattern" in result.stderr


def test_start_refuses_a_slug_that_is_not_kebab_case(repo: Path):
    result = sdlc("start", "--ticket", "34", "--slug", "Build Mode", "--tier", "1", cwd=repo)
    assert result.returncode == 1
    assert "slug" in result.stderr


def test_start_refuses_a_ticket_that_already_has_a_folder(feature: Path):
    repo = feature.parents[2]
    git(repo, "add", ".")
    git(repo, "commit", "-q", "-m", "docs: status")
    git(repo, "switch", "-q", "main")
    git(repo, "merge", "-q", "34-build-mode")
    result = sdlc("start", "--ticket", "34", "--slug", "again", "--tier", "1", cwd=repo)
    assert result.returncode == 1
    assert "34-build-mode" in result.stderr


def settings(repo: Path, text: str) -> None:
    (repo / ".claude").mkdir(exist_ok=True)
    (repo / ".claude" / "sdlc.yaml").write_text(text)


def made_nothing(repo: Path) -> bool:
    return not git(repo, "branch", "--list", "34-x") and not (repo / "docs" / "features").exists()


def test_start_with_the_setting_on_checks_the_issue_is_open(repo: Path, gh):
    settings(repo, "require_ticket: true\n")
    result = sdlc("start", "--ticket", "34", "--slug", "x", "--tier", "0", cwd=repo)
    assert result.returncode == 0, result.stderr
    assert git(repo, "rev-parse", "--abbrev-ref", "HEAD") == "34-x"
    assert [call[:3] for call in gh()] == [["issue", "view", "34"]]


def test_start_refuses_a_closed_issue(repo: Path, gh, monkeypatch):
    settings(repo, "require_ticket: true\n")
    monkeypatch.setenv("FAKE_GH_ISSUE_STATE", "CLOSED")
    result = sdlc("start", "--ticket", "34", "--slug", "x", "--tier", "1", cwd=repo)
    assert result.returncode == 1
    assert "closed" in result.stderr
    assert made_nothing(repo)


@pytest.mark.parametrize(("name", "value"), [("FAKE_GH_FAIL", "1"), ("FAKE_GH_ISSUE_RAW", "not json")])
def test_start_refuses_when_the_tracker_cant_confirm_the_issue(repo: Path, gh, monkeypatch, name, value):
    settings(repo, "require_ticket: true\n")
    monkeypatch.setenv(name, value)
    result = sdlc("start", "--ticket", "34", "--slug", "x", "--tier", "1", cwd=repo)
    assert result.returncode == 1
    assert "could not confirm that issue 34 is open" in result.stderr
    assert made_nothing(repo)


def test_start_with_the_setting_off_makes_no_tracker_call(repo: Path, gh):
    result = sdlc("start", "--ticket", "34", "--slug", "x", "--tier", "0", cwd=repo)
    assert result.returncode == 0, result.stderr
    assert gh() == []


def test_start_skips_the_check_for_a_tracker_with_no_implementation(repo: Path, gh):
    settings(repo, "require_ticket: true\ntracker: jira\nticket_pattern: '[A-Z]+-\\d+'\n")
    result = sdlc("start", "--ticket", "PROJ-12", "--slug", "x", "--tier", "0", cwd=repo)
    assert result.returncode == 0, result.stderr
    assert "has no implementation" in result.stderr
    assert gh() == []


def test_start_refuses_a_bad_tier_before_asking_the_tracker(repo: Path, gh):
    settings(repo, "require_ticket: true\n")
    result = sdlc("start", "--ticket", "34", "--slug", "x", "--tier", "9", cwd=repo)
    assert result.returncode == 1
    assert "tier" in result.stderr
    assert gh() == []
    assert made_nothing(repo)


def test_the_tier_command_applies_the_hard_rules(repo: Path):
    (repo / ".claude").mkdir()
    (repo / ".claude" / "sdlc.yaml").write_text('tier_rules:\n  - {paths: ["schemas/**"], min_tier: 3}\n')
    result = sdlc("tier", "--rubric", "1", "--path", "schemas/part.py", cwd=repo)
    assert result.returncode == 0, result.stderr
    assert result.stdout.splitlines()[0] == "tier: 2"
    assert "schemas/**" in result.stdout
    plain = sdlc("tier", "--rubric", "1", "--path", "src/a.py", cwd=repo)
    assert plain.stdout.splitlines()[0] == "tier: 1"


def start(repo: Path, *extra: str):
    return sdlc("start", "--ticket", "34", "--slug", "x", "--tier", "1", *extra, cwd=repo)


def stale_clone(tmp_path: Path, repo: Path, settings: str = "") -> str:
    """Make `repo` a clone whose local main is one commit behind the remote. Returns the remote's tip."""
    git(tmp_path, "init", "-q", "--bare", "-b", "main", "remote.git")
    remote = str(tmp_path / "remote.git")
    if settings:
        (repo / ".claude").mkdir()
        (repo / ".claude" / "sdlc.yaml").write_text(settings)
        git(repo, "add", ".")
        git(repo, "commit", "-q", "-m", "chore: settings")
    git(repo, "remote", "add", "origin", remote)
    git(repo, "push", "-q", "origin", "main")
    other = tmp_path / "other"
    git(tmp_path, "clone", "-q", remote, str(other))
    git(other, "config", "user.email", "test@example.invalid")
    git(other, "config", "user.name", "Test")
    git(other, "config", "commit.gpgsign", "false")
    git(other, "config", "core.hooksPath", str(tmp_path / "no-hooks"))
    (other / "new.txt").write_text("new\n")
    git(other, "add", ".")
    git(other, "commit", "-q", "-m", "chore: newer")
    git(other, "push", "-q", "origin", "main")
    return git(other, "rev-parse", "HEAD")


def upstream(repo: Path, branch: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "rev-parse", "--abbrev-ref", f"{branch}@{{upstream}}"],
        cwd=repo,
        capture_output=True,
        text=True,
    )


def test_start_branches_from_the_fetched_origin_main(tmp_path: Path, repo: Path):
    tip = stale_clone(tmp_path, repo)
    result = start(repo)
    assert result.returncode == 0, result.stderr
    assert git(repo, "rev-parse", "HEAD") == tip
    assert git(repo, "rev-parse", "refs/remotes/origin/main") == tip
    assert git(repo, "merge-base", "--is-ancestor", "refs/remotes/origin/main", "HEAD") == ""
    assert git(repo, "rev-parse", "main") != tip


def test_start_leaves_no_upstream_until_the_first_push(tmp_path: Path, repo: Path):
    tip = stale_clone(tmp_path, repo)
    assert start(repo).returncode == 0
    assert git(repo, "rev-parse", "34-x") == tip
    assert upstream(repo, "34-x").returncode != 0


def test_start_in_a_worktree_also_branches_from_origin_main(tmp_path: Path, repo: Path):
    tip = stale_clone(tmp_path, repo, settings="worktrees:\n  mode: always\n")
    result = start(repo)
    assert result.returncode == 0, result.stderr
    assert git(repo, "rev-parse", "34-x") == tip
    assert upstream(repo, "34-x").returncode != 0


def test_start_without_a_remote_branches_from_local_main(repo: Path):
    result = start(repo)
    assert result.returncode == 0, result.stderr
    assert git(repo, "rev-parse", "HEAD") == git(repo, "rev-parse", "main")
    assert "warning" not in result.stderr


def tag_then_commit(repo: Path, tag: str) -> str:
    """Tag the tip, add a commit on top, and return the new tip."""
    git(repo, "tag", tag)
    git(repo, "commit", "-q", "--allow-empty", "-m", "chore: newer")
    return git(repo, "rev-parse", "HEAD")


@pytest.mark.parametrize("mode", ["never", "always"])
def test_start_from_a_branch_that_shares_its_name_with_a_tag(repo: Path, mode):
    (repo / ".claude").mkdir()
    (repo / ".claude" / "sdlc.yaml").write_text(f"worktrees:\n  mode: {mode}\n")
    git(repo, "add", ".")
    git(repo, "commit", "-q", "-m", "chore: settings")
    git(repo, "branch", "-m", "main", "trunk")
    tip = tag_then_commit(repo, "trunk")
    result = start(repo)
    assert result.returncode == 0, result.stderr
    assert git(repo, "rev-parse", "refs/heads/34-x") == tip
    assert "branch: 34-x (from trunk)" in result.stdout


@pytest.mark.parametrize("extra", [("--base", "trunk"), ()])
def test_start_prefers_the_branch_when_a_tag_shares_the_bases_name(repo: Path, extra):
    base = extra[1] if extra else "main"
    if extra:
        git(repo, "switch", "-q", "-c", base)
    tip = tag_then_commit(repo, base)
    git(repo, "switch", "-q", "--detach", "HEAD~1")
    result = start(repo, *extra)
    assert result.returncode == 0, result.stderr
    assert git(repo, "rev-parse", "HEAD") == tip
    assert f"branch: 34-x (from {base})" in result.stdout


def test_start_from_a_tag_still_works(repo: Path):
    tip = tag_then_commit(repo, "v1")
    result = start(repo, "--base", "v1")
    assert result.returncode == 0, result.stderr
    assert git(repo, "rev-parse", "HEAD") == git(repo, "rev-parse", "refs/tags/v1") != tip


@pytest.mark.parametrize("mode", ["never", "always"])
def test_start_does_not_take_a_local_branch_for_origin_main(tmp_path: Path, repo: Path, mode):
    stale_clone(tmp_path, repo, settings=f"worktrees:\n  mode: {mode}\n")
    git(repo, "branch", "origin/main")
    result = start(repo)
    assert result.returncode != 0
    assert "ambiguous" in result.stderr
    assert made_nothing(repo)


def test_start_does_not_take_a_branch_named_head_for_a_detached_head(repo: Path):
    git(repo, "update-ref", "refs/heads/HEAD", "HEAD")
    git(repo, "commit", "-q", "--allow-empty", "-m", "chore: newer")
    git(repo, "switch", "-q", "--detach")
    result = start(repo, "--base", "HEAD")
    assert result.returncode != 0
    assert "ambiguous" in result.stderr
    assert made_nothing(repo)


def test_start_warns_and_uses_local_main_when_the_fetch_fails(tmp_path: Path, repo: Path):
    stale_clone(tmp_path, repo)
    git(repo, "remote", "set-url", "origin", str(tmp_path / "gone.git"))
    result = start(repo)
    assert result.returncode == 0, result.stderr
    assert git(repo, "rev-parse", "HEAD") == git(repo, "rev-parse", "main")
    assert "warning" in result.stderr
    assert "fetch" in result.stderr


def test_start_with_an_explicit_base_does_not_fetch(tmp_path: Path, repo: Path):
    tip = stale_clone(tmp_path, repo)
    result = start(repo, "--base", "main")
    assert result.returncode == 0, result.stderr
    assert git(repo, "rev-parse", "HEAD") == git(repo, "rev-parse", "main")
    assert git(repo, "rev-parse", "HEAD") != tip
    assert git(repo, "rev-parse", "refs/remotes/origin/main") != tip


def test_start_fetches_into_origin_main_even_with_a_narrow_fetch_refspec(tmp_path: Path, repo: Path):
    tip = stale_clone(tmp_path, repo)
    git(repo, "config", "remote.origin.fetch", "+refs/heads/other:refs/remotes/origin/other")
    assert start(repo).returncode == 0
    assert git(repo, "rev-parse", "34-x") == tip


def test_start_refuses_an_existing_branch_without_fetching(tmp_path: Path, repo: Path):
    tip = stale_clone(tmp_path, repo)
    git(repo, "branch", "34-x")
    result = start(repo)
    assert result.returncode != 0
    assert "already exists" in result.stderr
    assert git(repo, "rev-parse", "refs/remotes/origin/main") != tip


def test_the_fetch_warning_carries_the_whole_error(tmp_path: Path, repo: Path):
    stale_clone(tmp_path, repo)
    git(repo, "remote", "set-url", "origin", str(tmp_path / "gone.git"))
    assert "gone.git" in start(repo).stderr


def test_start_refuses_tier_three(repo: Path):
    result = sdlc("start", "--ticket", "34", "--slug", "x", "--tier", "3", cwd=repo)
    assert result.returncode == 1
    assert "tier" in result.stderr
    assert not (repo / "docs" / "features" / "34-x").exists()
