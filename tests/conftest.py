import json
import os
import stat
import subprocess
from pathlib import Path

import pytest

# Variables a hook that runs pytest may export, which would aim git or the hook tools elsewhere.
INHERITED_PREFIXES = ("PRE_COMMIT", "GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_PREFIX",
                      "GIT_CONFIG_PARAMETERS", "GIT_CONFIG_COUNT", "GIT_CONFIG_KEY_", "GIT_CONFIG_VALUE_",
                      "GIT_COMMON_DIR", "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES")  # fmt: skip


def clean_env() -> dict[str, str]:
    """This process's environment without what a surrounding git hook may have set."""
    return {key: value for key, value in os.environ.items()
            if not key.startswith(INHERITED_PREFIXES) and key != "SKIP"}  # fmt: skip


def git(cwd: Path, *args: str) -> str:
    result = subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True)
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


FAKE_GH = """#!/usr/bin/env python3
import json, os, sys
log = os.environ["FAKE_GH_LOG"]
with open(log, "a") as handle:
    handle.write(json.dumps(sys.argv[1:]) + "\\n")
args = sys.argv[1:]
if os.environ.get("FAKE_GH_FAIL"):
    sys.stderr.write("gh: could not reach github.com\\n")
    sys.exit(1)
if os.environ.get("FAKE_GH_EDIT_ERROR") and args[:2] == ["issue", "edit"]:
    sys.stderr.write(os.environ["FAKE_GH_EDIT_ERROR"] + "\\n")
    sys.exit(1)
if os.environ.get("FAKE_GH_MISSING_LABELS") and args[:2] == ["issue", "edit"]:
    with open(log) as handle:
        made = any(json.loads(line)[:2] == ["label", "create"] for line in handle)
    if not made:
        sys.stderr.write("could not add label: 'stage:design' not found\\n")
        sys.exit(1)
if args[:2] == ["issue", "create"]:
    print("https://github.com/acme/app/issues/34")
elif args[:2] == ["issue", "view"] and "FAKE_GH_ISSUE_RAW" in os.environ:
    print(os.environ["FAKE_GH_ISSUE_RAW"])
elif args[:2] == ["issue", "view"]:
    print(json.dumps({
        "number": 34, "title": "Build mode", "body": "The phone shows steps.",
        "state": os.environ.get("FAKE_GH_ISSUE_STATE", "OPEN"),
        "labels": [{"name": "tier:1"}, {"name": "stage:triage"}, {"name": "bug"}],
    }))
elif args[:2] == ["pr", "create"]:
    print("https://github.com/acme/app/pull/40")
elif args[:2] == ["pr", "view"]:
    print(json.dumps({"number": 40, "state": os.environ.get("FAKE_PR_STATE", "OPEN"),
                      "isDraft": True, "url": "https://github.com/acme/app/pull/40"}))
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

    def calls() -> list[list[str]]:
        return [json.loads(line) for line in log.read_text().splitlines()]

    return calls
