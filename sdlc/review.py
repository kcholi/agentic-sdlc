"""What the code review covered: the patch id of the branch's diff against its base (#41).

The id leaves out the ticket's folder, which `sdlc` writes after the review. It is the same after
a clean rebase, and changes when the diff does. Every git failure is an error: a failed diff must
never read as an empty one, which needs no review.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

from sdlc import commits

TIMEOUT = 30
DIFF_FLAGS = (
    "--binary", "--no-color", "--no-ext-diff", "--no-textconv", "--no-renames",
    "--src-prefix=a/", "--dst-prefix=b/", "--unified=3", "--diff-algorithm=myers",
    "--no-indent-heuristic", "--inter-hunk-context=0", "--submodule=short", "--ignore-submodules=none",
)  # fmt: skip
NO_BASE = (
    "no base branch to diff against: main, master or origin/HEAD. If the remote has another "
    "default branch, run `git remote set-head origin --auto`."
)


class ReviewError(ValueError):
    """The review can't be recorded or checked: no base branch, or no shared history with it."""


# Settings that `git diff` reads and no flag overrides, pinned so a user's config can't move the id.
PINNED = ("-c", "diff.suppressBlankEmpty=false", "-c", "core.quotePath=true")


def _run(root: Path, *args: str, stdin: bytes | None = None) -> subprocess.CompletedProcess[bytes]:
    try:
        return subprocess.run(["git", *PINNED, *args], cwd=root, input=stdin, capture_output=True,
                              check=False, timeout=TIMEOUT)  # fmt: skip
    except (OSError, subprocess.TimeoutExpired) as error:
        raise ReviewError(f"`git {args[0]}` couldn't run: {error}") from error


def _has_ref(root: Path, ref: str) -> bool:
    return _run(root, "rev-parse", "-q", "--verify", f"{ref}^{{commit}}").returncode == 0


def base(root: Path) -> str:
    """The base branch's ref: origin's main, then the local one, then master likewise, then
    `origin/HEAD`. Raises ReviewError when none of them exists."""
    for name in commits.BASE_BRANCHES:
        for ref in (f"refs/remotes/origin/{name}", f"refs/heads/{name}"):
            if _has_ref(root, ref):
                return ref
    if _has_ref(root, "refs/remotes/origin/HEAD"):
        return "refs/remotes/origin/HEAD"
    raise ReviewError(NO_BASE)


def _failed(what: str, result: subprocess.CompletedProcess[bytes]) -> ReviewError:
    detail = result.stderr.decode(errors="replace").strip() or f"exit {result.returncode}"
    return ReviewError(f"{what} failed: {detail}")


def _outside(root: Path, folder: Path) -> list[str]:
    """The pathspec for everything but the ticket's folder."""
    exclude = Path(folder).resolve().relative_to(Path(root).resolve()).as_posix()
    return ["--", ".", f":(exclude){exclude}"]


def _changed(root: Path, *pathspec: str) -> list[str]:
    # A setting must not hide a submodule's edits or moved commit. Its untracked files are left out:
    # the superproject can neither commit nor ignore them.
    listed = _run(
        root, "status", "--porcelain", "-z", "--untracked-files=all", "--ignore-submodules=untracked", *pathspec
    )
    if listed.returncode != 0:
        raise _failed("`git status`", listed)
    entries = iter(listed.stdout.decode(errors="replace").split("\0"))
    paths = []
    for entry in entries:
        if not entry:
            continue
        paths.append(entry[3:])
        if entry[0] in "RC" or entry[1] in "RC":
            next(entries, None)  # a rename or copy's old path follows its new one, whichever column says so
    return paths


def uncommitted(root: Path, folder: Path) -> list[str]:
    """The paths outside the ticket's folder with uncommitted changes: staged, unstaged or untracked."""
    return _changed(root, *_outside(root, folder))


def is_committed(root: Path, path: Path) -> bool:
    """Whether the file has no uncommitted changes."""
    return not _changed(root, "--", Path(path).resolve().relative_to(Path(root).resolve()).as_posix())


def patch_id(root: Path, folder: Path, ref: str | None = None) -> str | None:
    """The patch id of the branch's diff against its base, leaving out `folder`.

    None when that diff is empty. `ref` is the base, found with `base` when not given.
    """
    ref = ref or base(root)
    merged = _run(root, "merge-base", "HEAD", ref)
    if merged.returncode == 1 and not merged.stderr.strip():
        raise ReviewError(
            f"the branch shares no history with {ref}. In a shallow clone, fetch the history "
            "first: `git fetch --unshallow`."
        )
    if merged.returncode != 0:
        raise _failed(f"`git merge-base HEAD {ref}`", merged)
    merge_base = merged.stdout.decode().strip()
    diff = _run(root, "diff", *DIFF_FLAGS, merge_base, "HEAD", *_outside(root, folder))
    if diff.returncode != 0:
        raise _failed("`git diff`", diff)
    if not diff.stdout.strip():
        return None
    # --verbatim keeps whitespace: --stable strips it, and indentation can change what code does.
    ids = _run(root, "patch-id", "--verbatim", stdin=diff.stdout)
    if ids.returncode != 0 and b"verbatim" in ids.stderr:
        raise ReviewError("`git patch-id --verbatim` needs git 2.39 or later")
    if ids.returncode != 0:
        raise _failed("`git patch-id`", ids)
    lines = ids.stdout.decode().splitlines()
    if len(lines) != 1 or not lines[0].split():
        raise ReviewError(f"`git patch-id` gave {len(lines)} lines for the diff, not one")
    return lines[0].split()[0]
