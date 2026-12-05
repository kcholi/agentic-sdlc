"""`history.fold` rebuilds a ticket's branch with its folder's changes in one last commit (#90)."""

import os
import subprocess
from pathlib import Path

import pytest

from sdlc import accept, history, review, status
from tests.conftest import git

FOLDER = "docs/features/34-x"
BASE = "refs/heads/main"
MESSAGE = "docs: record the ticket's documents\n\nAccepted: design\nRefs: #34\n"


def commit(repo: Path, files: dict[str, str], message: str, **env: str) -> str:
    for name, text in files.items():
        path = repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        git(repo, "add", name)
    run_env = {**os.environ, **env} if env else None
    subprocess.run(["git", "commit", "-q", "-m", message], cwd=repo, check=True, env=run_env)
    return git(repo, "rev-parse", "HEAD")


@pytest.fixture
def branch(repo: Path) -> Path:
    """Branch 34-x with the usual shape: triage, accept, a code commit with a status line, review, summary."""
    git(repo, "switch", "-q", "-c", "34-x")
    commit(repo, {f"{FOLDER}/status.yaml": "stage: triage\n"}, "docs: triage as tier 2\n\nRefs: #34")
    commit(
        repo,
        {f"{FOLDER}/status.yaml": "stage: design\n", f"{FOLDER}/design.md": "# D\n"},
        "docs(design): accept the design\n\nAccepted: design\nRefs: #34",
    )
    commit(
        repo,
        {"src.py": "print(1)\n", f"{FOLDER}/status.yaml": "stage: build\n"},
        "feat(app): the first batch\n\nDeparture: R1: a reason\nRefs: #34",
        GIT_AUTHOR_NAME="Ada",
        GIT_AUTHOR_EMAIL="ada@example.invalid",
        GIT_AUTHOR_DATE="2020-01-02T03:04:05+00:00",
    )
    commit(repo, {"lib.py": "x = 1\n"}, "feat(lib): the second batch\n\nRefs: #34")
    commit(repo, {f"{FOLDER}/status.yaml": "stage: review\n"}, "docs: record the code review\n\nRefs: #34")
    commit(
        repo,
        {f"{FOLDER}/status.yaml": "stage: done\n", f"{FOLDER}/summary.md": "# S\n"},
        "docs: summary of the work\n\nRefs: #34",
    )
    return repo


def folder(repo: Path) -> Path:
    return repo / FOLDER


def subjects(repo: Path) -> list[str]:
    return git(repo, "log", "--reverse", "--format=%s", f"{BASE}..HEAD").splitlines()


def files_of(repo: Path, sha: str) -> list[str]:
    return sorted(git(repo, "show", "--name-only", "--format=", sha).splitlines())


# R1


def test_fold_keeps_code_commits_and_folds_bookkeeping(branch: Path):
    old = git(branch, "rev-parse", "HEAD")
    folded = history.fold(branch, folder(branch), BASE, MESSAGE)
    assert folded is not None
    assert folded.old == old
    assert folded.new == git(branch, "rev-parse", "HEAD")
    assert (folded.kept, folded.dropped) == (2, 4)
    assert subjects(branch) == [
        "feat(app): the first batch",
        "feat(lib): the second batch",
        "docs: record the ticket's documents",
    ]
    assert git(branch, "rev-parse", "--abbrev-ref", "HEAD") == "34-x"


# R2


def test_kept_commits_keep_message_author_and_date(branch: Path):
    before = git(branch, "log", "--format=%B%x00%an%x00%ae%x00%aI", "-1", ":/first batch")
    history.fold(branch, folder(branch), BASE, MESSAGE)
    after = git(branch, "log", "--format=%B%x00%an%x00%ae%x00%aI", "-1", ":/first batch")
    assert after == before
    assert "Departure: R1: a reason" in after
    assert "Ada" in after


# R3


def test_tip_tree_and_patch_id_are_unchanged(branch: Path):
    tree = git(branch, "rev-parse", "HEAD^{tree}")
    patch = review.patch_id(branch, folder(branch), BASE)
    history.fold(branch, folder(branch), BASE, MESSAGE)
    assert git(branch, "rev-parse", "HEAD^{tree}") == tree
    assert review.patch_id(branch, folder(branch), BASE) == patch
    assert git(branch, "status", "--porcelain") == ""


# R4


def test_docs_commit_carries_acceptance_footers(branch: Path):
    history.fold(branch, folder(branch), BASE, MESSAGE)
    assert git(branch, "log", "-1", "--format=%B") == MESSAGE.strip()
    assert accept.acceptance_commit(branch, "design") == git(branch, "rev-parse", "HEAD")
    assert files_of(branch, "HEAD") == [f"{FOLDER}/design.md", f"{FOLDER}/status.yaml", f"{FOLDER}/summary.md"]


def test_docs_message_names_each_accepted_artifact(tmp_path: Path):
    data = status.new(issue="34", slug="x", tier=2, reasons=[])
    data["accepted"] = {"design": {"hash": "abc", "date": "2026-12-05"}}
    message = history.docs_message(data)
    assert message.splitlines()[0] == "docs: record the ticket's documents"
    assert "Accepted: design" in message.splitlines()
    assert "Refs: #34" in message.splitlines()


# R5


def test_nothing_to_fold_returns_none(repo: Path):
    git(repo, "switch", "-q", "-c", "34-x")
    commit(repo, {"src.py": "print(1)\n"}, "feat(app): code\n\nRefs: #34")
    commit(repo, {f"{FOLDER}/status.yaml": "stage: done\n"}, "docs: summary of the work\n\nRefs: #34")
    head = git(repo, "rev-parse", "HEAD")
    assert history.fold(repo, folder(repo), BASE, MESSAGE) is None
    assert git(repo, "rev-parse", "HEAD") == head


# R6


def test_merge_commit_is_refused(branch: Path):
    git(branch, "switch", "-q", "main")
    commit(branch, {"other.py": "y\n"}, "feat: on main")
    git(branch, "switch", "-q", "34-x")
    git(branch, "merge", "-q", "--no-edit", "main")
    head = git(branch, "rev-parse", "HEAD")
    with pytest.raises(history.HistoryError, match="merge"):
        history.check(branch, BASE)
    with pytest.raises(history.HistoryError, match="merge"):
        history.fold(branch, folder(branch), BASE, MESSAGE)
    assert git(branch, "rev-parse", "HEAD") == head


def test_detached_head_is_refused(branch: Path):
    git(branch, "switch", "-q", "--detach")
    head = git(branch, "rev-parse", "HEAD")
    with pytest.raises(history.HistoryError, match="detached"):
        history.check(branch, BASE)
    with pytest.raises(history.HistoryError, match="detached"):
        history.fold(branch, folder(branch), BASE, MESSAGE)
    assert git(branch, "rev-parse", "HEAD") == head
    assert git(branch, "rev-parse", "34-x") == head


# R7


def test_branch_moved_meanwhile_is_left_alone(branch: Path, monkeypatch):
    real = subprocess.run
    moved: list[str] = []

    def run(args, *rest, **kwargs):
        if "update-ref" in args and not moved:
            real(["git", "commit", "-q", "--allow-empty", "-m", "chore: meanwhile"], cwd=branch, check=True)
            moved.append(git(branch, "rev-parse", "HEAD"))
        return real(args, *rest, **kwargs)

    monkeypatch.setattr(history.subprocess, "run", run)
    with pytest.raises(history.HistoryError):
        history.fold(branch, folder(branch), BASE, MESSAGE)
    assert moved
    assert git(branch, "rev-parse", "34-x") == moved[0]


# R11


def test_mixed_commit_loses_only_its_folder_changes(branch: Path):
    history.fold(branch, folder(branch), BASE, MESSAGE)
    first = git(branch, "log", "-1", "--format=%H", ":/first batch")
    assert files_of(branch, first) == ["src.py"]
    assert git(branch, "show", f"{first}:src.py") == "print(1)"


# R16


def test_local_base_commits_are_not_rebuilt(branch: Path):
    """A local main ahead of the base: its commits are left as they are."""
    git(branch, "switch", "-q", "main")
    local = commit(branch, {"ahead.py": "z\n"}, "feat: local main only")
    git(branch, "update-ref", "refs/remotes/origin/main", git(branch, "rev-parse", "main~1"))
    git(branch, "switch", "-q", "34-x")
    git(branch, "rebase", "-q", "main")
    history.fold(branch, folder(branch), "refs/remotes/origin/main", MESSAGE)
    assert git(branch, "merge-base", "--is-ancestor", local, "HEAD") == ""
    assert git(branch, "log", "--format=%s", "main..HEAD").splitlines() == [
        "docs: record the ticket's documents",
        "feat(lib): the second batch",
        "feat(app): the first batch",
    ]


# Review fix: what is copied is copied as bytes


def test_fold_keeps_an_encoded_message_and_a_non_ascii_author(branch: Path):
    git(branch, "reset", "-q", "--hard", "HEAD~2")  # back to the second batch
    (branch / "latin.py").write_text("y = 1\n")
    git(branch, "add", "latin.py")
    subprocess.run(
        ["git", "-c", "i18n.commitEncoding=latin1", "commit", "-q", "-F", "-"],
        cwd=branch, check=True, input="feat(app): café\n\nRefs: #34\n".encode("latin1"),
        env={**os.environ, "GIT_AUTHOR_NAME": "José"},
    )  # fmt: skip
    commit(branch, {f"{FOLDER}/status.yaml": "stage: done\n"}, "docs: summary of the work\n\nRefs: #34")
    raw = subprocess.run(["git", "cat-file", "commit", "HEAD~1"], cwd=branch, capture_output=True, check=True).stdout
    history.fold(branch, folder(branch), BASE, MESSAGE)
    rebuilt = git(branch, "rev-parse", "HEAD~1")
    after = subprocess.run(["git", "cat-file", "commit", rebuilt], cwd=branch, capture_output=True, check=True).stdout
    assert b"encoding latin1" in after
    assert after.partition(b"\n\n")[2] == raw.partition(b"\n\n")[2]

    def author(text: bytes) -> bytes:
        line = next(line for line in text.split(b"\n") if line.startswith(b"author "))
        return line.rpartition(b" ")[0].rpartition(b" ")[0]  # without the date

    assert author(after) == author(raw)
    assert "José".encode() in author(after)


def test_a_user_commit_encoding_does_not_relabel_utf8_commits(branch: Path):
    git(branch, "config", "i18n.commitEncoding", "latin1")
    history.fold(branch, folder(branch), BASE, MESSAGE)
    for rev in ("HEAD", "HEAD~1", "HEAD~2"):
        raw = subprocess.run(["git", "cat-file", "commit", rev], cwd=branch, capture_output=True, check=True).stdout
        assert b"\nencoding " not in raw.partition(b"\n\n")[0]
