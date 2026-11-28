import json
import os
import stat
import subprocess
from pathlib import Path

import pytest

# Variables a hook that runs pytest may export, which would aim git or the hook tools elsewhere.
INHERITED_PREFIXES = ("PRE_COMMIT", "GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_PREFIX",
                      "GIT_CONFIG_PARAMETERS", "GIT_CONFIG_COUNT", "GIT_CONFIG_KEY_", "GIT_CONFIG_VALUE_",
                      "GIT_COMMON_DIR", "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES",
                      "GIT_IMPLICIT_WORK_TREE", "GIT_GRAFT_FILE", "GIT_NO_REPLACE_OBJECTS",
                      "GIT_REPLACE_REF_BASE", "GIT_SHALLOW_FILE")  # fmt: skip
# Matched whole: as a prefix, GIT_CONFIG would also take GIT_CONFIG_GLOBAL.
INHERITED_NAMES = ("SKIP", "GIT_CONFIG")


def clean_env() -> dict[str, str]:
    """This process's environment without what a surrounding git hook may have set."""
    return {key: value for key, value in os.environ.items()
            if not key.startswith(INHERITED_PREFIXES) and key not in INHERITED_NAMES}  # fmt: skip


# For the whole run, before any fixture: git sets GIT_DIR for a hook in a worktree, and a fixture's
# `git config` or `git commit` would then write to the real repo (#63).
for _name in os.environ.keys() - clean_env().keys():
    del os.environ[_name]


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
elif args[:2] == ["issue", "view"] and os.environ.get("FAKE_GH_ISSUE_MISSING"):
    if os.environ["FAKE_GH_ISSUE_MISSING"] == "old":
        sys.stderr.write(f"GraphQL: Could not resolve to an Issue with the number of {args[2]}. (repository.issue)\\n")
    else:
        sys.stderr.write("GraphQL: Could not resolve to an issue or pull request "
                         f"with the number of {args[2]}. (repository.issue)\\n")
    sys.exit(1)
elif args[:2] == ["issue", "view"]:
    labels = json.loads(os.environ.get("FAKE_GH_ISSUE_LABELS", '["tier:1", "stage:triage", "bug"]'))
    print(json.dumps({
        "number": 34, "title": "Build mode", "body": "The phone shows steps.",
        "state": os.environ.get("FAKE_GH_ISSUE_STATE", "OPEN"),
        "labels": [{"name": name} for name in labels],
    }))
elif args[:2] == ["issue", "list"]:
    print(os.environ.get("FAKE_GH_SEARCH", "[]"))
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


FAKE_HOOK_TOOL = r"""#!/bin/sh
echo "$(basename "$0") $*" >> "$FAKE_TOOL_LOG"
if [ -n "$FAKE_TOOL_FAIL" ]; then echo "boom from $(basename "$0")" >&2; exit 1; fi
# What the tool would see as the repo's files, for tests of the intent-to-add marks.
if [ -n "$FAKE_TOOL_FILES" ]; then git ls-files >> "$FAKE_TOOL_FILES"; fi
# Stands in for the project's checks: each line of .fake-checks runs at the pre-push stage.
case "$*" in *"--hook-stage pre-push"*)
  if [ -f .fake-checks ]; then
    while IFS= read -r line; do
      sh -c "$line" || { code=$?; echo "check \`$line\` failed with exit $code" >&2; exit 1; }
    done < .fake-checks
  fi;; esac
case "$*" in *"--hook-stage $FAKE_TOOL_FAIL_STAGE"*)
  if [ -n "$FAKE_TOOL_FAIL_STAGE" ]; then echo "boom at $FAKE_TOOL_FAIL_STAGE" >&2; exit 1; fi;; esac
exit 0
"""


@pytest.fixture
def hook_tool(tmp_path: Path, monkeypatch):
    """`use("prek")` puts fake hook tools first on a PATH of git and the system's folders, and returns their
    log. A distro's pre-commit in /usr/bin is still found after the fakes."""
    import shutil

    log = tmp_path / "hook-tool.log"
    log.write_text("")
    bin_dir = tmp_path / "fake-hook-tools"
    bin_dir.mkdir()
    monkeypatch.setenv("FAKE_TOOL_LOG", str(log))
    git_dir = str(Path(shutil.which("git")).parent)

    def use(*names: str) -> Path:
        for name in names:
            script = bin_dir / name
            script.write_text(FAKE_HOOK_TOOL)
            script.chmod(script.stat().st_mode | stat.S_IXUSR)
        # Other fixtures' fakes (such as `gh`) live under tmp_path, and are kept.
        fakes = [p for p in os.environ["PATH"].split(os.pathsep) if p.startswith(str(tmp_path)) and p != str(bin_dir)]
        monkeypatch.setenv("PATH", os.pathsep.join([str(bin_dir), *fakes, git_dir, "/usr/bin", "/bin"]))
        return log

    return use


MINIMAL_CONFIG = (
    "repos:\n  - repo: local\n    hooks:\n"
    "      - id: check-1\n        name: true\n        entry: 'true'\n        language: system\n"
)


def hook_config(root: Path, text: str = MINIMAL_CONFIG) -> Path:
    path = root / ".pre-commit-config.yaml"
    path.write_text(text)
    return path
