"""#63: the tests stay out of the repo that the calling process's git variables name."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

from tests.conftest import clean_env, git

ROOT = Path(__file__).resolve().parent.parent
# Tests that run git and sdlc in a fixture repo, and the test below, which the run's variables would fail.
SAMPLE = ["tests/test_worktree.py", "tests/test_inherited_env.py::test_no_inherited_git_variable_reaches_a_test"]


def snapshot(root: Path) -> dict[str, bytes]:
    return {str(path.relative_to(root)): path.read_bytes() for path in sorted(root.rglob("*")) if path.is_file()}


@pytest.mark.parametrize("linked", [False, True], ids=["checkout", "worktree"])
def test_a_test_run_leaves_the_repo_git_dir_names_alone(repo: Path, linked: bool):
    where, git_dir = repo, repo / ".git"
    if linked:
        where = repo.parent / "linked"
        git(repo, "worktree", "add", "-q", "-b", "45-x", str(where))
        git_dir = repo / ".git" / "worktrees" / "linked"
    before = snapshot(repo.parent)
    env = {**clean_env(), "GIT_DIR": str(git_dir), "GIT_INDEX_FILE": str(git_dir / "index"),
           "GIT_CONFIG": str(repo / ".git" / "config")}  # fmt: skip
    ran = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", *SAMPLE],
        cwd=ROOT, env=env, capture_output=True, text=True,
    )  # fmt: skip
    assert snapshot(repo.parent) == before
    assert ran.returncode == 0, ran.stdout[-3000:]


def test_no_inherited_git_variable_reaches_a_test():
    names = subprocess.run(["git", "rev-parse", "--local-env-vars"], capture_output=True, text=True, check=True)
    assert not set(names.stdout.split()) & set(os.environ)
