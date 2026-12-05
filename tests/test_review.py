"""`sdlc review` records the patch id of the branch's diff, and `sdlc ship` refuses without it (#41)."""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from sdlc import review, status
from tests.conftest import git, hook_config

ROOT = Path(__file__).resolve().parent.parent
SDLC = ROOT / "bin" / "sdlc"
FOLDER = "docs/features/34-x"
DIFF_FLAGS = ["--binary", "--no-color", "--no-ext-diff", "--no-textconv", "--no-renames",
              "--src-prefix=a/", "--dst-prefix=b/", "--unified=3", "--diff-algorithm=myers",
              "--no-indent-heuristic", "--inter-hunk-context=0", "--submodule=short",
              "--ignore-submodules=none"]  # fmt: skip


def sdlc(*args: str, cwd: Path):
    return subprocess.run([sys.executable, str(SDLC), *args], cwd=cwd, capture_output=True, text=True)


def ok(*args: str, cwd: Path) -> str:
    result = sdlc(*args, cwd=cwd)
    assert result.returncode == 0, result.stderr + result.stdout
    return result.stdout


@pytest.fixture(autouse=True)
def _hook_tool(hook_tool):
    hook_tool("prek")


def settings(repo: Path) -> None:
    """The project's settings, committed on the current branch, so a ticket's branch doesn't hold them."""
    (repo / ".claude").mkdir(exist_ok=True)
    (repo / ".claude" / "sdlc.yaml").write_text("ship_tidy: false\n")
    hook_config(repo)
    git(repo, "add", ".")
    git(repo, "commit", "-q", "-m", "chore: settings")


def ticket(repo: Path, tier: int = 2, stage: str = "review", orphan: bool = False) -> Path:
    """Branch 34-x with its folder and status committed. Only the folder differs from the base."""
    git(repo, "switch", "-q", "--orphan" if orphan else "-c", "34-x")
    folder = repo / FOLDER
    folder.mkdir(parents=True)
    data = status.new(issue="34", slug="x", tier=tier, reasons=[])
    status.set_stage(data, stage)
    status.save(folder, data)
    git(repo, "add", ".")
    git(repo, "commit", "-q", "-m", "docs: triage\n\nRefs: #34")
    return folder


def change(repo: Path, name: str, content: bytes | str = "x\n", message: str = "feat: a change") -> None:
    path = repo / name
    if isinstance(content, bytes):
        path.write_bytes(content)
    else:
        path.write_text(content)
    git(repo, "add", name)
    git(repo, "commit", "-q", "-m", f"{message}\n\nRefs: #34")


def recorded(folder: Path) -> str | None:
    return status.load(folder)["reviewed_patch"]


def expected_id(repo: Path, base: str) -> str:
    merge_base = git(repo, "merge-base", "HEAD", base)
    diff = subprocess.run(
        ["git", "diff", *DIFF_FLAGS, merge_base, "HEAD", "--", ".", f":(exclude){FOLDER}"],
        cwd=repo, capture_output=True, check=True,
    )  # fmt: skip
    out = subprocess.run(["git", "patch-id", "--verbatim"], cwd=repo, input=diff.stdout,
                         capture_output=True, check=True)  # fmt: skip
    return out.stdout.decode().split()[0]


@pytest.fixture
def reviewing(repo: Path) -> Path:
    """A T2 ticket at review whose branch changes `src.py`, a binary `a.bin`, `z.txt` (with a
    blank line) and `é.txt`, whose name git quotes by default."""
    settings(repo)
    folder = ticket(repo)
    (repo / "a.bin").write_bytes(b"\x00\x01binary")
    (repo / "z.txt").write_text("first\n\nlast\n")
    (repo / "é.txt").write_text("accent\n")
    change(repo, "src.py", "print('hi')\n")
    git(repo, "add", "a.bin", "z.txt", "é.txt")
    git(repo, "commit", "-q", "-m", "feat: more\n\nRefs: #34")
    return folder


# R1


def test_review_records_and_commits_the_patch_id(reviewing: Path):
    repo = reviewing.parents[2]
    head = git(repo, "rev-parse", "HEAD")
    out = ok("review", cwd=repo)
    patch = recorded(reviewing)
    assert patch == expected_id(repo, "refs/heads/main")
    assert f"reviewed: {patch}" in out
    assert "base: refs/heads/main" in out
    assert git(repo, "rev-parse", "HEAD~1") == head
    assert git(repo, "log", "-1", "--format=%s") == "docs: record the code review"
    assert git(repo, "show", "--name-only", "--format=", "HEAD") == f"{FOLDER}/status.yaml"
    assert git(repo, "status", "--porcelain") == ""


# R2


def test_review_id_leaves_out_the_ticket_folder(reviewing: Path):
    repo = reviewing.parents[2]
    ok("review", cwd=repo)
    first = recorded(reviewing)
    (reviewing / "summary.md").write_text("# Summary\n")
    git(repo, "add", FOLDER)
    git(repo, "commit", "-q", "-m", "docs: summary\n\nRefs: #34")
    ok("review", cwd=repo)
    assert recorded(reviewing) == first


# R3


def _new_commit(repo: Path) -> None:
    change(repo, "other.py", "y\n")


def _amend(repo: Path) -> None:
    (repo / "src.py").write_text("print('bye')\n")
    git(repo, "commit", "-q", "-a", "--amend", "--no-edit")


def _binary(repo: Path) -> None:
    change(repo, "a.bin", b"\x00\x02binary")


def _mode(repo: Path) -> None:
    (repo / "src.py").chmod(0o755)
    git(repo, "add", "src.py")
    git(repo, "commit", "-q", "-m", "chore: executable\n\nRefs: #34")


def _text_after_binary(repo: Path) -> None:
    change(repo, "z.txt", "first\n\nlast, changed\n")


def _indentation(repo: Path) -> None:
    change(repo, "src.py", "    print('hi')\n")


@pytest.mark.parametrize(
    "alter", [_new_commit, _amend, _binary, _mode, _text_after_binary, _indentation],
    ids=["new-commit", "amended", "binary", "mode-only", "text-after-binary", "indentation"],
)  # fmt: skip
def test_review_id_changes_with_the_diff(reviewing: Path, alter):
    repo = reviewing.parents[2]
    ok("review", cwd=repo)
    first = recorded(reviewing)
    git(repo, "checkout", "-q", "--", FOLDER)
    alter(repo)
    ok("review", cwd=repo)
    assert recorded(reviewing) != first


# R4


def test_review_id_is_the_same_after_a_clean_rebase(reviewing: Path):
    repo = reviewing.parents[2]
    ok("review", cwd=repo)
    first = recorded(reviewing)
    git(repo, "checkout", "-q", "--", FOLDER)
    git(repo, "switch", "-q", "main")
    change(repo, "elsewhere.txt", "main moved\n", message="chore: elsewhere")
    git(repo, "switch", "-q", "34-x")
    git(repo, "rebase", "-q", "main")
    ok("review", cwd=repo)
    assert recorded(reviewing) == first


# R5


def test_review_diffs_against_origin_main_when_it_exists(repo: Path):
    settings(repo)
    git(repo, "update-ref", "refs/remotes/origin/main", "HEAD")
    change(repo, "local-only.txt", "not pushed\n", message="chore: local only")
    ticket(repo)
    change(repo, "src.py")
    out = ok("review", cwd=repo)
    assert "base: refs/remotes/origin/main" in out
    patch = recorded(repo / FOLDER)
    assert patch == expected_id(repo, "refs/remotes/origin/main")
    assert patch != expected_id(repo, "refs/heads/main")


# R14


def test_review_falls_back_to_origin_head(repo: Path):
    git(repo, "branch", "-q", "-m", "main", "trunk")
    settings(repo)
    git(repo, "update-ref", "refs/remotes/origin/trunk", "HEAD")
    git(repo, "symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/trunk")
    ticket(repo)
    change(repo, "src.py")
    out = ok("review", cwd=repo)
    assert "base: refs/remotes/origin/HEAD" in out
    assert recorded(repo / FOLDER) == expected_id(repo, "refs/remotes/origin/HEAD")


# R6


def _refused(folder: Path, result) -> None:
    assert result.returncode == 1
    assert recorded(folder) is None
    repo = folder.parents[2]
    assert git(repo, "status", "--porcelain") == ""


def test_review_refuses_outside_the_review_stage(repo: Path):
    settings(repo)
    folder = ticket(repo, stage="build")
    change(repo, "src.py")
    result = sdlc("review", cwd=repo)
    _refused(folder, result)
    assert "review" in result.stderr
    assert "build" in result.stderr


def test_review_refuses_an_empty_diff(repo: Path):
    settings(repo)
    folder = ticket(repo)
    result = sdlc("review", cwd=repo)
    _refused(folder, result)
    assert "no changes outside its folder" in result.stderr


def test_review_refuses_without_a_base_branch(repo: Path):
    git(repo, "branch", "-q", "-m", "main", "trunk")
    settings(repo)
    folder = ticket(repo)
    change(repo, "src.py")
    result = sdlc("review", cwd=repo)
    _refused(folder, result)
    assert "no base branch" in result.stderr
    assert "git remote set-head origin --auto" in result.stderr


def test_review_refuses_without_shared_history(repo: Path):
    settings(repo)
    folder = ticket(repo, orphan=True)
    change(repo, "src.py")
    result = sdlc("review", cwd=repo)
    _refused(folder, result)
    assert "history" in result.stderr
    assert "main" in result.stderr


@pytest.mark.parametrize("dirty", ["untracked", "modified", "staged", "spaced name"])
def test_review_refuses_uncommitted_changes(reviewing: Path, dirty):
    repo = reviewing.parents[2]
    if dirty == "untracked":
        (repo / "fix.py").write_text("not committed\n")
        name = "fix.py"
    elif dirty == "spaced name":
        (repo / "a fix.py").write_text("not committed\n")
        name = ": a fix.py."
    else:
        (repo / "src.py").write_text("print('fixed')\n")
        name = "src.py"
        if dirty == "staged":
            git(repo, "add", "src.py")
    (reviewing / "summary.md").write_text("# Summary\n")
    result = sdlc("review", cwd=repo)
    assert result.returncode == 1
    assert name in result.stderr
    assert "commit" in result.stderr
    assert "summary.md" not in result.stderr
    assert recorded(reviewing) is None


# R15


def test_review_id_ignores_the_users_diff_settings(reviewing: Path, gh):
    repo = reviewing.parents[2]
    ok("review", cwd=repo)
    settings = (
        ("diff.context", "10"), ("diff.algorithm", "histogram"), ("diff.noprefix", "true"),
        ("diff.suppressBlankEmpty", "true"), ("core.quotePath", "false"),
    )  # fmt: skip
    for key, value in settings:
        git(repo, "config", key, value)
    (reviewing / "summary.md").write_text("# Summary\n")
    out = ok("ship", "--no-push", cwd=repo)
    assert "stage: done" in out


# R13


@pytest.fixture
def broken_diff(tmp_path: Path):
    """Put a `git` first on PATH that fails `git diff` and passes everything else on."""
    real = shutil.which("git")
    bin_dir = tmp_path / "broken-git"
    bin_dir.mkdir()
    script = bin_dir / "git"
    script.write_text(
        "#!/bin/sh\n"
        'for arg in "$@"; do\n'
        '  if [ "$arg" = diff ]; then echo "fatal: bad object" >&2; exit 128; fi\n'
        "done\n"
        f'exec "{real}" "$@"\n'
    )
    script.chmod(0o755)
    return {**os.environ, "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}"}


def test_review_and_ship_refuse_when_git_diff_fails(reviewing: Path, gh, broken_diff):
    repo = reviewing.parents[2]
    ok("review", cwd=repo)
    (reviewing / "summary.md").write_text("# Summary\n")
    head = git(repo, "rev-parse", "HEAD")
    for command in (["review"], ["ship", "--no-push"]):
        result = subprocess.run([sys.executable, str(SDLC), *command], cwd=repo, capture_output=True,
                                text=True, env=broken_diff)  # fmt: skip
        assert result.returncode == 1, command
        assert "shipped" not in result.stdout
    assert status.load(reviewing)["stage"] == "review"
    assert git(repo, "rev-parse", "HEAD") == head


# R7


@pytest.mark.parametrize("tier", [1, 2])
def test_ship_refuses_without_a_recorded_review(repo: Path, gh, tier):
    settings(repo)
    folder = ticket(repo, tier=tier)
    change(repo, "src.py")
    (folder / "summary.md").write_text("# Summary\n")
    head = git(repo, "rev-parse", "HEAD")
    result = sdlc("ship", "--no-push", cwd=repo)
    assert result.returncode == 1
    assert "sdlc review" in result.stderr
    if tier == 1:
        assert "/code-review medium" in result.stderr
        assert "/security-review" not in result.stderr
    else:
        assert "/code-review high" in result.stderr
        assert "/security-review" in result.stderr
    assert status.load(folder)["stage"] == "review"
    assert git(repo, "rev-parse", "HEAD") == head
    assert gh() == []


# R8


def test_ship_refuses_a_review_of_another_diff(reviewing: Path, gh):
    repo = reviewing.parents[2]
    ok("review", cwd=repo)
    change(repo, "late.py", "after the review\n")
    (reviewing / "summary.md").write_text("# Summary\n")
    result = sdlc("ship", "--no-push", cwd=repo)
    assert result.returncode == 1
    assert "changed" in result.stderr
    assert "sdlc review" in result.stderr
    assert status.load(reviewing)["stage"] == "review"
    assert gh() == []


# R9


def test_ship_passes_after_a_clean_rebase(reviewing: Path, gh):
    repo = reviewing.parents[2]
    ok("review", cwd=repo)
    (reviewing / "summary.md").write_text("# Summary\n")
    git(repo, "stash", "-q", "-u")
    git(repo, "switch", "-q", "main")
    change(repo, "elsewhere.txt", "main moved\n", message="chore: elsewhere")
    git(repo, "switch", "-q", "34-x")
    git(repo, "rebase", "-q", "main")
    git(repo, "stash", "pop", "-q")
    out = ok("ship", "--no-push", cwd=repo)
    assert "stage: done" in out
    assert status.load(reviewing)["stage"] == "done"


# R10


def test_ship_at_tier_zero_needs_no_review_for_a_code_change(repo: Path, gh):
    settings(repo)
    folder = ticket(repo, tier=0)
    change(repo, "src.py")
    out = ok("ship", "--no-push", cwd=repo)
    assert "stage: done" in out
    assert recorded(folder) is None


# R11


def test_ship_needs_no_review_when_only_the_folder_changed(repo: Path, gh):
    settings(repo)
    folder = ticket(repo)
    (folder / "summary.md").write_text("# Summary\n")
    out = ok("ship", "--no-push", cwd=repo)
    assert "stage: done" in out


# R12


def test_the_ship_skill_records_the_review():
    text = (ROOT / "skills" / "ship" / "SKILL.md").read_text()
    section = text.split("## 1a.")[1].split("\n## ")[0]
    assert "sdlc review" in section
    refusals = text.split("## 4.")[1].split("\n## ")[0]
    assert "isn't recorded" in refusals or "not recorded" in refusals


def test_review_again_on_the_same_diff_makes_no_commit(reviewing: Path):
    repo = reviewing.parents[2]
    ok("review", cwd=repo)
    head = git(repo, "rev-parse", "HEAD")
    out = ok("review", cwd=repo)
    assert "already recorded" in out
    assert git(repo, "rev-parse", "HEAD") == head


def test_review_commits_the_record_after_a_commit_that_failed(reviewing: Path, tmp_path: Path):
    repo = reviewing.parents[2]
    hooks = tmp_path / "no-hooks"
    hooks.mkdir(exist_ok=True)
    hook = hooks / "pre-commit"
    hook.write_text("#!/bin/sh\necho refused by a hook >&2\nexit 1\n")
    hook.chmod(0o755)
    head = git(repo, "rev-parse", "HEAD")
    result = sdlc("review", cwd=repo)
    assert result.returncode == 1
    assert git(repo, "rev-parse", "HEAD") == head
    hook.unlink()
    out = ok("review", cwd=repo)
    assert "already recorded" not in out
    assert git(repo, "log", "-1", "--format=%s") == "docs: record the code review"
    assert git(repo, "status", "--porcelain") == ""


# #48: ship refuses uncommitted changes outside the ticket's folder


def make_dirty(repo: Path, kind: str, tracked: str = "src.py") -> str:
    """Leave one uncommitted change outside the folder, and return the path it is on."""
    if kind == "untracked":
        (repo / "fix.py").write_text("not committed\n")
        return "fix.py"
    if kind == "deleted":
        (repo / tracked).unlink()
        return tracked
    (repo / tracked).write_text("changed\n")
    if kind == "staged":
        git(repo, "add", tracked)
    return tracked


DIRTY = ["untracked", "modified", "staged", "deleted"]


@pytest.mark.parametrize("tier", [1, 2])
@pytest.mark.parametrize("kind", DIRTY)
def test_ship_refuses_uncommitted_changes(repo: Path, gh, hook_tool, tier, kind):
    log = hook_tool("prek")
    settings(repo)
    folder = ticket(repo, tier=tier)
    change(repo, "src.py")
    ok("review", cwd=repo)
    (folder / "summary.md").write_text("# Summary\n")
    name = make_dirty(repo, kind)
    head, before = git(repo, "rev-parse", "HEAD"), git(repo, "status", "--porcelain")
    result = sdlc("ship", "--no-push", cwd=repo)
    assert result.returncode == 1, result.stdout
    assert "commit the changes outside the ticket's folder first" in result.stderr
    assert "move them out of the working tree" in result.stderr
    assert f": {name}. " in result.stderr
    assert git(repo, "rev-parse", "HEAD") == head
    assert git(repo, "status", "--porcelain") == before
    assert status.load(folder)["stage"] == "review"
    assert not log.exists() or log.read_text() == ""
    assert gh() == []


def test_ship_leaves_other_files_in_the_folder(reviewing: Path, gh):
    repo = reviewing.parents[2]
    ok("review", cwd=repo)
    (reviewing / "summary.md").write_text("# Summary\n")
    (reviewing / "notes.md").write_text("notes\n")
    out = ok("ship", "--no-push", cwd=repo)
    assert "stage: done" in out
    files = git(repo, "show", "--name-only", "--format=", "HEAD").splitlines()
    assert sorted(files) == [f"{FOLDER}/status.yaml", f"{FOLDER}/summary.md"]
    assert git(repo, "status", "--porcelain", "--untracked-files=all") == f"?? {FOLDER}/notes.md"


def test_ship_names_working_commits_before_uncommitted_changes(reviewing: Path, gh):
    repo = reviewing.parents[2]
    change(repo, "wip.py", message="test: wip\n\nWorking: wip")
    (reviewing / "summary.md").write_text("# Summary\n")
    make_dirty(repo, "untracked")
    result = sdlc("ship", "--no-push", cwd=repo)
    assert result.returncode == 1
    assert "working commit" in result.stderr
    assert "fix.py" not in result.stderr


def test_ship_names_uncommitted_changes_before_a_missing_review(reviewing: Path, gh):
    repo = reviewing.parents[2]
    (reviewing / "summary.md").write_text("# Summary\n")
    make_dirty(repo, "untracked")
    result = sdlc("ship", "--no-push", cwd=repo)
    assert result.returncode == 1
    assert "fix.py" in result.stderr
    assert "isn't recorded" not in result.stderr


@pytest.mark.parametrize("tier", [0, 1, 2])
def test_ship_refuses_when_git_status_fails(repo: Path, gh, tmp_path: Path, tier):
    settings(repo)
    folder = ticket(repo, tier=tier)
    change(repo, "src.py")
    if tier:
        ok("review", cwd=repo)
        (folder / "summary.md").write_text("# Summary\n")
    real = shutil.which("git")
    bin_dir = tmp_path / "broken-status"
    bin_dir.mkdir()
    script = bin_dir / "git"
    script.write_text(
        "#!/bin/sh\n"
        'for arg in "$@"; do\n'
        '  if [ "$arg" = status ]; then echo "fatal: bad index" >&2; exit 128; fi\n'
        "done\n"
        f'exec "{real}" "$@"\n'
    )
    script.chmod(0o755)
    env = {**os.environ, "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}"}
    head, before = git(repo, "rev-parse", "HEAD"), git(repo, "status", "--porcelain")
    result = subprocess.run([sys.executable, str(SDLC), "ship", "--no-push"], cwd=repo, capture_output=True,
                            text=True, env=env)  # fmt: skip
    assert result.returncode == 1, result.stdout
    assert "bad index" in result.stderr
    assert git(repo, "rev-parse", "HEAD") == head
    assert git(repo, "status", "--porcelain") == before
    assert status.load(folder)["stage"] == "review"
    assert gh() == []


def test_the_ship_skill_names_uncommitted_changes():
    text = (ROOT / "skills" / "ship" / "SKILL.md").read_text()
    body = text.split("## 3. ")[1].split("## 4. ")[0]
    refusals = text.split("## 4. ")[1].split("## 5. ")[0]
    assert "git ignores" in body
    assert "outside the repo" in body
    assert "uncommitted changes outside the ticket's folder" in refusals
    assert "Ask the author" in refusals
    assert "never delete or revert" in refusals


def test_uncommitted_lists_a_worktree_rename_once(repo: Path):
    (repo / "old.py").write_text("".join(f"line {n}\n" for n in range(50)))
    git(repo, "add", "old.py")
    git(repo, "commit", "-q", "-m", "chore: old")
    (repo / "old.py").rename(repo / "new.py")
    git(repo, "add", "--intent-to-add", "new.py")
    assert review.uncommitted(repo, repo / FOLDER) == ["new.py"]


def hidden_submodule(repo: Path, tmp_path: Path) -> Path:
    """A committed submodule `sub`, whose changes the settings hide."""
    sub = tmp_path / "sub-origin"
    sub.mkdir()
    git(sub, "init", "-q")
    (sub / "lib.py").write_text("x = 1\n")
    git(sub, "add", ".")
    commit_in(sub)
    git(repo, "-c", "protocol.file.allow=always", "submodule", "add", "-q", str(sub), "sub")
    git(repo, "commit", "-q", "-m", "chore: a submodule")
    git(repo, "config", "diff.ignoreSubmodules", "all")
    git(repo, "config", "submodule.sub.ignore", "all")
    return repo / "sub"


def commit_in(sub: Path) -> None:
    git(sub, "-c", "user.name=a", "-c", "user.email=a@example.com", "commit", "-qam", "chore: lib")


def test_uncommitted_lists_a_submodule_that_settings_hide(repo: Path, tmp_path: Path):
    sub = hidden_submodule(repo, tmp_path)
    assert review.uncommitted(repo, repo / FOLDER) == []
    (sub / "lib.py").write_text("x = 2\n")
    assert review.uncommitted(repo, repo / FOLDER) == ["sub"]  # modified content
    commit_in(sub)
    assert review.uncommitted(repo, repo / FOLDER) == ["sub"]  # a moved commit


def test_uncommitted_leaves_out_a_submodules_untracked_files(repo: Path, tmp_path: Path):
    """The superproject can neither commit nor ignore them."""
    sub = hidden_submodule(repo, tmp_path)
    (sub / "build.out").write_text("artifact\n")
    assert review.uncommitted(repo, repo / FOLDER) == []


def test_ship_refuses_a_hidden_submodule_bump_after_the_review(repo: Path, gh, tmp_path: Path):
    settings(repo)
    sub = hidden_submodule(repo, tmp_path)
    folder = ticket(repo)
    change(repo, "src.py")
    ok("review", cwd=repo)
    (folder / "summary.md").write_text("# Summary\n")
    (sub / "lib.py").write_text("x = 2\n")
    commit_in(sub)
    result = sdlc("ship", "--no-push", cwd=repo)
    assert result.returncode == 1
    assert ": sub. " in result.stderr
    git(repo, "add", "sub")
    git(repo, "commit", "-q", "-m", "feat: bump\n\nRefs: #34")
    result = sdlc("ship", "--no-push", cwd=repo)
    assert result.returncode == 1, result.stdout
    assert "the diff changed since the code review" in result.stderr
