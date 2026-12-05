"""The build stage's exact steps: red tests, the checks, and tidying a batch into one commit.

A batch's working commits (its red tests, a fix-up) exist only locally. Before a push they are
folded, with whatever is still uncommitted, into one commit that has passed the checks. The build
never rewrites pushed commits, and never folds an acceptance commit. Only ship rewrites the branch,
in `sdlc.history`.
"""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

from sdlc import commits, githooks, lookup, status

TAIL = 3000


class BuildError(RuntimeError):
    """A build step was refused, or failed."""


def git(root: Path, *args: str) -> subprocess.CompletedProcess[str]:
    """Run git in root. It never raises for a git error; output that isn't UTF-8 is replaced."""
    # Hooks and servers may print bytes that aren't UTF-8.
    return subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, errors="replace", check=False)


def _out(root: Path, *args: str) -> str:
    return git(root, *args).stdout.strip()


def _shell(command: str, root: Path) -> tuple[int, str]:
    ran = subprocess.run(command, cwd=root, shell=True, capture_output=True, text=True, check=False)
    return ran.returncode, (ran.stdout + ran.stderr).strip()[-TAIL:]


STAGES = ("pre-commit", "pre-push")


def run_checks(root: Path) -> list[str]:
    """Run the project's checks through its hook tool, both stages, on the working tree. Returns notes;
    raises on the first failure."""
    root = Path(root)
    config_path = root / githooks.CONFIG
    if not config_path.is_file():
        if githooks.other_setup(root):
            raise BuildError(
                "`batch green` and `ship` run the checks from a .pre-commit-config.yaml, and this project "
                "uses lefthook or husky. Add a pre-commit config with the checks (`sdlc hooks install "
                "--check ...` writes one once the lefthook or husky setup is removed), or run them by hand."
            )
        raise BuildError(
            "there is no .pre-commit-config.yaml, so there are no checks to run. "
            'Run `sdlc hooks install --check "<command>"`.'
        )
    tool = githooks.find_tool()
    if tool is None:
        raise BuildError(
            "the checks run through prek or pre-commit, and neither is on the PATH. "
            "Install prek (`uv tool install prek`)."
        )
    if githooks.own_hooks_only(config_path.read_text(encoding="utf-8")):
        return ["sdlc: .pre-commit-config.yaml has no checks besides sdlc's own, so none were run."]
    # --all-files lists tracked files only: mark the untracked files intent-to-add for the run, so hooks
    # that take names see a batch's new files, and take the marks off again after it. The paths go to git
    # on stdin, so a large set can't overflow the argument list.
    untracked = git(root, "ls-files", "-z", "--others", "--exclude-standard").stdout
    if untracked:
        _pathspec(root, untracked, "add", "--intent-to-add")
    try:
        for stage in STAGES:
            ran = subprocess.run([tool, "run", "--all-files", "--hook-stage", stage], cwd=root,
                                 capture_output=True, text=True, check=False, stdin=subprocess.DEVNULL)  # fmt: skip
            if ran.returncode != 0:
                output = (ran.stdout + ran.stderr).strip()[-TAIL:]
                raise BuildError(f"the {stage} checks failed (`{tool} run --hook-stage {stage}`):\n{output}")
    finally:
        if untracked:
            _pathspec(root, untracked, "reset", "-q")
    return []


def _pathspec(root: Path, paths: str, *command: str) -> None:
    """Run `git <command>` on NUL-separated paths given on stdin."""
    subprocess.run(["git", *command, "--pathspec-from-file=-", "--pathspec-file-nul"], cwd=root, input=paths,
                   capture_output=True, text=True, check=False)  # fmt: skip


def _require_stage(data: dict, stage: str, what: str) -> None:
    if data["stage"] != stage:
        now = data["stage"]
        raise BuildError(f"{what} belongs to the {stage} stage, and the ticket is at `{now}`")


def red(root: Path, folder: Path, batch: int, tests: list[str], paths: list[str]) -> None:
    """See each test command fail, record it, and commit the tests as a working commit."""
    data = status.load(folder)
    _require_stage(data, "build", "a red batch")
    passing = [test for test in tests if _shell(test, root)[0] == 0]
    if passing:
        names = ", ".join(f"`{test}`" for test in passing)
        raise BuildError(
            f"{names} passes before the code exists. Either the test proves nothing, or the "
            "behaviour is already there. The author decides which; nothing was recorded."
        )
    status.set_batch(data, batch, "red", failed=tests)
    status.save(folder, data)
    targets = [*paths, str(Path(folder) / status.FILE)]
    message = commits.add_refs(f"test: red tests for batch {batch}\n\nWorking: red\n", data["issue"])
    added = git(root, "add", "--", *targets)
    made = added if added.returncode else git(root, "commit", "-q", "-m", message, "--", *targets)
    if made.returncode != 0:
        raise BuildError(f"the red commit failed: {made.stderr.strip()}")


def _message(root: Path, sha: str) -> str:
    return _out(root, "log", "-1", "--format=%B", sha)


def working_run(root: Path) -> tuple[int, str | None]:
    """How many unpushed working commits sit at HEAD, and what blocks folding more, if anything.

    The block is a commit that isn't a working commit but has an unpushed working commit below it.
    """
    shas = commits.unpushed(root, "HEAD", *_current(root))
    shas.reverse()
    count = 0
    for sha in shas:
        if not commits.is_working(_message(root, sha)):
            break
        count += 1
    rest = shas[count:]
    if any(commits.is_working(_message(root, sha)) for sha in rest):
        first = rest[0]
        header = _message(root, first).splitlines()[0]
        return count, f"{first[:7]} {header}"
    return count, None


def _current(root: Path) -> list[str]:
    """HEAD's branch ref, such as `refs/heads/main`, or nothing when HEAD is detached."""
    current = lookup.current_ref(root)
    return [current] if current else []


def has_working_commits(root: Path) -> bool:
    shas = commits.unpushed(root, "HEAD", *_current(root))
    return any(commits.is_working(_message(root, sha)) for sha in shas)


def _dirty(root: Path) -> bool:
    return bool(_out(root, "status", "--porcelain"))


def check_message(root: Path, message: str, ticket: str | None, cfg: dict, count: int) -> str:
    """The message with its ticket footer, or a refusal that says what is wrong with it."""
    full = commits.add_refs(message.rstrip() + "\n", ticket)
    base = f"HEAD~{count}" if count else "HEAD"
    changed = set(_out(root, "diff", "--name-only", base).splitlines())
    changed |= set(_out(root, "ls-files", "--others", "--exclude-standard").splitlines())
    problems = commits.check(full, ticket, sorted(changed), cfg)
    if commits.is_working(full):
        problems.append("a tidied commit can't itself be a working commit")
    if problems:
        raise BuildError("the commit message was refused:\n  - " + "\n  - ".join(problems))
    return full


def tidy(root: Path, message: str, ticket: str | None, cfg: dict[str, Any]) -> int:
    """Fold the working commits at HEAD and any uncommitted change into one commit.

    Returns how many working commits were folded. Undoes itself if the commit fails.
    """
    count, block = working_run(root)
    if block:
        raise BuildError(
            f"`{block}` sits among the working commits, and it is never folded into another. "
            "Tidy what is above it first, or fold the older working commits by hand."
        )
    if count == 0 and not _dirty(root):
        raise BuildError("nothing to commit: no working commits and a clean tree")
    full = check_message(root, message, ticket, cfg, count)
    old = _out(root, "rev-parse", "HEAD")
    if count:
        git(root, "reset", "-q", "--soft", f"HEAD~{count}")
    git(root, "add", "-A")
    made = git(root, "commit", "-q", "-m", full)
    if made.returncode != 0:
        git(root, "reset", "-q", old)
        detail = made.stderr.strip() or made.stdout.strip()
        raise BuildError(f"the commit failed, so the tidy was undone:\n{detail}")
    return count


def green(
    root: Path, folder: Path, batch: int, message: str, cfg: dict[str, Any], last: bool = False
) -> tuple[list[str], int]:
    """Pass the checks, record the batch as green, and fold it into one commit."""
    data = status.load(folder)
    _require_stage(data, "build", "a green batch")
    count, block = working_run(root)
    if block:
        raise BuildError(f"`{block}` sits among the working commits. Tidy above it first.")
    if count == 0 and not _dirty(root):
        raise BuildError("nothing to commit: no working commits and a clean tree")
    check_message(root, message, data["issue"], cfg, count)
    notes = run_checks(root)

    before = (Path(folder) / status.FILE).read_text(encoding="utf-8")
    status.set_batch(data, batch, "green")
    if last:
        status.set_stage(data, "review")
    status.save(folder, data)
    try:
        folded = tidy(root, message, data["issue"], cfg)
    except BuildError:
        (Path(folder) / status.FILE).write_text(before, encoding="utf-8")
        raise
    return notes, folded
