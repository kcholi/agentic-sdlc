import subprocess
from pathlib import Path

import pytest


def git(cwd: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", *args], cwd=cwd, check=True, capture_output=True, text=True
    )
    return result.stdout.strip()


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """A git repo with one commit on main and the hooks of the machine switched off."""
    root = tmp_path / "repo"
    root.mkdir()
    git(root, "init", "-q", "-b", "main")
    git(root, "config", "user.email", "test@example.invalid")
    git(root, "config", "user.name", "Test")
    git(root, "config", "core.hooksPath", str(tmp_path / "no-hooks"))
    git(root, "config", "commit.gpgsign", "false")
    (root / "README.md").write_text("fixture\n")
    git(root, "add", ".")
    git(root, "commit", "-q", "-m", "chore: start")
    return root


@pytest.fixture
def feature(repo: Path) -> Path:
    """The repo on branch 34-build-mode with its feature folder and a T2 status at plan."""
    from sdlc import status

    git(repo, "switch", "-q", "-c", "34-build-mode")
    folder = repo / "docs" / "features" / "34-build-mode"
    folder.mkdir(parents=True)
    data = status.new(issue="34", slug="build-mode", tier=2, reasons=["new behaviour"])
    status.save(folder, data)
    return folder
