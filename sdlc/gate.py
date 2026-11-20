"""May this file be edited now?

The gate blocks a source edit on a ticket's branch until the ticket's design is accepted. It fails
open: a broken settings or status file gives a warning, never a block, so a bad file can't stop
work.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from sdlc import bypass, config, lookup, paths, status

BUILD = status.STAGES.index("build")


@dataclass(frozen=True)
class Decision:
    blocked: bool = False
    message: str | None = None
    warning: str | None = None


def _without_ticket(found: lookup.Located, relative: str, session_id: str | None) -> Decision:
    """A branch whose name has no ticket: refused when the project requires one."""
    cfg = found.config
    if not lookup.lacks_ticket(cfg, found.branch):
        return Decision()
    if paths.matches_any(relative, cfg["open_paths"]) or bypass.is_granted(found.root, session_id):
        return Decision()
    message = (
        f"sdlc gate: branch `{found.branch}` has no ticket, and this project requires one. "
        f"`{relative}` is outside the open paths {cfg['open_paths']}, so the edit is refused; "
        "`.claude/sdlc.yaml` is under the same gate. "
        "Start a ticket with /sdlc:triage. "
        "Only the author can open the gate, with /sdlc:bypass <reason>."
    )
    return Decision(blocked=True, message=message)


def decide(cwd: Path, file_path: Path, session_id: str | None) -> Decision:
    try:
        found = lookup.locate(Path(cwd))
    except (config.ConfigError, lookup.FolderError) as error:
        return Decision(warning=f"sdlc gate: not checking this edit. {error}")
    if found.root is None or found.config is None:
        return Decision()

    target = Path(file_path)
    if not target.is_absolute():
        target = Path(cwd) / target
    try:
        relative = target.resolve().relative_to(found.root.resolve()).as_posix()
    except ValueError:
        return Decision()

    if found.ticket is None:
        return _without_ticket(found, relative, session_id)
    if found.folder is None:
        return Decision()

    try:
        data = status.load(found.folder)
    except status.StatusError as error:
        return Decision(warning=f"sdlc gate: not checking this edit. {error}")

    changed = status.mismatches(data, found.folder)
    warning = None
    if changed:
        names = ", ".join(f"{name}.md" for name in changed)
        warning = (
            f"sdlc gate: {names} changed since it was accepted. "
            "Accept it again with /sdlc:next before the work goes on."
        )

    cfg = found.config
    features = cfg["features_dir"].strip("/")
    open_now = (
        data["tier"] == 0
        or status.STAGES.index(data["stage"]) >= BUILD
        or relative.startswith(features + "/")
        or paths.matches_any(relative, cfg["open_paths"])
        or bypass.is_granted(found.root, session_id)
    )
    if open_now:
        return Decision(warning=warning)

    message = (
        f"sdlc gate: issue #{data['issue']} is tier {data['tier']} at stage `{data['stage']}`. "
        f"Source edits open once the design is accepted, and `{relative}` is outside "
        f"`{features}/` and the open paths {cfg['open_paths']}. "
        "Run /sdlc:next to carry on with the current stage. "
        "Only the author can open the gate early, with /sdlc:bypass <reason>."
    )
    return Decision(blocked=True, message=message, warning=warning)
