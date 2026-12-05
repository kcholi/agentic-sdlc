"""Read a project's `.claude/sdlc.yaml`, with a default for everything it leaves out."""

from __future__ import annotations

import copy
import re
import sys
from pathlib import Path, PurePosixPath
from typing import Any

import sdlc
from sdlc import githooks, yamlish

FILE = Path(".claude") / "sdlc.yaml"
WORKTREE_MODES = ("never", "when-busy", "always")

DEFAULTS: dict[str, Any] = {
    "tracker": "github",
    "ticket_pattern": r"\d+",
    "features_dir": "docs/features",
    "open_paths": ["docs/**"],
    "protected_paths": [],
    "test_globs": ["**/tests/**"],
    "tier_rules": [],
    "breaking_paths": [],
    "worktrees": {"mode": "never", "dir": "../{repo}-worktrees", "setup": []},
    "mutation": {"ci_only": False, "tools": []},
    "models": {},
    "require_ticket": False,
    "ship_tidy": True,
    "exempt_branches": [],
    "architecture": None,
    "sdlc_version": None,
}
LISTS = (
    "open_paths", "protected_paths", "test_globs", "tier_rules", "breaking_paths",
    "exempt_branches",
)  # fmt: skip
NESTED = ("worktrees", "mutation")
# Removed in #50: the checks run from .pre-commit-config.yaml. Kept only for `sdlc hooks install` to move.
LEGACY = "gates"
# Each number is bounded: Python refuses to read one of thousands of digits, with an error that isn't ours.
VERSION = re.compile(r"[0-9]{1,9}\.[0-9]{1,9}\.[0-9]{1,9}")
WAYS_OUT = (
    "If a newer sdlc added it, set `sdlc_version` to that version and an older sdlc will ignore the key, "
    "or update this one: `sdlc hooks install` moves the git hooks, `sdlc ci-workflow`'s output replaces "
    "the CI check, and the plugin updates in Claude Code."
)

_warned = False
_warned_ignored = False


class ConfigError(ValueError):
    """The project's settings file can't be used as it is."""


def _warn_legacy(root: Path) -> None:
    global _warned
    if _warned:
        return
    _warned = True
    if (Path(root) / githooks.CONFIG).is_file():
        advice = (
            "the checks run from .pre-commit-config.yaml. Add any that are missing there as `repo: local` "
            "hooks, then remove the key."
        )
    else:
        advice = "run `sdlc hooks install`, which moves them into .pre-commit-config.yaml, then remove the key."
    print(f"sdlc: `gates` in .claude/sdlc.yaml is no longer read: {advice}", file=sys.stderr)


def _written_for(raw: dict[str, Any], path: Path) -> str | None:
    """The sdlc version the file says it was written for, or None when it names none."""
    value = raw.get("sdlc_version")
    if value is None:
        return None
    if not isinstance(value, str) or not VERSION.fullmatch(value):
        raise ConfigError(f"{path}: `sdlc_version` must be a version such as 0.9.0, not {value!r}")
    return value


def _numbers(version: str) -> tuple[int, ...]:
    return tuple(int(part) for part in version.split("."))


def _warn_ignored(written_for: str, ignored: list[str]) -> None:
    global _warned_ignored
    if _warned_ignored:
        return
    _warned_ignored = True
    names = ", ".join(f"`{name}`" for name in ignored)
    print(
        f"sdlc: {FILE.as_posix()} is written for sdlc v{written_for} and this is v{sdlc.__version__}, "
        f"so these keys are ignored: {names}. Update this sdlc to use them.",
        file=sys.stderr,
    )


def load(root: Path) -> dict[str, Any]:
    cfg = copy.deepcopy(DEFAULTS)
    path = Path(root) / FILE
    if not path.is_file():
        return cfg
    try:
        raw = yamlish.loads(path.read_text(encoding="utf-8"))
    except yamlish.YamlishError as error:
        raise ConfigError(f"{path}: {error}") from error
    # A file written for a newer sdlc may hold keys this one doesn't know. They are left out, not refused (#86).
    written_for = _written_for(raw, path)
    newer = written_for is not None and _numbers(written_for) > _numbers(sdlc.__version__)
    ignored: list[str] = []
    for key, value in raw.items():
        if key == LEGACY:
            if value is not None and not isinstance(value, list):
                raise ConfigError(f"{path}: `{key}` must be a list")
            cfg["legacy_gates"] = [_command(item) for item in value or []]
            _warn_legacy(root)
            continue
        if key not in DEFAULTS:
            if not newer:
                raise ConfigError(
                    f"{path}: `{key}` is not a setting in sdlc v{sdlc.__version__}. "
                    f"Settings: {sorted(DEFAULTS)}. {WAYS_OUT}"
                )
            ignored.append(key)
            continue
        if key in NESTED:
            value = value or {}
            if not isinstance(value, dict):
                raise ConfigError(f"{path}: `{key}` must be a map")
            unknown = [sub for sub in value if sub not in DEFAULTS[key]]
            if unknown and not newer:
                raise ConfigError(
                    f"{path}: `{key}.{unknown[0]}` is not a setting in sdlc v{sdlc.__version__}. {WAYS_OUT}"
                )
            ignored.extend(f"{key}.{sub}" for sub in unknown)
            cfg[key].update({sub: item for sub, item in value.items() if sub not in unknown})
        elif key in LISTS:
            if value is not None and not isinstance(value, list):
                raise ConfigError(f"{path}: `{key}` must be a list")
            cfg[key] = value or []
        elif key == "models":
            if value is not None and not isinstance(value, dict):
                raise ConfigError(f"{path}: `models` must be a map of agent to model")
            cfg[key] = value or {}
        else:
            cfg[key] = value
    cfg["worktrees"]["setup"] = [_command(item) for item in cfg["worktrees"]["setup"] or []]
    _validate(cfg, path)
    if ignored:
        cfg["ignored_keys"] = ignored
        _warn_ignored(written_for, ignored)
    return cfg


def _command(item: Any) -> str:
    """A command as text. `true` and `false` are commands too, though they read as yes and no."""
    if isinstance(item, bool):
        return "true" if item else "false"
    return str(item)


def _validate(cfg: dict[str, Any], path: Path) -> None:
    if cfg["worktrees"]["mode"] not in WORKTREE_MODES:
        raise ConfigError(f"{path}: `worktrees.mode` is `{cfg['worktrees']['mode']}`, not one of {WORKTREE_MODES}")
    pattern = cfg["ticket_pattern"]
    try:
        re.compile(str(pattern))
    except re.error as error:
        message = f"{path}: `ticket_pattern` is not a regular expression: {error}"
        raise ConfigError(message) from error
    cfg["ticket_pattern"] = str(pattern)
    if not isinstance(cfg["features_dir"], str) or not cfg["features_dir"]:
        raise ConfigError(f"{path}: `features_dir` must be a path")
    if not isinstance(cfg["require_ticket"], bool):
        raise ConfigError(f"{path}: `require_ticket` must be true or false")
    if not isinstance(cfg["ship_tidy"], bool):
        raise ConfigError(f"{path}: `ship_tidy` must be true or false")
    for entry in cfg["exempt_branches"]:
        if not isinstance(entry, str):
            raise ConfigError(f"{path}: `exempt_branches` entries must be text, not {entry!r}")
    if cfg["architecture"] is not None and not _inside_repo(cfg["architecture"]):
        raise ConfigError(
            f"{path}: `architecture` must be a path inside the repo, relative, with `/` between parts "
            f"and no padding, not {cfg['architecture']!r}"
        )


def _inside_repo(value: Any) -> bool:
    """Unpadded text that names a relative path, with `/` between parts and no `..`, home or drive."""
    if not isinstance(value, str) or not value or value != value.strip():
        return False
    if "\\" in value or value == "~" or value.startswith("~/") or re.match(r"[A-Za-z]:[/\\]", value):
        return False
    relative = PurePosixPath(value)
    return not relative.is_absolute() and ".." not in relative.parts
