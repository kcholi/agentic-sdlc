"""The grill records (`grill-spec.md`, `grill-plan.md`, or a legacy `grill.md`): each a tree of
findings and a table of who reviewed.

Everything a broken session needs to resume is in the file: which reviewers have run in the
current round, and which branches are still open. The gate on acceptance reads it too.
"""

from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

from sdlc import status, tiers

LEGACY = "grill.md"
PREFIXES = {"grill-spec.md": "S", "grill-plan.md": "P", LEGACY: "G"}
STATUSES = ("open", "resolved", "deferred", "rejected")
SEVERITIES = ("blocker", "major", "nit")
STANCES = ("fix", "contest", "escalate", "decline")
REVIEWER_STATES = ("pending", "ran", "not run", "deferred")
MAX_ROUNDS = 3
REVIEWERS = {
    (2, "grill-plan"): ["critic", "readiness"],
    (3, "grill-spec"): ["zoom-out", "naive-reader", "critic"],
    (3, "grill-plan"): ["zoom-out", "critic", "readiness"],
}
TITLE = re.compile(r"^# Grill: (.+)$")
BRANCH = re.compile(r"^### ([GSP]\d+(?:\.\d+)*) (.+)$")
FIELD = re.compile(r"^- ([a-z_]+): ?(.*)$")
ROUNDS_HEAD = "| Round | Stage | Reviewer | Status | Note |"


class GrillError(ValueError):
    """The grill file is malformed, or was asked for something its rules don't allow."""


@dataclass
class Branch:
    id: str
    title: str
    fields: dict[str, str] = field(default_factory=dict)

    @property
    def parent_id(self) -> str | None:
        return self.id.rsplit(".", 1)[0] if "." in self.id else None


@dataclass
class Doc:
    title: str
    prefix: str = "G"
    grills: str = ""
    rounds: list[dict] = field(default_factory=list)
    branches: list[Branch] = field(default_factory=list)

    def branch(self, branch_id: str) -> Branch:
        for branch in self.branches:
            if branch.id == branch_id:
                return branch
        raise GrillError(f"there is no branch {branch_id}")

    @property
    def round(self) -> int:
        return max((row["round"] for row in self.rounds), default=0)

    def current(self) -> list[dict]:
        return [row for row in self.rounds if row["round"] == self.round]


def reviewers_for(tier: int, stage: str) -> list[str]:
    try:
        return list(REVIEWERS[(tier, stage)])
    except KeyError:
        raise GrillError(f"there is no grill at stage `{stage}` for tier {tier}") from None


# Reading and writing.


def loads(text: str, prefix: str = "G") -> Doc:
    lines = text.splitlines()
    first = next((line for line in lines if line.strip()), "")
    match = TITLE.match(first)
    if not match:
        raise GrillError("the file must start with `# Grill: <title>`")
    doc = Doc(title=match.group(1).strip(), prefix=prefix)
    section = None
    current: Branch | None = None
    for number, line in enumerate(lines, start=1):
        if line.startswith("## "):
            section = line[3:].strip()
            current = None
        elif section is None and line.startswith("Grills ") and not doc.grills:
            doc.grills = line.strip()
        elif section == "Rounds" and line.startswith("|"):
            cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
            if cells[0] in ("Round", "---") or set(cells[0]) <= {"-", " "}:
                continue
            if len(cells) != 5 or not cells[0].isdigit() or cells[3] not in REVIEWER_STATES:
                raise GrillError(f"line {number}: not a row of the rounds table")
            doc.rounds.append(
                {"round": int(cells[0]), "stage": cells[1], "reviewer": cells[2],
                 "status": cells[3], "note": cells[4]}
            )  # fmt: skip
        elif section == "Branches":
            head = BRANCH.match(line)
            if head:
                if any(b.id == head.group(1) for b in doc.branches):
                    raise GrillError(f"line {number}: the branch {head.group(1)} appears twice")
                current = Branch(id=head.group(1), title=head.group(2).strip())
                doc.branches.append(current)
            elif line.startswith("### "):
                current = None
            elif current is not None:
                item = FIELD.match(line)
                if item:
                    current.fields[item.group(1)] = item.group(2).strip()
    for branch in doc.branches:
        _validate(doc, branch)
    return doc


def _validate(doc: Doc, branch: Branch) -> None:
    if branch.fields.get("status") not in STATUSES:
        raise GrillError(f"{branch.id}: `status` must be one of {STATUSES}")
    if branch.fields.get("severity") not in SEVERITIES:
        raise GrillError(f"{branch.id}: `severity` must be one of {SEVERITIES}")
    parent = branch.parent_id
    if parent and not any(other.id == parent for other in doc.branches):
        raise GrillError(f"{branch.id}: its parent {parent} is not in the file")


def dumps(doc: Doc) -> str:
    rule = "| --- | --- | --- | --- | --- |"
    out = [f"# Grill: {doc.title}", ""]
    if doc.grills:
        out += [doc.grills, ""]
    out += ["## Rounds", "", ROUNDS_HEAD, rule]
    for row in doc.rounds:
        note = f" {row['note']} " if row["note"] else " "
        out.append(
            f"| {row['round']} | {row['stage']} | {row['reviewer']} | {row['status']} |{note}|"
        )
    out += ["", "## Branches", ""]
    if not doc.branches:
        finished = doc.rounds and all(row["status"] == "ran" for row in doc.current())
        if finished:
            out += [f"Every reviewer in round {doc.round} ran and found nothing.", ""]
        else:
            out += ["No findings yet.", ""]
    for branch in doc.branches:
        out.append(f"### {branch.id} {branch.title}")
        out += [f"- {key}: {value}".rstrip() for key, value in branch.fields.items()]
        out.append("")
    return "\n".join(out).rstrip("\n") + "\n"


def record_path(folder: Path, stage: str) -> Path:
    """The record a stage reads and writes: a legacy `grill.md` if there is one, else its own."""
    legacy = Path(folder) / LEGACY
    if legacy.is_file():
        return legacy
    return Path(folder) / f"grill-{stage.removeprefix('grill-')}.md"


def grills_line(tier: int, stage: str) -> str:
    """The line under a new record's title that says which document it grills."""
    if stage == "grill-spec":
        return "Grills spec.md."
    if tier == 2:
        return "Grills plan.md and spec.md together."
    return "Grills plan.md."


def new(folder: Path, data: dict) -> Doc:
    """An empty record for the ticket's current grill stage."""
    stage = data["stage"]
    return Doc(
        title=data["slug"],
        prefix=PREFIXES[record_path(folder, stage).name],
        grills=grills_line(data["tier"], stage),
    )


def load(folder: Path, stage: str) -> Doc:
    path = record_path(folder, stage)
    if not path.is_file():
        raise GrillError(
            f"there is no {path.name} in {Path(folder).name}/: the grill hasn't run"
        )
    try:
        return loads(path.read_text(encoding="utf-8"), prefix=PREFIXES[path.name])
    except GrillError as error:
        raise GrillError(f"{path.name}: {error}") from None


def save(folder: Path, doc: Doc, stage: str) -> None:
    record_path(folder, stage).write_text(dumps(doc), encoding="utf-8")


# Rounds and reviewers.


def _unfinished(doc: Doc) -> list[str]:
    return [row["reviewer"] for row in doc.current() if row["status"] in ("pending", "not run")]


def start_round(doc: Doc, stage: str, reviewers: list[str], extra: bool = False) -> int:
    waiting = _unfinished(doc)
    if waiting:
        raise GrillError(
            f"round {doc.round} isn't finished: {', '.join(waiting)} hasn't run or been deferred"
        )
    if doc.round >= MAX_ROUNDS and not extra:
        raise GrillError(
            "three rounds have run and the grill hasn't settled. It is the author's call: accept "
            "the document as it is, go on with another round (`--extra`), or return to drafting."
        )
    number = doc.round + 1
    for name in reviewers:
        doc.rounds.append(
            {"round": number, "stage": stage, "reviewer": name, "status": "pending", "note": ""}
        )
    return number


def _row(doc: Doc, reviewer: str) -> dict:
    for row in doc.current():
        if row["reviewer"] == reviewer:
            return row
    raise GrillError(f"`{reviewer}` is not a reviewer in round {doc.round}")


def reviewer_ran(doc: Doc, reviewer: str) -> None:
    row = _row(doc, reviewer)
    row["status"], row["note"] = "ran", ""


def reviewer_failed(doc: Doc, reviewer: str, reason: str) -> None:
    row = _row(doc, reviewer)
    row["status"], row["note"] = "not run", _one_line(reason)


def reviewer_deferred(doc: Doc, reviewer: str, reason: str) -> None:
    if not reason.strip():
        raise GrillError("deferring a reviewer needs a reason")
    row = _row(doc, reviewer)
    row["status"], row["note"] = "deferred", _one_line(reason)


def _one_line(text: str) -> str:
    return " ".join(text.replace("|", "/").split())


# Branches.


def add(
    doc: Doc, title: str, severity: str, reviewer: str, targets: str, why: str,
    recommendation: str, parent: str | None = None,
) -> Branch:  # fmt: skip
    if doc.round == 0:
        raise GrillError("a finding belongs to a round: start one first")
    if severity not in SEVERITIES:
        raise GrillError(f"`severity` must be one of {SEVERITIES}")
    if not title.strip():
        raise GrillError("a finding needs a title")
    if parent:
        doc.branch(parent)
        taken = [b.id for b in doc.branches if b.parent_id == parent]
        new_id = f"{parent}.{1 + max((int(i.rsplit('.', 1)[1]) for i in taken), default=0)}"
        family = [i for i, b in enumerate(doc.branches)
                  if b.id == parent or b.id.startswith(parent + ".")]  # fmt: skip
        position = family[-1] + 1
    else:
        tops = [int(b.id[1:]) for b in doc.branches if b.parent_id is None]
        new_id = f"{doc.prefix}{1 + max(tops, default=0)}"
        position = len(doc.branches)
    fields = {"status": "open", "severity": severity, "reviewer": reviewer,
              "round": str(doc.round)}  # fmt: skip
    if parent:
        fields["parent"] = parent
    fields.update(
        targets=_one_line(targets), why=_one_line(why), recommendation=_one_line(recommendation)
    )
    branch = Branch(id=new_id, title=_one_line(title), fields=fields)
    doc.branches.insert(position, branch)
    return branch


def set_stance(doc: Doc, branch_id: str, stance: str, evidence: str | None = None) -> None:
    branch = doc.branch(branch_id)
    if stance not in STANCES:
        raise GrillError(f"`stance` must be one of {STANCES}")
    if stance == "contest":
        if branch.fields.get("reviewer") == "naive-reader":
            raise GrillError(
                "a naive-reader finding can't be contested: if a fresh reader couldn't follow "
                "the text, the text is missing something. Fix it or escalate it."
            )
        if not (evidence or "").strip():
            raise GrillError(
                "a contest needs evidence the reviewer could have read: a file and symbol, an "
                "ADR, or a line of the document. \"It was intended\" is not evidence."
            )
    if stance == "decline" and branch.fields["severity"] != "nit":
        raise GrillError("only a nit can be declined. Contest a blocker or a major, or fix it.")
    branch.fields["stance"] = stance
    if evidence and evidence.strip():
        branch.fields["evidence"] = _one_line(evidence)


def _settle(doc: Doc, branch_id: str, new_status: str, text: str, what: str) -> Branch:
    if not text.strip():
        raise GrillError(f"{what} a branch needs a reason")
    branch = doc.branch(branch_id)
    branch.fields["status"] = new_status
    branch.fields["resolution"] = _one_line(text)
    return branch


def resolve(doc: Doc, branch_id: str, resolution: str, applied: bool = False) -> None:
    branch = _settle(doc, branch_id, "resolved", resolution, "resolving")
    branch.fields["applied"] = "yes" if applied else "no"


def defer(doc: Doc, branch_id: str, reason: str) -> None:
    _settle(doc, branch_id, "deferred", reason, "deferring")


def reject(doc: Doc, branch_id: str, reason: str) -> None:
    _settle(doc, branch_id, "rejected", reason, "rejecting")


def duplicate(doc: Doc, branch_id: str, of: str) -> None:
    """Close a branch that says the same as another. The one that stays is the more severe."""
    branch, kept = doc.branch(branch_id), doc.branch(of)
    if branch_id == of:
        raise GrillError("a branch can't be a duplicate of itself")
    rank = SEVERITIES.index
    if rank(kept.fields["severity"]) > rank(branch.fields["severity"]):
        raise GrillError(
            f"{of} is less severe than {branch_id}. Keep the more severe one: "
            f"`sdlc grill duplicate {of} --of {branch_id}`"
        )
    reject(doc, branch_id, f"duplicate of {of}")


def reopen(doc: Doc, branch_id: str, reason: str) -> None:
    branch = doc.branch(branch_id)
    if branch.fields["status"] in ("deferred", "rejected"):
        raise GrillError(f"{branch_id} was {branch.fields['status']}: it stays settled")
    if branch.fields["status"] == "open":
        raise GrillError(f"{branch_id} is already open")
    if not reason.strip():
        raise GrillError("reopening a branch needs a reason")
    branch.fields["status"] = "open"
    branch.fields["round"] = str(doc.round)
    branch.fields["reopened"] = _one_line(reason)


def decline_nits(doc: Doc) -> list[str]:
    done = []
    for branch in doc.branches:
        if branch.fields["status"] == "open" and branch.fields["severity"] == "nit":
            branch.fields["stance"] = "decline"
            reject(doc, branch.id, "nit: declined with the others")
            done.append(branch.id)
    return done


# Where things stand.


def _open(doc: Doc, nits: bool) -> list[Branch]:
    return [
        b for b in doc.branches
        if b.fields["status"] == "open" and (b.fields["severity"] == "nit") is nits
    ]  # fmt: skip


def next_step(doc: Doc) -> tuple[str, str]:
    """What to do next: `round`, `reviewer`, `branch`, `nits` or `done`, and its subject."""
    if doc.round == 0:
        return ("round", "")
    waiting = _unfinished(doc)
    if waiting:
        return ("reviewer", waiting[0])
    serious = _open(doc, nits=False)
    if serious:
        return ("branch", serious[0].id)
    small = _open(doc, nits=True)
    if small:
        return ("nits", small[0].id)
    return ("done", "")


def counts(doc: Doc) -> dict:
    return {
        "round": doc.round,
        "open": len(_open(doc, nits=False)),
        "nits": len(_open(doc, nits=True)),
        "deferred": sum(1 for b in doc.branches if b.fields["status"] == "deferred"),
        "not_run": _unfinished(doc),
    }


def blocking(doc: Doc) -> list[str]:
    """Why the document can't be accepted yet. Empty when it can."""
    if doc.round == 0:
        return ["the grill hasn't run"]
    reasons = [f"the reviewer `{name}` hasn't run and wasn't deferred" for name in _unfinished(doc)]
    reasons += [
        f"{b.id} is an open {b.fields['severity']}: {b.title}" for b in _open(doc, nits=False)
    ]
    return reasons


def sync(folder: Path, doc: Doc, data: dict) -> None:
    """Write the grill's counts into the ticket's status, under the artifact being grilled."""
    key = data["stage"].removeprefix("grill-")
    numbers = counts(doc)
    data["grill"][key] = {
        "round": numbers["round"], "open": numbers["open"],
        "deferred": numbers["deferred"], "not_run": numbers["not_run"],
    }  # fmt: skip
    status.save(folder, data)


def stage_reviewers(data: dict) -> list[str]:
    if data["stage"] not in ("grill-spec", "grill-plan"):
        raise GrillError(f"there is no grill at stage `{data['stage']}`")
    if data["stage"] not in tiers.stages_for(data["tier"]):
        raise GrillError(f"there is no grill at stage `{data['stage']}` for tier {data['tier']}")
    return reviewers_for(data["tier"], data["stage"])


def fix_commit(root: Path, branch_id: str) -> str | None:
    """The newest commit that applied this branch's fix, found by its footer."""
    result = subprocess.run(
        ["git", "log", "-1", "--format=%H", f"--grep=^Grill: {re.escape(branch_id)}$"],
        cwd=root, capture_output=True, text=True, check=False,
    )  # fmt: skip
    return result.stdout.strip() or None
