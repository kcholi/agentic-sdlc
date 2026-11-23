"""What a tier asks for, and the hard rules that can raise a tier but never lower it.

The rubric's judgment is the triage skill's. This module is the part that must be exact.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from sdlc import paths as globs
from sdlc import status

PROTECTED_MIN = 2

_STAGES = {
    0: ["triage", "build", "review", "done"],
    1: list(status.STAGES),
    2: list(status.STAGES),
}
_ARTIFACTS = {0: [], 1: ["design"], 2: ["design"]}


class TierError(ValueError):
    """A tier or a tier rule is not valid."""


@dataclass(frozen=True)
class Result:
    tier: int
    raised_by: list[str] = field(default_factory=list)


def _check(tier: Any, what: str, top: int = status.MAX_TIER) -> None:
    if isinstance(tier, bool) or not isinstance(tier, int) or not 0 <= tier <= top:
        raise TierError(f"{what} must be a whole number from 0 to {top}, not {tier!r}")


def _rule_min(rule: dict[str, Any]) -> int:
    """A rule's minimum tier. A legacy `min_tier: 3` is read as the top tier."""
    _check(rule["min_tier"], "a rule's `min_tier`", top=status.LEGACY_TIER)
    return min(rule["min_tier"], status.MAX_TIER)


def stages_for(tier: int) -> list[str]:
    _check(tier, "the tier")
    return list(_STAGES[tier])


def artifacts_for(tier: int) -> list[str]:
    _check(tier, "the tier")
    return list(_ARTIFACTS[tier])


def next_stage(tier: int, stage: str) -> str | None:
    """The stage after this one for the tier. A stage the tier skips moves on to the next it has."""
    stages = stages_for(tier)
    if stage in stages:
        index = stages.index(stage)
        return stages[index + 1] if index + 1 < len(stages) else None
    position = status.STAGES.index(stage)
    for candidate in stages:
        if status.STAGES.index(candidate) > position:
            return candidate
    return None


def apply_rules(rubric_tier: int, changed: list[str], needs_adr: bool, cfg: dict[str, Any]) -> Result:
    """Raise the rubric's tier by the project's rules. Each rule that raised it gives a reason."""
    _check(rubric_tier, "the rubric's tier")
    tier = rubric_tier
    reasons = []

    def raise_to(minimum: int, reason: str) -> None:
        nonlocal tier
        if minimum > tier:
            tier = minimum
            reasons.append(reason)

    for rule in cfg["tier_rules"]:
        if not isinstance(rule, dict) or "min_tier" not in rule:
            raise TierError(f"a tier rule needs `min_tier`: {rule!r}")
        minimum = _rule_min(rule)
        if "paths" not in rule and not rule.get("needs_adr"):
            raise TierError(f"a tier rule needs `paths` or `needs_adr: true`: {rule!r}")
        for pattern in rule.get("paths") or []:
            hit = next((path for path in changed if globs.matches(path, pattern)), None)
            if hit:
                raise_to(minimum, f"`{hit}` matches `{pattern}`: at least T{minimum}")
        if rule.get("needs_adr") and needs_adr:
            raise_to(minimum, f"needs an ADR: at least T{minimum}")

    for pattern in cfg["protected_paths"]:
        hit = next((path for path in changed if globs.matches(path, pattern)), None)
        if hit:
            raise_to(PROTECTED_MIN, f"`{hit}` is a protected path (`{pattern}`): at least T2")
    return Result(tier, reasons)


def owed(data: dict[str, Any], tier: int) -> list[str]:
    """The documents the ticket must still accept at this tier. A legacy accepted plan counts."""
    return [] if status.design_accepted(data) else artifacts_for(tier)


def retier(data: dict[str, Any], tier: int, reason: str, lower: bool = False, scores: list[int] | None = None) -> None:
    """Change a started ticket's tier, and move its stage to where the new tier's work begins.

    New scores may keep the tier. A new tier without scores clears the old ones, which described
    the work as it was.
    """
    _check(tier, "the tier")
    old = data["tier"]
    if not reason.strip():
        raise TierError("a change of tier needs a reason")
    if tier == old and scores is None:
        raise TierError(f"the ticket is already tier {tier}")
    if tier < old and not lower:
        raise TierError(f"going from T{old} down to T{tier} is the author's call: run it again with --lower")
    old_scores = data["scores"]
    if scores is not None and not lower:
        top = 3  # nothing is let through by recording one, so it needs no one's word
        if old_scores is None:
            lowered = top not in scores
        else:
            lowered = any(new < before for new, before in zip(scores, old_scores, strict=True))
        if lowered:
            raise TierError(
                "lowering a score, or recording scores below 3 where there are none, is the author's call: "
                "run it again with --lower"
            )
    data["tier"] = tier
    data["scores"] = scores
    data["tier_reasons"].append(f"re-triaged from T{old} to T{tier}: {reason.strip()}")

    stages = stages_for(tier)
    stage = data["stage"] if data["stage"] in stages else next_stage(tier, data["stage"])
    missing = next(iter(owed(data, tier)), None)
    if missing and status.STAGES.index(missing) < status.STAGES.index(stage):
        stage = missing
    data["stage"] = stage
