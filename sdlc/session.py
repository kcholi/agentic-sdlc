"""One or two lines on where the current branch's ticket stands, for the start of a session."""

from __future__ import annotations

from pathlib import Path

import sdlc
from sdlc import config, githooks, lookup, status

_HOOK_LINES = {
    "missing": lambda: "the git hooks aren't set up here. Run `sdlc hooks install`.",
    "old": lambda: "the old git hooks are in place here. Run `sdlc hooks install` to move to the pre-commit config.",
    "stale": lambda: (
        f"the hook config's sdlc `rev` isn't the plugin's version (`{githooks.REV}`). Run `sdlc hooks install`."
    ),
}


def summary(cwd: Path, *, settings_notice: bool = True) -> str | None:
    """The state of the ticket on the current branch, or None when there is nothing to say.

    With `settings_notice`, a last line names the keys this plugin ignores in settings written for a
    newer sdlc. `sdlc status` leaves it out: the skills read its output, and the loader's notice is on
    its stderr.
    """
    try:
        found = lookup.locate(Path(cwd))
    except (config.ConfigError, lookup.FolderError) as error:
        return f"sdlc: can't read this project's state. {error}"
    lines = _ticket_lines(found)
    ignored = (found.config or {}).get("ignored_keys")
    if settings_notice and ignored:
        names = ", ".join(f"`{name}`" for name in ignored)
        lines.append(
            f"sdlc: this project's settings are written for sdlc v{found.config['sdlc_version']} and this "
            f"plugin is v{sdlc.__version__}, so these keys are ignored: {names}. Update the plugin."
        )
    return "\n".join(lines) or None


def _ticket_lines(found: lookup.Located) -> list[str]:
    if found.folder is None:
        if found.config is not None and lookup.lacks_ticket(found.config, found.branch):
            return [
                f"sdlc: branch `{found.branch}` has no ticket, and this project requires one, "
                f"so source edits outside {found.config['open_paths']} are refused. "
                "Start one with /sdlc:triage."
            ]
        return []
    try:
        data = status.load(found.folder)
    except status.StatusError as error:
        return [f"sdlc: can't read this ticket's state. {error}"]

    lines = [
        f"sdlc: issue #{data['issue']} ({data['slug']}), tier {data['tier']}, "
        f"stage {data['stage']}{', autopilot on' if data['autopilot'] else ''}. Run /sdlc:next to carry on."
    ]
    for name in status.mismatches(data, found.folder):
        lines.append(f"sdlc: {name}.md changed since it was accepted. Accept it again.")
    hooks = githooks.state(found.root)
    if hooks not in ("installed", "other"):
        lines.append(f"sdlc: {_HOOK_LINES[hooks]()}")
    return lines
