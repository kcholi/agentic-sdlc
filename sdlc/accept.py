"""Accept an artifact: one commit that holds the artifact, its content hash and a footer.

The commit is found later by its `Accepted:` footer, whatever SHA a rebase has given it.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

from sdlc import commits, grill, status, tiers

GRILL_OF = {"spec": "grill-spec", "plan": "grill-plan"}


class AcceptError(RuntimeError):
    """The artifact can't be accepted, or the stage can't move, as things stand."""


def _git(root: Path, *args: str) -> str:
    result = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, check=False)
    if result.returncode != 0:
        detail = result.stderr.strip() or result.stdout.strip()
        raise AcceptError(f"`git {' '.join(args[:2])}` failed: {detail}")
    return result.stdout.strip()


def grill_stage(tier: int, artifact: str) -> str | None:
    """The stage in which this artifact is grilled at this tier, if it is."""
    stage = GRILL_OF.get(artifact)
    return stage if stage in tiers.stages_for(tier) else None


def _commit(root: Path, folder: Path, names: list[str], message: str, ticket: str) -> None:
    paths = [str(folder / name) for name in names if (folder / name).exists()]
    _git(root, "add", "--", *paths)
    _git(root, "commit", "-q", "-m", commits.add_refs(message, ticket), "--", *paths)


def accept(root: Path, folder: Path, artifact: str, date: str) -> dict:
    """Record the acceptance and commit it. Returns the status as saved."""
    data = status.load(folder)
    tier = data["tier"]
    if artifact not in tiers.artifacts_for(tier):
        raise AcceptError(f"a tier {tier} ticket has no {artifact} to accept")
    path = Path(folder) / f"{artifact}.md"
    if not path.is_file():
        raise AcceptError(f"{path.name} isn't in {folder.name}/ yet")

    again = status.is_accepted(data, artifact)
    if again:
        if artifact not in status.mismatches(data, folder):
            raise AcceptError(f"{path.name} is accepted and hasn't changed since")
    else:
        own = grill_stage(tier, artifact) or artifact
        if data["stage"] != own:
            hint = ""
            if data["stage"] == artifact:
                hint = f" It is grilled first: `sdlc advance` moves it to `{own}`."
            raise AcceptError(
                f"the {artifact} is accepted at stage `{own}`, and the ticket is at "
                f"`{data['stage']}`.{hint}"
            )

    if not again and grill_stage(tier, artifact):
        try:
            reasons = grill.blocking(grill.load(folder, grill_stage(tier, artifact)))
        except grill.GrillError as error:
            reasons = [str(error)]
        if reasons:
            raise AcceptError(
                f"the {artifact} can't be accepted until its grill is settled:\n  - "
                + "\n  - ".join(reasons)
                + "\nCarry on with /sdlc:grill."
            )

    record = None
    if data["stage"].startswith("grill-"):
        record = grill.record_path(folder, data["stage"]).name
    status.record_acceptance(data, folder, artifact, date)
    if not again:
        status.set_stage(data, tiers.next_stage(tier, data["stage"]))
    status.save(folder, data)
    verb = "accept the" if not again else "accept the changed"
    message = f"docs({artifact}): {verb} {artifact}\n\nAccepted: {artifact}\n"
    names = [f"{artifact}.md", status.FILE] + ([record] if record else [])
    _commit(root, folder, names, message, data["issue"])
    return data


def advance(root: Path, folder: Path) -> dict:
    """Move a finished draft on to its grill, committing the draft. Nothing is accepted."""
    data = status.load(folder)
    artifact = data["stage"]
    target = grill_stage(data["tier"], artifact) if artifact in GRILL_OF else None
    if target is None:
        raise AcceptError(
            f"stage `{data['stage']}` at tier {data['tier']} has no grill after it. "
            "Accept its artifact with `sdlc accept`, or carry on with /sdlc:next."
        )
    if not (Path(folder) / f"{artifact}.md").is_file():
        raise AcceptError(f"{artifact}.md isn't in {folder.name}/ yet")
    status.set_stage(data, target)
    status.save(folder, data)
    message = f"docs({artifact}): draft for the grill\n"
    _commit(root, folder, [f"{artifact}.md", status.FILE], message, data["issue"])
    return data


def acceptance_commit(root: Path, artifact: str) -> str | None:
    """The newest commit on this branch that accepted the artifact, by its footer."""
    out = _git(root, "log", "-1", "--format=%H", f"--grep=^Accepted: {artifact}$")
    return out or None
