"""sdlc's hooks run from a pre-commit config, under the real prek and pre-commit (#24).

Each tool's smoke test is skipped when the tool isn't on the PATH, unless SDLC_REQUIRE_HOOK_TOOLS
is set, as CI sets it: there a missing tool fails the test instead.
"""

import os
import shutil
import stat
import subprocess
from pathlib import Path

import pytest

from tests.conftest import clean_env

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = ROOT / ".pre-commit-hooks.yaml"


def manifest_hooks() -> dict[str, dict[str, str]]:
    """The manifest's hooks by id, each as its `key: value` lines. The file is a flat list of maps."""
    hooks: dict[str, dict[str, str]] = {}
    current: dict[str, str] | None = None
    entries = 0
    for raw in MANIFEST.read_text(encoding="utf-8").splitlines():
        line = raw.rstrip()
        if not line or line.lstrip().startswith("#"):
            continue
        if line.startswith("- "):
            entries += 1
            current = {}
            line = line[2:]
        assert current is not None, f"a line outside a hook: {raw!r}"
        key, _, value = line.strip().partition(":")
        current[key.strip()] = value.strip()
        if key.strip() == "id":
            assert value.strip() not in hooks, f"the id {value.strip()} is defined twice"
            hooks[value.strip()] = current
    assert entries == len(hooks), "every entry in the manifest has an id"
    return hooks


# R1


def test_the_manifest_defines_both_hooks():
    hooks = manifest_hooks()
    assert sorted(hooks) == ["sdlc-commit-msg", "sdlc-pre-push"]
    commit_msg, pre_push = hooks["sdlc-commit-msg"], hooks["sdlc-pre-push"]
    assert commit_msg["entry"] == "bin/sdlc commit-msg"
    assert commit_msg["stages"] == "[commit-msg]"
    assert pre_push["entry"] == "bin/sdlc pre-push"
    assert pre_push["stages"] == "[pre-push]"
    assert pre_push["pass_filenames"] == "false"
    assert pre_push["always_run"] == "true"
    for hook in hooks.values():
        assert hook["language"] == "script"
        assert hook["name"]
    program = ROOT / "bin" / "sdlc"
    assert program.is_file()
    assert program.stat().st_mode & stat.S_IXUSR


# R8


class Sandbox:
    """A hook repo made from this checkout, a project that uses it, and a bare remote, all with git's
    and the tools' settings kept away from the user's own."""

    def __init__(self, tmp: Path, tool: str):
        self.tool = tool
        empty = tmp / "gitconfig"
        empty.write_text("")
        inherited = clean_env()
        self.env = {
            **inherited,
            "GIT_CONFIG_GLOBAL": str(empty),
            "GIT_CONFIG_NOSYSTEM": "1",
            "PRE_COMMIT_HOME": str(tmp / "pre-commit-home"),
            "PREK_HOME": str(tmp / "prek-home"),
        }
        self.hooks = tmp / "hook-repo"
        self.project = tmp / "project"
        self.remote = tmp / "remote.git"

    def run(self, *args: str, cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
        return subprocess.run(list(args), cwd=cwd or self.project, env=self.env, capture_output=True,
                              text=True, check=False, timeout=300)  # fmt: skip

    def git(self, *args: str, cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
        return self.run("git", *args, cwd=cwd)

    def ok(self, *args: str, cwd: Path | None = None) -> str:
        result = self.git(*args, cwd=cwd)
        assert result.returncode == 0, result.stdout + result.stderr
        return result.stdout.strip()

    def init(self, path: Path) -> None:
        path.mkdir()
        self.ok("init", "-q", "-b", "main", cwd=path)
        self.ok("config", "user.email", "test@example.invalid", cwd=path)
        self.ok("config", "user.name", "Test", cwd=path)
        self.ok("config", "commit.gpgsign", "false", cwd=path)

    def make_hook_repo(self) -> str:
        """Copy the working tree's hook files into a repo of their own, commit them, return the sha."""
        self.init(self.hooks)
        shutil.copytree(ROOT / "bin", self.hooks / "bin")
        shutil.copytree(ROOT / "sdlc", self.hooks / "sdlc", ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copy2(MANIFEST, self.hooks / MANIFEST.name)
        self.ok("add", "-A", cwd=self.hooks)
        self.ok("commit", "-q", "-m", "hooks", cwd=self.hooks)
        return self.ok("rev-parse", "HEAD", cwd=self.hooks)

    def make_project(self, rev: str) -> None:
        self.init(self.project)
        (self.project / ".pre-commit-config.yaml").write_text(
            "default_install_hook_types: [commit-msg, pre-push]\n"
            "repos:\n"
            f"  - repo: {self.hooks}\n"
            f"    rev: {rev}\n"
            "    hooks:\n"
            "      - id: sdlc-commit-msg\n"
            "      - id: sdlc-pre-push\n"
        )
        (self.project / ".claude").mkdir()
        (self.project / ".claude" / "sdlc.yaml").write_text("require_ticket: true\n")
        self.ok("add", "-A")
        self.ok("commit", "-q", "--no-verify", "-m", "chore: start")
        self.ok("init", "-q", "--bare", str(self.remote), cwd=self.project.parent)
        self.ok("remote", "add", "origin", str(self.remote))
        self.ok("push", "-q", "--no-verify", "origin", "main")

    def commit(self, message: str, verify: bool = True) -> subprocess.CompletedProcess[str]:
        path = self.project / "work.txt"
        path.write_text((path.read_text() if path.exists() else "") + message + "\n")
        self.ok("add", "work.txt")
        return self.git("commit", "-q", "-m", message, *([] if verify else ["--no-verify"]))


def output(result: subprocess.CompletedProcess[str]) -> str:
    return result.stdout + result.stderr


@pytest.mark.parametrize("tool", ["prek", "pre-commit"])
def test_the_hooks_work_under_the_tool(tool, tmp_path: Path):
    if shutil.which(tool) is None:
        if os.environ.get("SDLC_REQUIRE_HOOK_TOOLS") == "1":
            pytest.fail(f"{tool} isn't on the PATH, and SDLC_REQUIRE_HOOK_TOOLS is 1")
        pytest.skip(f"{tool} isn't on the PATH")
    box = Sandbox(tmp_path, tool)
    box.make_project(box.make_hook_repo())

    installed = box.run(tool, "install")
    assert installed.returncode == 0, output(installed)
    for hook in ("commit-msg", "pre-push"):
        assert (box.project / ".git" / "hooks" / hook).is_file(), hook

    box.ok("switch", "-q", "-c", "12-x")
    refused = box.commit("not conventional")
    assert refused.returncode != 0
    assert "sdlc: this commit message was refused" in output(refused)

    accepted = box.commit("feat: a thing")
    assert accepted.returncode == 0, output(accepted)
    assert "Refs: #12" in box.ok("log", "-1", "--format=%B")

    clean = box.git("push", "-q", "origin", "12-x")
    assert clean.returncode == 0, output(clean)

    red = box.commit("test: red\n\nWorking: red")
    assert red.returncode == 0, output(red)
    working = box.git("push", "-q", "origin", "12-x")
    assert working.returncode != 0
    assert "working commit" in output(working)

    box.ok("switch", "-q", "-c", "fix-wheels", "main")
    box.commit("feat: no ticket here", verify=False)
    unticketed = box.git("push", "-q", "origin", "fix-wheels")
    assert unticketed.returncode != 0
    assert "/sdlc:triage" in output(unticketed)


# #49 R12: `sdlc hooks install` under the real tools.

SDLC = ROOT / "bin" / "sdlc"


@pytest.mark.parametrize("tool", ["prek", "pre-commit"])
def test_hooks_install_under_the_tool(tool, tmp_path: Path):
    import sys

    from sdlc import githooks

    if shutil.which(tool) is None:
        if os.environ.get("SDLC_REQUIRE_HOOK_TOOLS") == "1":
            pytest.fail(f"{tool} isn't on the PATH, and SDLC_REQUIRE_HOOK_TOOLS is 1")
        pytest.skip(f"{tool} isn't on the PATH")
    box = Sandbox(tmp_path, tool)
    # Named like the real repo, so `state` takes it for sdlc's repo; tagged as the release would be.
    box.hooks = tmp_path / "agentic-sdlc"
    box.make_hook_repo()
    box.ok("tag", githooks.REV, cwd=box.hooks)
    # Only this tool is found: the PATH holds a wrapper for it, git, uvx (which a wrapper may call) and
    # the system's folders, and not the folder where both tools are installed side by side.
    only = tmp_path / "only-this-tool"
    only.mkdir()
    (only / tool).write_text(f'#!/bin/sh\nexec "{shutil.which(tool)}" "$@"\n')
    (only / tool).chmod(0o755)
    needed = [shutil.which(name) for name in ("git", "uvx")]
    box.env["PATH"] = os.pathsep.join([str(only), *(str(Path(p).parent) for p in needed if p), "/usr/bin", "/bin"])

    def sdlc(*args: str, cwd: Path) -> subprocess.CompletedProcess[str]:
        return box.run(sys.executable, str(SDLC), *args, cwd=cwd)

    box.init(box.project)
    box.commit("chore: start", verify=False)
    installed = sdlc("hooks", "install", cwd=box.project)
    assert installed.returncode == 0, output(installed)
    assert f"installed with {tool}" in installed.stdout
    path = box.project / githooks.CONFIG
    path.write_text(path.read_text().replace(githooks.HOOKS_REPO, str(box.hooks)))
    assert sdlc("hooks", "status", cwd=box.project).stdout.strip() == "installed"

    box.ok("switch", "-q", "-c", "12-x")
    refused = box.commit("not conventional")
    assert refused.returncode != 0
    assert "sdlc: this commit message was refused" in output(refused)

    if tool == "prek":
        elsewhere = tmp_path / "with-hooks-path"
        box.init(elsewhere)
        box.ok("config", "core.hooksPath", ".githooks", cwd=elsewhere)
        result = sdlc("hooks", "install", cwd=elsewhere)
        assert result.returncode == 0, output(result)
        for name in ("commit-msg", "pre-push"):
            assert (elsewhere / ".githooks" / name).is_file(), name


# #50 R8: `run_checks` under the real tools, in a subprocess with the sandbox's environment.

FILENAMES_HOOK = """  - repo: local
    hooks:
      - id: sees-files
        name: sees files
        entry: python3 -c "import sys; open('seen.txt', 'a').write(' '.join(sys.argv[1:]) + chr(10))"
        language: system
        files: \\.py$
        stages: [pre-push]
"""


@pytest.mark.parametrize("tool", ["prek", "pre-commit"])
def test_run_checks_under_the_tool(tool, tmp_path: Path):
    import sys

    from sdlc import githooks

    if shutil.which(tool) is None:
        if os.environ.get("SDLC_REQUIRE_HOOK_TOOLS") == "1":
            pytest.fail(f"{tool} isn't on the PATH, and SDLC_REQUIRE_HOOK_TOOLS is 1")
        pytest.skip(f"{tool} isn't on the PATH")
    box = Sandbox(tmp_path, tool)
    box.hooks = tmp_path / "agentic-sdlc"
    box.make_hook_repo()
    box.ok("tag", githooks.REV, cwd=box.hooks)
    only = tmp_path / "only-this-tool"
    only.mkdir()
    (only / tool).write_text(f'#!/bin/sh\nexec "{shutil.which(tool)}" "$@"\n')
    (only / tool).chmod(0o755)
    needed = [shutil.which(name) for name in ("git", "uvx")]
    box.env["PATH"] = os.pathsep.join([str(only), *(str(Path(p).parent) for p in needed if p), "/usr/bin", "/bin"])
    box.env["PYTHONPATH"] = str(ROOT)

    box.init(box.project)
    text = githooks.render(["grep -q batch tracked.txt", "test -f must-exist.txt"])
    text = text.replace(githooks.HOOKS_REPO, str(box.hooks)) + FILENAMES_HOOK
    (box.project / ".pre-commit-config.yaml").write_text(text)
    (box.project / "tracked.txt").write_text("base\n")
    (box.project / "must-exist.txt").write_text("here\n")
    box.ok("add", "-A")
    box.ok("commit", "-q", "--no-verify", "-m", "chore: start")

    def run_checks() -> subprocess.CompletedProcess[str]:
        code = "import sys; from sdlc import build; print(build.run_checks(sys.argv[1]))"
        return box.run(sys.executable, "-c", code, str(box.project))

    (box.project / "tracked.txt").write_text("base\nbatch\n")
    (box.project / "new.py").write_text("x = 1\n")
    passed = run_checks()
    assert passed.returncode == 0, output(passed)
    assert "new.py" in (box.project / "seen.txt").read_text()

    (box.project / "must-exist.txt").unlink()
    failed = run_checks()
    assert failed.returncode != 0
    assert "must-exist.txt" in output(failed) or "check-2" in output(failed)
