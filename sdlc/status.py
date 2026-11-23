"""Read and write a feature folder's `status.yaml`, the record of tier, stage and acceptance.

Nothing here is a commit's SHA: a rebase gives every commit a new one. An acceptance is recorded
as the artifact's content hash, which depends only on the file's text.
"""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

from sdlc import yamlish

FILE = "status.yaml"
STAGES = ("triage", "design", "build", "review", "done")
ARTIFACTS = ("design",)
PHASES = ("red", "green", "done")
MAX_TIER = 2
RISKY_SCORE = 3  # a rubric score that always goes to the author

# Read from tickets started before issue #40, which had three documents and tiers up to 3.
LEGACY_ARTIFACTS = ("intent", "spec", "plan")
LEGACY_STAGES = ("intent", "spec", "grill-spec", "plan", "grill-plan")
LEGACY_TIER = 3


class StatusError(ValueError):
    """The status file is missing, unreadable, or asked to hold something invalid."""


def new(issue: str, slug: str, tier: int, reasons: list[str]) -> dict[str, Any]:
    _check_tier(tier)
    return {
        "issue": str(issue),
        "slug": slug,
        "tier": tier,
        "tier_reasons": list(reasons),
        "scores": None,
        "autopilot": False,
        "stage": "triage",
        "accepted": {},
        "build": {},
        "bypasses": [],
        "reviewed_patch": None,
        "brief_url": None,
    }


def load(folder: Path) -> dict[str, Any]:
    path = Path(folder) / FILE
    if not path.is_file():
        raise StatusError(f"no {FILE} in {folder}")
    try:
        raw = yamlish.loads(path.read_text(encoding="utf-8"))
    except yamlish.YamlishError as error:
        raise StatusError(f"{path}: {error}") from error
    for key in ("issue", "tier", "stage"):
        if key not in raw:
            raise StatusError(f"{path}: the key `{key}` is missing")
    tier = MAX_TIER if raw["tier"] == LEGACY_TIER and not isinstance(raw["tier"], bool) else raw["tier"]
    data = new(raw["issue"], raw.get("slug") or "", tier, raw.get("tier_reasons") or [])
    stage = "design" if raw["stage"] in LEGACY_STAGES else raw["stage"]
    _check_stage(stage)
    data["stage"] = stage
    for key in ("accepted", "build"):
        data[key] = raw.get(key) or {}
    data["bypasses"] = raw.get("bypasses") or []
    data["reviewed_patch"] = raw.get("reviewed_patch")
    data["brief_url"] = raw.get("brief_url")
    data["autopilot"] = raw.get("autopilot") is True
    data["scores"] = raw.get("scores") if valid_scores(raw.get("scores")) else None
    for entry in data["accepted"].values():
        if isinstance(entry, dict) and "hash" in entry:
            entry["hash"] = str(entry["hash"])
    return data


def save(folder: Path, data: dict[str, Any]) -> None:
    _check_tier(data["tier"])
    _check_stage(data["stage"])
    (Path(folder) / FILE).write_text(yamlish.dumps(data), encoding="utf-8")


def valid_scores(scores: Any) -> bool:
    """Whether these are the rubric's three scores: blast radius, newness, reversibility."""
    return (
        isinstance(scores, list)
        and len(scores) == 3
        and all(isinstance(score, int) and not isinstance(score, bool) and 0 <= score <= 3 for score in scores)
    )


def set_stage(data: dict[str, Any], stage: str) -> None:
    _check_stage(stage)
    data["stage"] = stage


def content_hash(path: Path) -> str:
    """The first 16 hex digits of the file's SHA-256, with line endings made the same."""
    text = Path(path).read_bytes().replace(b"\r\n", b"\n")
    return hashlib.sha256(text).hexdigest()[:16]


def record_acceptance(data: dict[str, Any], folder: Path, artifact: str, date: str, by: str | None = None) -> None:
    if artifact not in ARTIFACTS + LEGACY_ARTIFACTS:
        raise StatusError(f"`{artifact}` is not an artifact that is accepted: {ARTIFACTS}")
    path = Path(folder) / f"{artifact}.md"
    if not path.is_file():
        raise StatusError(f"{path.name} is not in {folder}")
    entry = {"hash": content_hash(path), "date": date}
    if by is not None:
        entry["by"] = by
    data["accepted"][artifact] = entry


def is_accepted(data: dict[str, Any], artifact: str) -> bool:
    return artifact in data["accepted"]


def design_accepted(data: dict[str, Any]) -> bool:
    """Whether the ticket's design is accepted. A legacy ticket's accepted plan stands in for it."""
    return "design" in data["accepted"] or "plan" in data["accepted"]


def mismatches(data: dict[str, Any], folder: Path) -> list[str]:
    """The accepted artifacts whose text no longer matches the hash recorded at acceptance."""
    out = []
    for artifact, entry in data["accepted"].items():
        path = Path(folder) / f"{artifact}.md"
        if not path.is_file() or content_hash(path) != entry.get("hash"):
            out.append(artifact)
    return out


def record_bypass(data: dict[str, Any], reason: str, date: str) -> None:
    if not reason.strip():
        raise StatusError("a bypass needs a reason")
    data["bypasses"].append({"date": date, "stage": data["stage"], "reason": reason.strip()})


def set_batch(data: dict[str, Any], batch: int, phase: str, failed: list[str] | None = None) -> None:
    if phase not in PHASES:
        raise StatusError(f"`{phase}` is not a batch phase: {PHASES}")
    data["build"] = {"batch": batch, "phase": phase, "failed": list(failed or [])}


def _check_tier(tier: Any) -> None:
    if isinstance(tier, bool) or not isinstance(tier, int) or not 0 <= tier <= MAX_TIER:
        raise StatusError(f"the tier must be a whole number from 0 to {MAX_TIER}, not {tier!r}")


def _check_stage(stage: Any) -> None:
    if stage not in STAGES:
        raise StatusError(f"`{stage}` is not a stage: {STAGES}")
