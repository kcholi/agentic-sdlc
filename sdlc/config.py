"""Read a project's `.claude/sdlc.yaml`, with a default for everything it leaves out."""

from __future__ import annotations

import copy
import re
import sys
from pathlib import Path, PurePosixPath
from typing import Any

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
    "exempt_branches": [],
    "architecture": None,
}
LISTS = (
    "open_paths", "protected_paths", "test_globs", "tier_rules", "breaking_paths",
    "exempt_branches",
)  # fmt: skip
NESTED = ("worktrees", "mutation")
# Removed in #50: the checks run from .pre-commit-config.yaml. Kept only for `sdlc hooks install` to move.
LEGACY = "gates"

_warned = False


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


def load(root: Path) -> dict[str, Any]:
    cfg = copy.deepcopy(DEFAULTS)
    path = Path(root) / FILE
    if not path.is_file():
        return cfg
    try:
        raw = yamlish.loads(path.read_text(encoding="utf-8"))
    except yamlish.YamlishError as error:
        raise ConfigError(f"{path}: {error}") from error
    for key, value in raw.items():
        if key == LEGACY:
            if value is not None and not isinstance(value, list):
                raise ConfigError(f"{path}: `{key}` must be a list")
            cfg["legacy_gates"] = [_command(item) for item in value or []]
            _warn_legacy(root)
            continue
        if key not in DEFAULTS:
            raise ConfigError(f"{path}: `{key}` is not a setting. Settings: {sorted(DEFAULTS)}")
        if key in NESTED:
            value = value or {}
            if not isinstance(value, dict):
                raise ConfigError(f"{path}: `{key}` must be a map")
            for sub in value:
                if sub not in DEFAULTS[key]:
                    raise ConfigError(f"{path}: `{key}.{sub}` is not a setting")
            cfg[key].update(value)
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
