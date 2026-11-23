"""One or two lines on where the current branch's ticket stands, for the start of a session."""

from __future__ import annotations

from pathlib import Path

from sdlc import config, githooks, lookup, status

_HOOK_LINES = {
    "missing": lambda: "the git hooks aren't set up here. Run `sdlc hooks install`.",
    "old": lambda: "the old git hooks are in place here. Run `sdlc hooks install` to move to the pre-commit config.",
    "stale": lambda: (
        f"the hook config's sdlc `rev` isn't the plugin's version (`{githooks.REV}`). Run `sdlc hooks install`."
    ),
}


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

    lines = [
        f"sdlc: issue #{data['issue']} ({data['slug']}), tier {data['tier']}, "
        f"stage {data['stage']}{', autopilot on' if data['autopilot'] else ''}. Run /sdlc:next to carry on."
    ]
    for name in status.mismatches(data, found.folder):
        lines.append(f"sdlc: {name}.md changed since it was accepted. Accept it again.")
    hooks = githooks.state(found.root)
    if hooks not in ("installed", "other"):
        lines.append(f"sdlc: {_HOOK_LINES[hooks]()}")
    return "\n".join(lines)
