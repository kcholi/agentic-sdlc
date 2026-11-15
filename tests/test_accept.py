import subprocess
import sys
from pathlib import Path

import pytest

from sdlc import accept, grill, status
from tests.conftest import git

ROOT = Path(__file__).resolve().parent.parent
SDLC = ROOT / "bin" / "sdlc"


def put(folder: Path, tier: int, stage: str, accepted=()) -> None:
    data = status.new(issue="34", slug="build-mode", tier=tier, reasons=[])
    status.set_stage(data, stage)
    for artifact in accepted:
        (folder / f"{artifact}.md").write_text(f"# {artifact}\n")
        status.record_acceptance(data, folder, artifact, date="2026-11-15")
    status.save(folder, data)
    if stage.startswith("grill-"):
        doc = grill.new(folder, data)
        reviewers = grill.reviewers_for(tier, stage)
        grill.start_round(doc, stage, reviewers)
        for name in reviewers:
            grill.reviewer_ran(doc, name)
        grill.save(folder, doc, stage)
    repo = folder.parents[2]
    git(repo, "add", ".")
    git(repo, "commit", "-q", "-m", "docs: set up")


def sdlc(*args: str, cwd: Path):
    return subprocess.run(
        [sys.executable, str(SDLC), *args], cwd=cwd, capture_output=True, text=True
    )


@pytest.mark.parametrize(
    ("tier", "stage", "artifact", "accepted", "after"),
    [
        (1, "plan", "plan", [], "build"),
        (2, "intent", "intent", [], "spec"),
        (2, "spec", "spec", ["intent"], "plan"),
        (2, "grill-plan", "plan", ["intent", "spec"], "build"),
        (3, "intent", "intent", [], "spec"),
        (3, "grill-spec", "spec", ["intent"], "plan"),
        (3, "grill-plan", "plan", ["intent", "spec"], "build"),
    ],
)
def test_accepting_moves_to_the_tiers_next_stage(feature: Path, tier, stage, artifact, accepted,
                                                 after):
    repo = feature.parents[2]
    put(feature, tier, stage, accepted)
    (feature / f"{artifact}.md").write_text(f"# {artifact}, final\n")
    accept.accept(repo, feature, artifact, date="2026-11-16")
    data = status.load(feature)
    assert data["stage"] == after
    assert data["accepted"][artifact]["hash"] == status.content_hash(feature / f"{artifact}.md")
    assert status.mismatches(data, feature) == []


def test_one_commit_holds_the_artifact_and_its_hash_with_the_footers(feature: Path):
    repo = feature.parents[2]
    put(feature, 2, "intent")
    before = git(repo, "rev-list", "--count", "HEAD")
    (feature / "intent.md").write_text("# Intent\n")
    accept.accept(repo, feature, "intent", date="2026-11-16")
    assert int(git(repo, "rev-list", "--count", "HEAD")) == int(before) + 1
    assert git(repo, "status", "--porcelain") == ""
    files = git(repo, "show", "--name-only", "--format=", "HEAD").splitlines()
    assert sorted(files) == [
        "docs/features/34-build-mode/intent.md",
        "docs/features/34-build-mode/status.yaml",
    ]
    message = git(repo, "log", "-1", "--format=%B")
    assert message.splitlines()[0] == "docs(intent): accept the intent"
    assert "Accepted: intent" in message
    assert "Refs: #34" in message


def test_other_changes_in_the_tree_stay_out_of_the_commit(feature: Path):
    repo = feature.parents[2]
    put(feature, 2, "intent")
    (repo / "scratch.txt").write_text("mine\n")
    (feature / "intent.md").write_text("# Intent\n")
    accept.accept(repo, feature, "intent", date="2026-11-16")
    assert "scratch.txt" in git(repo, "status", "--porcelain")


@pytest.mark.parametrize(
    ("tier", "stage", "artifact"),
    [
        (2, "intent", "spec"),
        (2, "plan", "plan"),
        (3, "spec", "spec"),
        (3, "plan", "plan"),
        (2, "build", "intent"),
        (1, "plan", "spec"),
    ],
)
def test_accepting_at_the_wrong_stage_is_refused(feature: Path, tier, stage, artifact):
    repo = feature.parents[2]
    put(feature, tier, stage)
    (feature / f"{artifact}.md").write_text("text\n")
    with pytest.raises(accept.AcceptError):
        accept.accept(repo, feature, artifact, date="2026-11-16")
    assert status.load(feature)["stage"] == stage


def test_the_refusal_before_a_grill_says_to_grill_first(feature: Path):
    repo = feature.parents[2]
    put(feature, 3, "spec")
    (feature / "spec.md").write_text("text\n")
    with pytest.raises(accept.AcceptError, match="grill"):
        accept.accept(repo, feature, "spec", date="2026-11-16")


def test_accepting_a_missing_file_is_refused(feature: Path):
    repo = feature.parents[2]
    put(feature, 2, "intent")
    with pytest.raises(accept.AcceptError, match="intent.md"):
        accept.accept(repo, feature, "intent", date="2026-11-16")


def test_an_edited_accepted_artifact_can_be_accepted_again_without_moving(feature: Path):
    repo = feature.parents[2]
    put(feature, 2, "grill-plan", accepted=["intent", "spec"])
    (feature / "spec.md").write_text("# spec, after the grill\n")
    data = status.load(feature)
    assert status.mismatches(data, feature) == ["spec"]
    accept.accept(repo, feature, "spec", date="2026-11-17")
    data = status.load(feature)
    assert data["stage"] == "grill-plan"
    assert status.mismatches(data, feature) == []
    assert data["accepted"]["spec"]["date"] == "2026-11-17"
    assert "Accepted: spec" in git(repo, "log", "-1", "--format=%B")


def test_accepting_again_with_no_change_is_refused(feature: Path):
    repo = feature.parents[2]
    put(feature, 2, "plan", accepted=["intent", "spec"])
    with pytest.raises(accept.AcceptError, match="hasn't changed"):
        accept.accept(repo, feature, "spec", date="2026-11-17")


@pytest.mark.parametrize(
    ("tier", "stage", "after"),
    [(3, "spec", "grill-spec"), (2, "plan", "grill-plan"), (3, "plan", "grill-plan")],
)
def test_a_draft_advances_to_its_grill_without_being_accepted(feature: Path, tier, stage, after):
    repo = feature.parents[2]
    put(feature, tier, stage)
    name = "spec" if stage == "spec" else "plan"
    (feature / f"{name}.md").write_text("draft\n")
    accept.advance(repo, feature)
    data = status.load(feature)
    assert data["stage"] == after
    assert name not in data["accepted"]
    message = git(repo, "log", "-1", "--format=%B")
    assert message.splitlines()[0] == f"docs({name}): draft for the grill"
    assert "Accepted:" not in message
    assert git(repo, "status", "--porcelain") == ""


@pytest.mark.parametrize(("tier", "stage"), [(1, "plan"), (2, "spec"), (2, "intent"), (2, "build")])
def test_a_stage_with_no_grill_after_it_does_not_advance(feature: Path, tier, stage):
    repo = feature.parents[2]
    put(feature, tier, stage)
    (feature / "plan.md").write_text("draft\n")
    (feature / "spec.md").write_text("draft\n")
    with pytest.raises(accept.AcceptError):
        accept.advance(repo, feature)


def test_advancing_with_no_draft_is_refused(feature: Path):
    repo = feature.parents[2]
    put(feature, 2, "plan")
    with pytest.raises(accept.AcceptError, match="plan.md"):
        accept.advance(repo, feature)


def test_the_trail_survives_a_rebase_onto_a_new_main(feature: Path):
    repo = feature.parents[2]
    put(feature, 2, "intent")
    (feature / "intent.md").write_text("# Intent\n")
    accept.accept(repo, feature, "intent", date="2026-11-16")
    old_sha = git(repo, "log", "-1", "--format=%H", "--grep=^Accepted: intent")

    git(repo, "switch", "-q", "main")
    (repo / "other.txt").write_text("from another branch\n")
    git(repo, "add", "other.txt")
    git(repo, "commit", "-q", "-m", "feat: something else")
    git(repo, "switch", "-q", "34-build-mode")
    git(repo, "rebase", "-q", "main")

    new_sha = git(repo, "log", "-1", "--format=%H", "--grep=^Accepted: intent")
    assert new_sha and new_sha != old_sha
    data = status.load(feature)
    assert status.mismatches(data, feature) == []
    assert accept.acceptance_commit(repo, "intent") == new_sha


def test_the_accept_command_reports_and_tolerates_an_unreachable_tracker(feature: Path):
    repo = feature.parents[2]
    put(feature, 2, "intent")
    (feature / "intent.md").write_text("# Intent\n")
    result = sdlc("accept", "intent", cwd=repo)
    assert result.returncode == 0, result.stderr
    assert "stage: spec" in result.stdout
    assert status.load(feature)["stage"] == "spec"
    assert "labels" in result.stderr


def test_the_accept_command_refuses_off_a_ticket_branch(repo: Path):
    result = sdlc("accept", "intent", cwd=repo)
    assert result.returncode == 1
    assert "feature folder" in result.stderr


def test_the_advance_command_moves_a_draft_to_its_grill(feature: Path):
    repo = feature.parents[2]
    put(feature, 3, "spec")
    (feature / "spec.md").write_text("draft\n")
    result = sdlc("advance", cwd=repo)
    assert result.returncode == 0, result.stderr
    assert "stage: grill-spec" in result.stdout


# One record per grill stage (issue #17).

PRIOR = {"grill-spec": ["intent"], "grill-plan": ["intent", "spec"]}
OTHER = {
    "grill-spec": ("grill-plan", "grill-plan.md"),
    "grill-plan": ("grill-spec", "grill-spec.md"),
}


def open_major(doc: grill.Doc) -> grill.Branch:
    return grill.add(
        doc, title="A gap", severity="major", reviewer="critic", targets="spec.md R1",
        why="because", recommendation="do this",
    )  # fmt: skip


@pytest.mark.parametrize(
    ("tier", "stage", "artifact", "record"),
    [
        (3, "grill-spec", "spec", "grill-spec.md"),
        (3, "grill-plan", "plan", "grill-plan.md"),
        (2, "grill-plan", "plan", "grill-plan.md"),
    ],
)
def test_accepting_checks_the_stages_own_record(feature: Path, tier, stage, artifact, record):
    repo = feature.parents[2]
    put(feature, tier, stage, accepted=PRIOR[stage])
    (feature / f"{artifact}.md").write_text(f"# {artifact}\n")

    doc = grill.load(feature, stage)
    branch = open_major(doc)
    grill.save(feature, doc, stage)
    assert branch.id == ("S1" if stage == "grill-spec" else "P1")
    with pytest.raises(accept.AcceptError, match=branch.id):
        accept.accept(repo, feature, artifact, date="2026-11-16")

    grill.resolve(doc, branch.id, "fixed", applied=True)
    grill.save(feature, doc, stage)
    other_stage, other_name = OTHER[stage]
    other = grill.Doc(title="build mode")
    grill.start_round(other, other_stage, ["critic"])
    open_major(other)
    (feature / other_name).write_text(grill.dumps(other))

    accept.accept(repo, feature, artifact, date="2026-11-16")
    files = git(repo, "show", "--name-only", "--format=", "HEAD").splitlines()
    assert f"docs/features/34-build-mode/{record}" in files
    assert f"docs/features/34-build-mode/{other_name}" not in files


@pytest.mark.parametrize(
    ("tier", "stage", "artifact"), [(3, "grill-spec", "spec"), (3, "grill-plan", "plan")]
)
def test_accepting_against_a_legacy_record(feature: Path, tier, stage, artifact):
    repo = feature.parents[2]
    put(feature, tier, stage, accepted=PRIOR[stage])
    (feature / f"{stage}.md").unlink()
    legacy = grill.Doc(title="build mode")
    reviewers = grill.reviewers_for(tier, stage)
    grill.start_round(legacy, stage, reviewers)
    for name in reviewers:
        grill.reviewer_ran(legacy, name)
    assert open_major(legacy).id == "G1"
    (feature / "grill.md").write_text(grill.dumps(legacy))
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "docs: legacy record")
    (feature / f"{artifact}.md").write_text(f"# {artifact}, final\n")

    with pytest.raises(accept.AcceptError, match="G1"):
        accept.accept(repo, feature, artifact, date="2026-11-16")

    doc = grill.load(feature, stage)
    grill.resolve(doc, "G1", "fixed", applied=True)
    grill.save(feature, doc, stage)
    accept.accept(repo, feature, artifact, date="2026-11-16")
    files = git(repo, "show", "--name-only", "--format=", "HEAD").splitlines()
    assert "docs/features/34-build-mode/grill.md" in files
    assert not (feature / "grill-spec.md").exists()
    assert not (feature / "grill-plan.md").exists()


def test_accept_with_no_record_names_the_expected_file(feature: Path):
    repo = feature.parents[2]
    put(feature, 3, "grill-spec", accepted=["intent"])
    (feature / "spec.md").write_text("# spec\n")
    (feature / "grill-spec.md").unlink()
    result = sdlc("accept", "spec", cwd=repo)
    assert result.returncode == 1
    assert "grill-spec.md" in result.stderr
    assert "the grill hasn't run" in result.stderr
