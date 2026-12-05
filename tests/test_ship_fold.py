"""`sdlc ship` folds the ticket's bookkeeping into one commit and pushes with a lease (#90)."""

import subprocess
import sys
from pathlib import Path

import pytest

from sdlc import cli, history, review, status
from tests.conftest import git, hook_config

ROOT = Path(__file__).resolve().parent.parent
SDLC = ROOT / "bin" / "sdlc"
FOLDER = "docs/features/34-x"
BRANCH = "34-x"


def sdlc(*args: str, cwd: Path):
    return subprocess.run([sys.executable, str(SDLC), *args], cwd=cwd, capture_output=True, text=True)


def ok(*args: str, cwd: Path) -> str:
    result = sdlc(*args, cwd=cwd)
    assert result.returncode == 0, result.stderr + result.stdout
    return result.stdout + result.stderr


@pytest.fixture(autouse=True)
def _hook_tool(hook_tool):
    hook_tool("prek")


def hook_script(path: Path, body: str) -> Path:
    path.parent.mkdir(exist_ok=True)
    path.write_text(f"#!/bin/sh\n{body}")
    path.chmod(0o755)
    return path


def save(repo: Path, folder: Path, data: dict, message: str, *extra: str) -> None:
    status.save(folder, data)
    git(repo, "add", str(folder), *extra)
    git(repo, "commit", "-q", "-m", f"{message}\n\nRefs: #34")


def settings(repo: Path, text: str = "", base: str = "main") -> None:
    if base != "main":
        git(repo, "branch", "-q", "-m", "main", base)
    (repo / ".claude").mkdir(exist_ok=True)
    (repo / ".claude" / "sdlc.yaml").write_text(text)
    hook_config(repo)
    git(repo, "add", ".")
    git(repo, "commit", "-q", "-m", "chore: settings")


def at_review(repo: Path, tier: int = 2, text: str = "", base: str = "main") -> Path:
    """Branch 34-x at review, as the process leaves it: triage, an acceptance, a batch that also moved
    the status, and at tiers 1 and 2 the review's record. summary.md is written but not committed."""
    settings(repo, text, base)
    git(repo, "switch", "-q", "-c", BRANCH)
    folder = repo / FOLDER
    folder.mkdir(parents=True)
    data = status.new(issue="34", slug="x", tier=tier, reasons=[])
    save(repo, folder, data, f"docs: triage as tier {tier}")
    if tier:
        (folder / "design.md").write_text("# Design\n")
        status.record_acceptance(data, folder, "design", date="2026-12-05")
        status.set_stage(data, "build")
        save(repo, folder, data, "docs(design): accept the design")
    (repo / "src.py").write_text("print('hi')\n")
    status.set_stage(data, "review")
    save(repo, folder, data, "feat(app): the work", "src.py")
    if tier:
        ok("review", cwd=repo)
    (folder / "summary.md").write_text("# Summary\n")
    return folder


def with_remote(repo: Path, tmp_path: Path, *branches: str) -> Path:
    remote = tmp_path / "remote.git"
    git(tmp_path, "init", "-q", "--bare", str(remote))
    git(repo, "remote", "add", "origin", str(remote))
    for name in branches or ("main", BRANCH):
        git(repo, "push", "-q", "-u", "origin", name)
    return remote


def subjects(repo: Path, base: str = "main") -> list[str]:
    return git(repo, "log", "--reverse", "--format=%s", f"{base}..HEAD").splitlines()


def remote_commit(remote: Path) -> str:
    """A commit someone else pushed to the remote's branch."""
    at = ["-c", "user.name=T", "-c", "user.email=t@e.invalid"]
    made = git(remote, *at, "commit-tree", "-p", BRANCH, "-m", "feat: theirs", f"{BRANCH}^{{tree}}")
    git(remote, "update-ref", f"refs/heads/{BRANCH}", made)
    return made


# R1, R10


def test_ship_folds_the_branch(repo: Path, gh, tmp_path: Path):
    folder = at_review(repo)
    remote = with_remote(repo, tmp_path)
    out = ok("ship", cwd=repo)
    old = git(repo, "rev-parse", "34-x@{1}")  # the tip with ship's own commit, before the fold
    assert subjects(repo) == ["feat(app): the work", "docs: record the ticket's documents"]
    assert "tidied: 1 code commit(s) kept, 4 bookkeeping commit(s) folded into one" in out
    assert "the old tip is" in out
    assert old[:7] in out
    assert git(remote, "rev-parse", BRANCH) == git(repo, "rev-parse", "HEAD")
    assert status.load(folder)["stage"] == "done"
    assert git(repo, "status", "--porcelain") == ""


# R3


def test_ship_review_check_holds_after_fold(repo: Path, gh, tmp_path: Path):
    folder = at_review(repo)
    with_remote(repo, tmp_path)
    ok("ship", cwd=repo)
    assert subjects(repo)[-1] == "docs: record the ticket's documents"
    assert status.load(folder)["reviewed_patch"] == review.patch_id(repo, folder)


# R6


def test_ship_refuses_a_merge_before_writing(repo: Path, gh, tmp_path: Path):
    folder = at_review(repo)
    with_remote(repo, tmp_path)
    git(repo, "switch", "-q", "main")
    (repo / "other.py").write_text("y\n")
    git(repo, "add", "other.py")
    git(repo, "commit", "-q", "-m", "feat: on main")
    git(repo, "switch", "-q", BRANCH)
    git(repo, "merge", "-q", "--no-edit", "main")
    head = git(repo, "rev-parse", "HEAD")
    result = sdlc("ship", "--no-push", cwd=repo)
    assert result.returncode == 1
    assert "merge" in result.stderr
    assert git(repo, "rev-parse", "HEAD") == head
    assert status.load(folder)["stage"] == "review"
    assert git(repo, "status", "--porcelain") == f"?? {FOLDER}/summary.md"


# R8


def test_forced_push_refused_by_a_moved_remote_undoes_ship(repo: Path, gh, tmp_path: Path):
    folder = at_review(repo)
    remote = with_remote(repo, tmp_path)
    head = git(repo, "rev-parse", "HEAD")
    # Between ship's read of the remote and its push, someone else pushes.
    at = f'git -C "{remote}" -c user.name=T -c user.email=t@e.invalid'
    new = f"$({at} commit-tree -p {BRANCH} -m 'feat: theirs' '{BRANCH}^{{tree}}')"
    hook_script(tmp_path / "no-hooks" / "pre-push", f"{at} update-ref refs/heads/{BRANCH} {new}\nexit 0\n")
    result = sdlc("ship", cwd=repo)
    assert result.returncode == 1, result.stdout
    assert "The ship was undone" in result.stderr
    assert "tidied:" in result.stdout  # the folded branch was what the remote refused
    assert git(repo, "rev-parse", "HEAD") == head
    assert status.load(folder)["stage"] == "review"
    assert (folder / "summary.md").read_text() == "# Summary\n"
    assert git(remote, "log", "-1", "--format=%s", BRANCH) == "feat: theirs"
    assert gh() == []


# R5


def test_plain_push_when_nothing_folded(repo: Path, gh, tmp_path: Path):
    """A guard: the ticket's folder came with the base, so only ship's own commit changes it."""
    settings(repo)
    folder = repo / FOLDER
    folder.mkdir(parents=True)
    data = status.new(issue="34", slug="x", tier=0, reasons=[])
    status.set_stage(data, "review")
    status.save(folder, data)
    git(repo, "add", str(folder))
    git(repo, "commit", "-q", "-m", "chore: the folder on main")
    git(repo, "switch", "-q", "-c", BRANCH)
    (repo / "src.py").write_text("print('hi')\n")
    git(repo, "add", "src.py")
    git(repo, "commit", "-q", "-m", "fix(app): the work\n\nRefs: #34")
    remote = with_remote(repo, tmp_path)
    pushed = git(remote, "rev-parse", BRANCH)
    out = ok("ship", cwd=repo)
    assert "tidied" not in out
    assert subjects(repo) == ["fix(app): the work", "docs: ship the tier-0 work"]
    assert git(repo, "rev-parse", "HEAD~1") == pushed
    assert git(remote, "rev-parse", BRANCH) == git(repo, "rev-parse", "HEAD")


# R9


def test_setting_off_keeps_the_history(repo: Path, gh, tmp_path: Path):
    at_review(repo, text="ship_tidy: false\n")
    remote = with_remote(repo, tmp_path)
    out = ok("ship", cwd=repo)
    assert "tidied" not in out
    assert subjects(repo) == [
        "docs: triage as tier 2",
        "docs(design): accept the design",
        "feat(app): the work",
        "docs: record the code review",
        "docs: summary of the work",
    ]
    assert git(remote, "rev-parse", BRANCH) == git(repo, "rev-parse", "HEAD")


# R12


def test_no_base_skips_the_fold(repo: Path, gh, tmp_path: Path):
    at_review(repo, tier=0, base="trunk")
    remote = with_remote(repo, tmp_path, BRANCH)
    out = ok("ship", cwd=repo)
    assert "tidied" not in out
    assert "no base branch" in out
    assert subjects(repo, "trunk") == ["docs: triage as tier 0", "feat(app): the work", "docs: summary of the work"]
    assert git(remote, "rev-parse", BRANCH) == git(repo, "rev-parse", "HEAD")


# R13


def test_failed_fold_undoes_ship(repo: Path, gh, monkeypatch, capsys):
    folder = at_review(repo)
    head = git(repo, "rev-parse", "HEAD")
    before = (folder / status.FILE).read_bytes()

    def broken(*args):
        raise history.HistoryError("`git commit-tree` failed: no identity")

    monkeypatch.setattr(history, "fold", broken)
    monkeypatch.chdir(repo)
    assert cli.main(["ship", "--no-push"]) == 1
    err = capsys.readouterr().err
    assert "fold" in err
    assert "no identity" in err
    assert git(repo, "rev-parse", "HEAD") == head
    assert (folder / status.FILE).read_bytes() == before
    assert status.load(folder)["stage"] == "review"
    assert (folder / "summary.md").read_text() == "# Summary\n"
    assert git(repo, "diff", "--cached", "--name-only") == ""


# R14


def test_fetched_collaborator_commit_is_refused(repo: Path, gh, tmp_path: Path):
    folder = at_review(repo)
    remote = with_remote(repo, tmp_path)
    theirs = remote_commit(remote)
    git(repo, "fetch", "-q", "origin")
    assert git(repo, "rev-parse", f"origin/{BRANCH}") == theirs
    head = git(repo, "rev-parse", "HEAD")
    result = sdlc("ship", cwd=repo)
    assert result.returncode == 1
    assert "merge or rebase" in result.stderr
    assert git(repo, "rev-parse", "HEAD") == head
    assert status.load(folder)["stage"] == "review"
    assert git(remote, "rev-parse", BRANCH) == theirs
    assert gh() == []


# R15


@pytest.mark.parametrize("case", ["no-push", "undo-impossible"])
def test_manual_push_after_fold_is_forced_with_lease(repo: Path, gh, tmp_path: Path, case: str):
    at_review(repo)
    remote = with_remote(repo, tmp_path)
    lease = git(remote, "rev-parse", BRANCH)
    if case == "no-push":
        result = sdlc("ship", "--no-push", cwd=repo)
        assert result.returncode == 0, result.stderr
    else:
        hook_script(tmp_path / "no-hooks" / "pre-push", "git switch -q -c other\nexit 1\n")
        result = sdlc("ship", cwd=repo)
        assert result.returncode == 1
        assert "couldn't be undone" in result.stderr
    text = result.stdout + result.stderr
    assert f"--force-with-lease=refs/heads/{BRANCH}:{lease}" in text
    assert "git push -u origin refs/heads/" not in text


# Review fixes: the lease without a push, an earlier ship that landed, the pre-push hook, an interrupt


def test_no_push_refuses_a_fetched_collaborator_commit(repo: Path, gh, tmp_path: Path):
    folder = at_review(repo)
    remote = with_remote(repo, tmp_path)
    remote_commit(remote)
    git(repo, "fetch", "-q", "origin")
    head = git(repo, "rev-parse", "HEAD")
    result = sdlc("ship", "--no-push", cwd=repo)
    assert result.returncode == 1
    assert "merge or rebase" in result.stderr
    assert git(repo, "rev-parse", "HEAD") == head
    assert status.load(folder)["stage"] == "review"


def test_no_push_without_a_tracking_ref_leases_on_the_remote(repo: Path, gh, tmp_path: Path):
    at_review(repo)
    remote = with_remote(repo, tmp_path)
    lease = git(remote, "rev-parse", BRANCH)
    git(repo, "update-ref", "-d", f"refs/remotes/origin/{BRANCH}")
    out = ok("ship", "--no-push", cwd=repo)
    assert f"--force-with-lease=refs/heads/{BRANCH}:{lease}" in out


def test_an_earlier_folded_ship_on_the_remote_says_to_reset(repo: Path, gh, tmp_path: Path):
    folder = at_review(repo)
    remote = with_remote(repo, tmp_path)
    head = git(repo, "rev-parse", "HEAD")
    ok("ship", cwd=repo)
    # The push landed, but the checkout went back to before the ship, as after an unsure undo.
    git(repo, "reset", "-q", "--hard", head)
    (folder / "summary.md").write_text("# Summary\n")
    git(repo, "update-ref", "-d", f"refs/remotes/origin/{BRANCH}")
    git(repo, "reflog", "expire", "--expire=now", "--all")
    git(repo, "gc", "-q", "--prune=now")  # the folded tip is only on the remote now
    result = sdlc("ship", cwd=repo)
    assert result.returncode == 1
    assert "already holds a folded ship" in result.stderr
    assert f"git reset --keep origin/{BRANCH}" in result.stderr
    assert git(remote, "log", "-1", "--format=%s", BRANCH) == history.SUBJECT


def test_a_commit_the_hook_would_refuse_skips_the_fold(repo: Path, gh, tmp_path: Path):
    at_review(repo)
    (repo / "suggested.py").write_text("x = 2\n")
    git(repo, "add", "suggested.py")
    git(repo, "commit", "-q", "-m", "Apply suggestions from code review", "--no-verify")
    ok("review", cwd=repo)
    with_remote(repo, tmp_path)
    out = ok("ship", "--no-push", cwd=repo)
    assert "the fold is skipped" in out
    assert "tidied" not in out
    assert "Apply suggestions from code review" in subjects(repo)


def test_an_interrupted_fold_undoes_ship(repo: Path, gh, monkeypatch):
    folder = at_review(repo)
    head = git(repo, "rev-parse", "HEAD")

    def interrupted(*args):
        raise KeyboardInterrupt

    monkeypatch.setattr(history, "fold", interrupted)
    monkeypatch.chdir(repo)
    with pytest.raises(KeyboardInterrupt):
        cli.main(["ship", "--no-push"])
    assert git(repo, "rev-parse", "HEAD") == head
    assert status.load(folder)["stage"] == "review"
    assert (folder / "summary.md").read_text() == "# Summary\n"


def test_a_newer_local_commit_gets_no_reset_advice(repo: Path, gh, tmp_path: Path):
    folder = at_review(repo)
    with_remote(repo, tmp_path)
    head = git(repo, "rev-parse", "HEAD")
    ok("ship", cwd=repo)
    git(repo, "reset", "-q", "--hard", head)
    (repo / "fix.py").write_text("z = 3\n")
    git(repo, "add", "fix.py")
    git(repo, "commit", "-q", "-m", "fix(app): after the ship\n\nRefs: #34")
    (folder / "summary.md").write_text("# Summary\n")
    result = sdlc("ship", cwd=repo)
    assert result.returncode == 1
    assert "git reset --keep" not in result.stderr
    assert "rebase" in result.stderr


def test_no_push_offline_without_a_tracking_ref_still_folds(repo: Path, gh, tmp_path: Path):
    at_review(repo)
    git(repo, "remote", "add", "origin", str(tmp_path / "missing.git"))
    out = ok("ship", "--no-push", cwd=repo)
    assert "tidied:" in out
    assert "couldn't be read" in out


def test_a_folder_only_commit_with_a_loose_message_does_not_skip_the_fold(repo: Path, gh, tmp_path: Path):
    folder = at_review(repo)
    (folder / "design.md").write_text("# Design, edited on GitHub\n")
    git(repo, "add", str(folder))
    git(repo, "commit", "-q", "-m", "Update design.md", "--no-verify")
    data = status.load(folder)
    status.record_acceptance(data, folder, "design", date="2026-12-05")
    save(repo, folder, data, "docs(design): accept the changed design")
    with_remote(repo, tmp_path)
    out = ok("ship", "--no-push", cwd=repo)
    assert "the fold is skipped" not in out
    assert "tidied:" in out
