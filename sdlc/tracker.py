"""The one module that talks to the issue tracker.

Only GitHub is built. Everything else in the plugin calls a tracker through the methods here and
treats a ticket's id as text, so another tracker is one more class in this file.
"""

from __future__ import annotations

import json
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from sdlc import status

GH = "gh"
TIER_LABELS = {
    "tier:0": ("ededed", "No document: an issue and a PR"),
    "tier:1": ("c5def5", "A short design.md"),
    "tier:2": ("5319e7", "A full design.md and one review pass"),
}
STAGE_COLOR = "0e8a16"
# What `gh issue view` says for a number that is neither an issue nor a PR. Older gh versions say
# "Could not resolve to an Issue with the number of N", newer ones "... an issue or pull request ...".
UNKNOWN_NUMBER = re.compile(r"Could not resolve to an issue", re.IGNORECASE)


class TrackerError(RuntimeError):
    """The tracker couldn't be reached, or refused."""


@dataclass(frozen=True)
class Issue:
    id: str
    title: str
    body: str
    state: str
    labels: list[str]


ISSUE_FIELDS = "number,title,body,state,labels"


def _issue(raw: Any) -> Issue:
    """One issue from gh's JSON. Raises ValueError, KeyError or TypeError when it can't be read."""
    if not isinstance(raw, dict):
        raise TypeError("an issue is not an object")
    if not isinstance(raw["state"], str):
        raise TypeError("`state` is not text")
    if not isinstance(raw["title"], str):
        raise TypeError("`title` is not text")
    return Issue(
        id=str(raw["number"]),
        title=raw["title"],
        body=raw.get("body") or "",
        state=raw["state"],
        labels=[label["name"] for label in raw.get("labels") or []],
    )


def get(cfg: dict[str, Any], root: Path) -> GitHub:
    if cfg["tracker"] != "github":
        raise TrackerError(f"the tracker `{cfg['tracker']}` isn't built. Only `github` is.")
    return GitHub(Path(root))


class GitHub:
    def __init__(self, root: Path) -> None:
        self.root = root

    def _run(self, *args: str) -> str:
        try:
            result = subprocess.run([GH, *args], cwd=self.root, capture_output=True, text=True, timeout=60, check=False)
        except FileNotFoundError as error:
            raise TrackerError("`gh` is not installed or not on the path") from error
        except subprocess.TimeoutExpired as error:
            raise TrackerError(f"`gh {' '.join(args[:2])}` timed out") from error
        if result.returncode != 0:
            detail = result.stderr.strip() or result.stdout.strip()
            raise TrackerError(f"`gh {' '.join(args[:2])}` failed: {detail}")
        return result.stdout.strip()

    def ensure_labels(self) -> None:
        for name, (color, description) in TIER_LABELS.items():
            self._run("label", "create", name, "--color", color, "--description", description, "--force")
        for stage in status.STAGES:
            self._run(
                "label", "create", f"stage:{stage}", "--color", STAGE_COLOR,
                "--description", f"sdlc stage: {stage}", "--force",
            )  # fmt: skip

    def create_issue(self, title: str, body: str) -> str:
        url = self._run("issue", "create", "--title", title, "--body", body)
        return url.splitlines()[-1].rstrip("/").rsplit("/", 1)[-1]

    def get_issue(self, issue: str) -> Issue:
        reply = self._run("issue", "view", issue, "--json", ISSUE_FIELDS)
        try:
            return _issue(json.loads(reply))
        except (ValueError, KeyError, TypeError) as error:
            message = f"`gh issue view` gave a reply that can't be read: {error}"
            raise TrackerError(message) from error

    def find_issue(self, issue: str) -> Issue | None:
        """The issue, or None when GitHub has no issue with that number. Any other failure raises."""
        try:
            return self.get_issue(issue)
        except TrackerError as error:
            if UNKNOWN_NUMBER.search(str(error)):
                return None
            raise

    def search_issues(self, query: str, limit: int = 10) -> list[Issue]:
        """Open issues that GitHub's issue search matches for `query`, best match first."""
        reply = self._run(
            "issue", "list", "--state", "open", "--search", query,
            "--json", ISSUE_FIELDS, "--limit", str(limit),
        )  # fmt: skip
        try:
            raw = json.loads(reply)
            if not isinstance(raw, list):
                raise TypeError("it is not a list")
            return [_issue(entry) for entry in raw]
        except (ValueError, KeyError, TypeError) as error:
            message = f"`gh issue list` gave a reply that can't be read: {error}"
            raise TrackerError(message) from error

    def set_labels(self, issue: str, tier: int, stage: str) -> None:
        """Make the issue carry exactly one tier label and one stage label. Others are kept."""
        wanted = [f"tier:{tier}", f"stage:{stage}"]
        current = self.get_issue(issue).labels
        add = [label for label in wanted if label not in current]
        remove = [label for label in current if label.startswith(("tier:", "stage:")) and label not in wanted]
        if not add and not remove:
            return
        args = ["issue", "edit", issue]
        if add:
            args += ["--add-label", ",".join(add)]
        if remove:
            args += ["--remove-label", ",".join(remove)]
        try:
            self._run(*args)
        except TrackerError as error:
            if not add or "not found" not in str(error):
                raise
            # A project set up by an older plugin lacks the newer labels: create them, then retry once.
            self.ensure_labels()
            self._run(*args)

    def create_draft_pr(self, branch: str, base: str, title: str, issue: str) -> str:
        body = f"Closes #{issue}\n\nOpened by `/sdlc:triage`. `/sdlc:ship` fills this in."
        out = self._run(
            "pr", "create", "--draft", "--head", branch, "--base", base,
            "--title", title, "--body", body,
        )  # fmt: skip
        return out.splitlines()[-1]

    def pr_merged(self, branch: str) -> bool:
        raw = json.loads(self._run("pr", "view", branch, "--json", "number,state,isDraft,url"))
        return raw["state"] == "MERGED"

    def set_pr_body(self, branch: str, body: str) -> None:
        raw = json.loads(self._run("pr", "view", branch, "--json", "number,state,isDraft,url"))
        self._run(
            "api", "-X", "PATCH", f"repos/{{owner}}/{{repo}}/pulls/{raw['number']}",
            "-f", f"body={body}",
        )  # fmt: skip

    def pr_url(self, branch: str) -> str:
        raw = json.loads(self._run("pr", "view", branch, "--json", "number,state,isDraft,url"))
        return raw["url"]

    def mark_ready(self, branch: str) -> None:
        self._run("pr", "ready", branch)
