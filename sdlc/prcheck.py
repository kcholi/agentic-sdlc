"""Judge a pull request for CI (#14): its branch names an open, tiered issue, and it closes that issue.

The judgement is pure. `sdlc pr-check` reads the branch, the description and the issue, and prints
what comes back from here.
"""

from __future__ import annotations

import re
from typing import Any

from sdlc import accept, paths, tracker

# GitHub's closing keywords, as whole words, an optional colon, then the short `#N` form.
_KEYWORDS = r"(?:close[sd]?|fix(?:e[sd])?|resolve[sd]?)"


def exempt(cfg: dict[str, Any], branch: str) -> bool:
    return paths.matches_any(branch, cfg["exempt_branches"])


def closes(body: str, ticket: str) -> bool:
    """Whether a line of the description closes `#<ticket>` with one of GitHub's keywords.

    Code and HTML comments don't count, as GitHub doesn't read them. The prose is found by the same
    reader that `sdlc accept` uses for a design's open decisions: fences, comment blocks and code spans.
    """
    pattern = re.compile(rf"(?<![\w/`]){_KEYWORDS}:?[ \t]+#{re.escape(ticket)}(?!\d)", re.IGNORECASE)
    return any(pattern.search(line) for _, line in accept._prose_lines(body))


def problems(cfg: dict[str, Any], branch: str, body: str, issue: tracker.Issue | None, ticket: str | None) -> list[str]:
    """What stops the PR, in order. `issue` is None when the ticket's issue doesn't exist."""
    if ticket is None:
        return [
            f"branch `{branch}` doesn't start with a ticket id (ticket_pattern `{cfg['ticket_pattern']}`). "
            "Start the work with /sdlc:triage, or rename the branch to begin with its issue's number"
        ]
    if issue is not None:
        ticket = issue.id  # The tracker's own form of the number: `014` on a branch is issue #14.
    found = []
    if issue is None:
        found.append(f"issue #{ticket} doesn't exist")
    else:
        if issue.state != "OPEN":
            found.append(f"issue #{ticket} is closed. Reopen it, or name the open issue this work is for")
        if not any(label in tracker.TIER_LABELS for label in issue.labels):
            found.append(
                f"issue #{ticket} has no tier label (tier:0, tier:1 or tier:2). Give it one with /sdlc:triage {ticket}"
            )
    if not closes(body, ticket):
        found.append(f"the PR's description doesn't close #{ticket}. Add `Closes #{ticket}` to it")
    return found


def tier_of(issue: tracker.Issue) -> str:
    return next(label for label in issue.labels if label in tracker.TIER_LABELS)
