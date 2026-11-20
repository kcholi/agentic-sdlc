"""The build stage's exact steps: red tests, the gates, and tidying a batch into one commit.

A batch's working commits (its red tests, a fix-up) exist only locally. Before a push they are
folded, with whatever is still uncommitted, into one commit that has passed the gates. Pushed
commits are never rewritten, and an acceptance commit is never folded.
"""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

from sdlc import commits, status

TAIL = 3000


class BuildError(RuntimeError):
    """A build step was refused, or failed."""


def _git(root: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, check=False)


def _out(root: Path, *args: str) -> str:
    return _git(root, *args).stdout.strip()


def _shell(command: str, root: Path) -> tuple[int, str]:
    ran = subprocess.run(command, cwd=root, shell=True, capture_output=True, text=True, check=False)
    return ran.returncode, (ran.stdout + ran.stderr).strip()[-TAIL:]


def run_gates(root: Path, cfg: dict[str, Any]) -> list[str]:
    """Run the project's gate commands in order. Returns notes; raises on the first failure."""
    if not cfg["gates"]:
        return ["sdlc: this project has no gate commands in .claude/sdlc.yaml, so none were run."]
    for gate in cfg["gates"]:
        code, output = _shell(gate, root)
        if code != 0:
            raise BuildError(f"the gate `{gate}` failed with exit {code}:\n{output}")
    return []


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
    added = _git(root, "add", "--", *targets)
    made = added if added.returncode else _git(root, "commit", "-q", "-m", message, "--", *targets)
    if made.returncode != 0:
        raise BuildError(f"the red commit failed: {made.stderr.strip()}")


def _pushed(root: Path, sha: str) -> bool:
    return bool(_out(root, "branch", "-r", "--contains", sha))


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
        if not commits.is_working(_message(root, sha)) or _pushed(root, sha):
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
    current = _out(root, "symbolic-ref", "-q", "HEAD")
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
        _git(root, "reset", "-q", "--soft", f"HEAD~{count}")
    _git(root, "add", "-A")
    made = _git(root, "commit", "-q", "-m", full)
    if made.returncode != 0:
        _git(root, "reset", "-q", old)
        detail = made.stderr.strip() or made.stdout.strip()
        raise BuildError(f"the commit failed, so the tidy was undone:\n{detail}")
    return count


def green(
    root: Path, folder: Path, batch: int, message: str, cfg: dict[str, Any], last: bool = False
) -> tuple[list[str], int]:
    """Pass the gates, record the batch as green, and fold it into one commit."""
    data = status.load(folder)
    _require_stage(data, "build", "a green batch")
    count, block = working_run(root)
    if block:
        raise BuildError(f"`{block}` sits among the working commits. Tidy above it first.")
    if count == 0 and not _dirty(root):
        raise BuildError("nothing to commit: no working commits and a clean tree")
    check_message(root, message, data["issue"], cfg, count)
    notes = run_gates(root, cfg)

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
