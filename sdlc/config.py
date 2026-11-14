"""Read a project's `.claude/sdlc.yaml`, with a default for everything it leaves out."""

from __future__ import annotations

import copy
import re
from pathlib import Path
from typing import Any

from sdlc import yamlish

FILE = Path(".claude") / "sdlc.yaml"
WORKTREE_MODES = ("never", "when-busy", "always")

DEFAULTS: dict[str, Any] = {
    "tracker": "github",
    "ticket_pattern": r"\d+",
    "features_dir": "docs/features",
    "open_paths": ["docs/**"],
    "protected_paths": [],
    "test_globs": ["**/tests/**"],
    "gates": [],
    "tier_rules": [],
    "breaking_paths": [],
    "worktrees": {"mode": "never", "dir": "../{repo}-worktrees", "setup": []},
    "mutation": {"ci_only": False, "tools": []},
    "models": {},
    "require_ticket": False,
    "exempt_branches": [],
}
LISTS = (
    "open_paths", "protected_paths", "test_globs", "gates", "tier_rules", "breaking_paths",
    "exempt_branches",
)  # fmt: skip
NESTED = ("worktrees", "mutation")


class ConfigError(ValueError):
    """The project's settings file can't be used as it is."""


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
    cfg["gates"] = [_command(item) for item in cfg["gates"]]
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
        raise ConfigError(
            f"{path}: `worktrees.mode` is `{cfg['worktrees']['mode']}`, not one of {WORKTREE_MODES}"
        )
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
