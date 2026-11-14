"""One or two lines on where the current branch's ticket stands, for the start of a session."""

from __future__ import annotations

from pathlib import Path

from sdlc import config, githooks, lookup, status


def summary(cwd: Path) -> str | None:
    """The state of the ticket on the current branch, or None when there is nothing to say."""
    try:
        found = lookup.locate(Path(cwd))
    except (config.ConfigError, lookup.FolderError) as error:
        return f"sdlc: can't read this project's state. {error}"
    if found.folder is None:
        if found.config is not None and lookup.lacks_ticket(found.config, found.branch):
            return (
                f"sdlc: branch `{found.branch}` has no ticket, and this project requires one, "
                f"so source edits outside {found.config['open_paths']} are refused. "
                "Start one with /sdlc:triage."
            )
        return None
    try:
        data = status.load(found.folder)
    except status.StatusError as error:
        return f"sdlc: can't read this ticket's state. {error}"

    open_branches = sum(
        entry.get("open") or 0 for entry in data["grill"].values() if isinstance(entry, dict)
    )
    lines = [
        f"sdlc: issue #{data['issue']} ({data['slug']}), tier {data['tier']}, "
        f"stage {data['stage']}, {open_branches} open grill blockers and majors. "
        "Run /sdlc:next to carry on."
    ]
    for name in status.mismatches(data, found.folder):
        lines.append(f"sdlc: {name}.md changed since it was accepted. Accept it again.")
    hooks = githooks.state(found.root)
    if hooks != "installed":
        lines.append(
            f"sdlc: the git hooks that check commit messages are {hooks} here. "
            "Run /sdlc:init to install them."
        )
    return "\n".join(lines)
