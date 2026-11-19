"""The one module that talks to the issue tracker.

Only GitHub is built. Everything else in the plugin calls a tracker through the methods here and
treats a ticket's id as text, so another tracker is one more class in this file.
"""

from __future__ import annotations

import json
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


class TrackerError(RuntimeError):
    """The tracker couldn't be reached, or refused."""


@dataclass(frozen=True)
class Issue:
    id: str
    title: str
    body: str
    state: str
    labels: list[str]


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
        reply = self._run("issue", "view", issue, "--json", "number,title,body,state,labels")
        try:
            raw = json.loads(reply)
            if not isinstance(raw["state"], str):
                raise TypeError("`state` is not text")
            return Issue(
                id=str(raw["number"]),
                title=raw["title"],
                body=raw.get("body") or "",
                state=raw["state"],
                labels=[label["name"] for label in raw.get("labels") or []],
            )
        except (ValueError, KeyError, TypeError) as error:
            message = f"`gh issue view` gave a reply that can't be read: {error}"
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
