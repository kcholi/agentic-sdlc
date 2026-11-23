"""Set up sdlc's git hooks through a pre-commit config, which prek or pre-commit installs (#49).

The config names this repo's hook manifest at the plugin's release tag, so it can be committed and
works for anyone who clones the project. A config sdlc didn't write is never edited: the lines to
add are printed instead, as they are for lefthook and husky. The scripts that older versions wrote
into `.git/hooks` are removed only when a tool is about to install in their place.
"""

from __future__ import annotations

import functools
import json
import re
import shlex
import shutil
import subprocess
from pathlib import Path

MARKER = "# sdlc-managed"
CONFIG = ".pre-commit-config.yaml"
OTHERS = {"lefthook": ("lefthook.yml", "lefthook.yaml", ".lefthook.yml"), "husky": (".husky",)}
TOOLS = ("prek", "pre-commit")
IDS = ("sdlc-commit-msg", "sdlc-pre-push")
HOOK_NAMES = ("commit-msg", "pre-push")
TIMEOUT = 300

PLUGIN_MANIFEST = Path(__file__).resolve().parent.parent / ".claude-plugin" / "plugin.json"


@functools.cache
def _manifest() -> dict:
    return json.loads(PLUGIN_MANIFEST.read_text(encoding="utf-8"))


def _hooks_repo() -> str:
    return _manifest()["repository"]


def _rev() -> str:
    return f"v{_manifest()['version']}"


def __getattr__(name: str) -> str:
    """`HOOKS_REPO` and `REV`, read from plugin.json when first used. Reading it at import would break
    every `sdlc` command in a copy of this repo without the plugin's folder, such as a hook tool's."""
    if name == "HOOKS_REPO":
        return _hooks_repo()
    if name == "REV":
        return _rev()
    raise AttributeError(name)


# The repo line of sdlc's hooks in a config, and the rev line that follows it. A local copy of this repo
# (as tests use) counts too: it is matched by its last path segment. Quotes and a trailing comment,
# as `pre-commit autoupdate --freeze` leaves, are allowed.
_OUR_REPO = re.compile(r"""^\s*-\s*repo:\s*["']?\S*/agentic-sdlc(?:\.git)?/?["']?\s*(?:#.*)?$""")
_ANY_REPO = re.compile(r"^\s*-\s*repo:")
_FROZEN = re.compile(r"#\s*frozen:\s*(\S+)")
_REV = re.compile(r"""^(\s*rev:\s*)(["']?)([^\s"'#]+)\2(\s*(?:#.*)?)$""")

LEFTHOOK = """commit-msg:
  commands:
    sdlc:
      run: sdlc commit-msg {1}
pre-push:
  commands:
    sdlc:
      run: sdlc pre-push
      use_stdin: true
"""
HUSKY = """.husky/commit-msg:
sdlc commit-msg "$1"

.husky/pre-push:
sdlc pre-push "$@"
"""
BIN = Path(__file__).resolve().parent.parent / "bin" / "sdlc"
ON_PATH = (
    "These call `sdlc` directly, so it must be on the PATH: link it from the plugin, for example "
    f"`ln -s {shlex.quote(str(BIN))} ~/.local/bin/sdlc`. The link breaks when the plugin updates to a new folder."
)


class HooksError(RuntimeError):
    """The hooks couldn't be set up. The message is the full report, including what was done."""


def _git(root: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, check=False)


def hooks_dir(root: Path) -> Path | None:
    """The folder git runs hooks from, `core.hooksPath` included, or None outside a repository."""
    result = _git(root, "rev-parse", "--git-path", "hooks")
    if result.returncode != 0:
        return None
    path = Path(result.stdout.strip())
    return path if path.is_absolute() else (Path(root) / path).resolve()


def _repo_root(root: Path) -> Path | None:
    result = _git(root, "rev-parse", "--show-toplevel")
    return Path(result.stdout.strip()) if result.returncode == 0 else None


def _is_old(path: Path) -> bool:
    """One of the scripts that `sdlc hooks install` wrote before #49."""
    if not path.is_file():
        return False
    text = path.read_text(encoding="utf-8", errors="replace")
    return MARKER in text and "bin/sdlc" in text


def _rev_line(lines: list[str]) -> int | None:
    """The index of the `rev:` line of sdlc's repo, or None when the config has no such pair."""
    for index, line in enumerate(lines):
        if _OUR_REPO.match(line.rstrip("\n")):
            for at in range(index + 1, min(index + 4, len(lines))):
                if _ANY_REPO.match(lines[at]):
                    return None
                if _REV.match(lines[at].rstrip("\n")):
                    return at
            return None
    return None


def _our_rev(text: str) -> str | None:
    """The `rev:` of sdlc's repo in a config, or None when it has no such pair of lines."""
    lines = text.splitlines()
    at = _rev_line(lines)
    if at is None:
        return None
    found = _REV.match(lines[at])
    # `pre-commit autoupdate --freeze` writes a sha and names the tag in a comment.
    frozen = _FROZEN.search(found.group(4))
    return frozen.group(1) if frozen else found.group(3)


def state(root: Path) -> str:
    """`installed`, `stale`, `old`, `other` or `missing`, checked in this order: not a repo, the old
    scripts, no config (`other` with lefthook or husky), no hooks, a config sdlc wrote at another rev."""
    folder = hooks_dir(root)
    top = _repo_root(root)
    if folder is None or top is None:
        return "missing"
    if any(_is_old(folder / name) for name in HOOK_NAMES):
        return "old"
    path = top / CONFIG
    if not path.is_file():
        # lefthook or husky: sdlc can't tell whether its lines were added (D5), so it doesn't nag.
        return "other" if other_setup(top) else "missing"
    text = path.read_text(encoding="utf-8")
    if not all(re.search(rf"""id:\s*["']?{hook_id}["']?\s*(?:#.*)?$""", text, re.MULTILINE) for hook_id in IDS):
        return "missing"
    if not all((folder / name).is_file() for name in HOOK_NAMES):
        return "missing"
    if text.startswith(MARKER) and _our_rev(text) != _rev():
        return "stale"
    return "installed"


def _repo_block() -> str:
    return f"  - repo: {_hooks_repo()}\n    rev: {_rev()}\n    hooks:\n" + "".join(f"      - id: {i}\n" for i in IDS)


def _check_hooks(checks: list[str]) -> str:
    if not checks:
        return ""
    lines = ["  - repo: local\n", "    hooks:\n"]
    for number, gate in enumerate(checks, start=1):
        # Always double-quoted: a YAML 1.1 reader takes a plain `on` or `1.0` for a bool or a number.
        quoted = json.dumps(gate, ensure_ascii=False)
        lines += [
            f"      - id: check-{number}\n",
            f"        name: {quoted}\n",
            "        entry: sh\n",
            f'        args: ["-c", {quoted}]\n',
            "        language: system\n",
            "        pass_filenames: false\n",
            "        always_run: true\n",
            "        stages: [pre-push]\n",
        ]
    return "".join(lines)


def render(checks: list[str]) -> str:
    """The config that `install` writes."""
    return (
        f"{MARKER}: written by `sdlc hooks install`. Re-run it to update `rev`; add your own repos below.\n"
        "default_install_hook_types: [pre-commit, commit-msg, pre-push]\n"
        "repos:\n" + _repo_block() + _check_hooks(checks)
    )


def other_setup(top: Path) -> str | None:
    for tool, names in OTHERS.items():
        if any((top / name).exists() for name in names):
            return tool
    return None


def _set_rev(path: Path) -> bool:
    """Set the `rev:` under sdlc's repo to REV, keeping its quotes and comment. False with no such line."""
    lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
    at = _rev_line(lines)
    if at is None:
        return False
    found = _REV.match(lines[at].rstrip("\n"))
    ending = "\n" if lines[at].endswith("\n") else ""
    quote = found.group(2)
    comment = "" if _FROZEN.search(found.group(4)) else found.group(4)  # the tag replaces a frozen sha
    lines[at] = f"{found.group(1)}{quote}{_rev()}{quote}{comment}{ending}"
    path.write_text("".join(lines), encoding="utf-8")
    return True


def _not_applied(checks: list[str], owner: str) -> list[str]:
    if not checks:
        return []
    return [f"The checks were not applied, since {owner}: add them yourself: " + "; ".join(checks)]


def _remove_old_first(folder: Path, old: list[str]) -> list[str]:
    if not old:
        return []
    paths = ", ".join(str(folder / name) for name in old)
    return [
        f"First remove sdlc's old hook scripts ({paths}): otherwise the tool keeps them as `.legacy` and runs both."
    ]


def find_tool() -> str | None:
    """The hook tool to use: the first of prek and pre-commit on the PATH."""
    return next((name for name in TOOLS if shutil.which(name)), None)


def own_hooks_only(text: str) -> bool:
    """Whether a config names no hooks besides sdlc's own two."""
    ids = re.findall(r"""(?:^|[{,\s])id:\s*["']?([^\s"',}#]+)""", text, re.MULTILINE)
    return set(ids) <= set(IDS)


def install(root: Path, checks: list[str]) -> str:
    """Set up the hooks and return the report. Raises HooksError, carrying the report, for exit 1."""
    folder = hooks_dir(root)
    top = _repo_root(root)
    if folder is None or top is None:
        raise HooksError("this is not a git repository")
    path = top / CONFIG
    report: list[str] = []

    old = [name for name in HOOK_NAMES if _is_old(folder / name)]
    if path.is_file() and not path.read_text(encoding="utf-8").startswith(MARKER):
        lines = [
            f"config: yours, unchanged. Add sdlc's hooks to the `repos:` of {CONFIG}:\n",
            _repo_block(),
            *_remove_old_first(folder, old),
            "Then run `prek install --allow-missing-config` (or `pre-commit install --allow-missing-config`).",
            *_not_applied(checks, "this config isn't sdlc's"),
        ]
        return "\n".join(lines)
    other = other_setup(top)
    if other and not path.is_file():
        snippet = LEFTHOOK if other == "lefthook" else HUSKY
        note = "".join(
            f"\n{line}"
            for line in [*_remove_old_first(folder, old), *_not_applied(checks, f"{other} runs this project's hooks")]
        )
        return f"{other}: yours, unchanged. Add these lines:\n\n{snippet}\n{ON_PATH}{note}"

    if path.is_file() and checks:
        report.append("config: the config exists, so --check was not applied; add the command to it by hand")
    if not path.is_file():
        path.write_text(render(checks), encoding="utf-8")
        report.append("config: written")
    elif _our_rev(path.read_text(encoding="utf-8")) == _rev():
        report.append(f"config: already at {_rev()}")
    elif _set_rev(path):
        report.append(f"config: rev updated to {_rev()}")
    else:
        report.append("config: has no `rev:` under sdlc's repo, so it was left as it is")

    tool = find_tool()
    if tool is None:
        report.append("no tool: install prek (`uv tool install prek`) and run `sdlc hooks install` again")
        raise HooksError("\n".join(report))

    # Kept until the tool has installed, and put back if it fails, so the user is never left with none.
    saved = {name: ((folder / name).read_bytes(), (folder / name).stat().st_mode) for name in old}

    def restore(reason: str) -> HooksError:
        for name, (content, mode) in saved.items():
            (folder / name).write_bytes(content)
            (folder / name).chmod(mode)
        if saved:
            report.append(f"old hooks: kept ({', '.join(saved)})")
        report.append(reason)
        return HooksError("\n".join(report))

    try:
        for name in old:
            (folder / name).unlink()
    except OSError as error:
        raise restore(f"the old hooks couldn't be removed: {error}") from error

    # --allow-missing-config: the hooks folder is shared by every branch and worktree, and a checkout
    # without the config (an older branch, or a worktree made before it was committed) must still commit.
    try:
        result = subprocess.run([tool, "install", "--allow-missing-config"], cwd=top, capture_output=True,
                                text=True, check=False, timeout=TIMEOUT)  # fmt: skip
    except (OSError, subprocess.TimeoutExpired) as error:
        raise restore(f"`{tool} install` couldn't run: {error}") from error
    except BaseException:  # Ctrl-C during the install: never leave the user with no hooks
        restore("interrupted")
        raise
    if result.returncode != 0:
        reason = f"`{tool} install` failed:\n{(result.stdout + result.stderr).strip()}"
        if tool == "pre-commit" and _git(top, "config", "core.hooksPath").stdout.strip():
            reason += "\npre-commit won't install while core.hooksPath is set; prek will"
        raise restore(reason)
    if old:
        report.append(f"old hooks: removed ({', '.join(old)})")
    report.append(f"installed with {tool}")
    return "\n".join(report)
