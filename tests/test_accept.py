import subprocess
import sys
from pathlib import Path

import pytest

from sdlc import accept, status
from tests.conftest import git

ROOT = Path(__file__).resolve().parent.parent
SDLC = ROOT / "bin" / "sdlc"

DESIGN = "# Build mode\n\n## Why and what\n\nIt works.\n\n## Behaviour\n\n- **R1.** It works.\n"
REVIEWED = DESIGN + "\n## Review\n\nReviewer: NO FINDINGS, 2026-11-18\n"


def put(folder: Path, tier: int, stage: str, accepted=()) -> None:
    data = status.new(issue="34", slug="build-mode", tier=tier, reasons=[])
    status.set_stage(data, stage)
    for artifact in accepted:
        (folder / f"{artifact}.md").write_text(f"# {artifact}\n")
        status.record_acceptance(data, folder, artifact, date="2026-11-15")
    status.save(folder, data)
    repo = folder.parents[2]
    git(repo, "add", ".")
    git(repo, "commit", "-q", "-m", "docs: set up")


def sdlc(*args: str, cwd: Path):
    return subprocess.run([sys.executable, str(SDLC), *args], cwd=cwd, capture_output=True, text=True)


@pytest.mark.parametrize(("tier", "text"), [(1, DESIGN), (2, REVIEWED)])
def test_accept_design_commits_once_and_moves_to_build(feature: Path, tier, text):
    repo = feature.parents[2]
    put(feature, tier, "design")
    before = git(repo, "rev-list", "--count", "HEAD")
    (feature / "design.md").write_text(text)
    accept.accept(repo, feature, "design", date="2026-11-18")

    data = status.load(feature)
    assert data["stage"] == "build"
    assert data["accepted"]["design"]["hash"] == status.content_hash(feature / "design.md")
    assert int(git(repo, "rev-list", "--count", "HEAD")) == int(before) + 1
    assert git(repo, "status", "--porcelain") == ""
    files = git(repo, "show", "--name-only", "--format=", "HEAD").splitlines()
    assert sorted(files) == [
        "docs/features/34-build-mode/design.md",
        "docs/features/34-build-mode/status.yaml",
    ]
    message = git(repo, "log", "-1", "--format=%B")
    assert message.splitlines()[0] == "docs(design): accept the design"
    assert "Accepted: design" in message
    assert "Refs: #34" in message


def test_other_changes_in_the_tree_stay_out_of_the_commit(feature: Path):
    repo = feature.parents[2]
    put(feature, 1, "design")
    (repo / "scratch.txt").write_text("mine\n")
    (feature / "design.md").write_text(DESIGN)
    accept.accept(repo, feature, "design", date="2026-11-18")
    assert "scratch.txt" in git(repo, "status", "--porcelain")


def test_accept_refuses_open_decision_marker_with_lines(feature: Path):
    repo = feature.parents[2]
    put(feature, 1, "design")
    text = DESIGN + "\n[NEEDS DECISION] which file format?\n\nAnd again: [NEEDS DECISION]\n"
    (feature / "design.md").write_text(text)
    lines = [n for n, line in enumerate(text.splitlines(), 1) if "[NEEDS DECISION]" in line]
    with pytest.raises(accept.AcceptError) as error:
        accept.accept(repo, feature, "design", date="2026-11-18")
    for number in lines:
        assert f"line {number}" in str(error.value)
    data = status.load(feature)
    assert data["stage"] == "design"
    assert data["accepted"] == {}
    assert git(repo, "log", "-1", "--format=%s") == "docs: set up"


def test_accept_ignores_marker_in_code(feature: Path):
    repo = feature.parents[2]
    put(feature, 1, "design")
    text = DESIGN + "\nWrite `[NEEDS DECISION]` for an open choice.\n\n```\n[NEEDS DECISION] example\n```\n"
    (feature / "design.md").write_text(text)
    accept.accept(repo, feature, "design", date="2026-11-18")
    assert status.load(feature)["stage"] == "build"


def test_tier_two_accept_needs_review_section(feature: Path):
    repo = feature.parents[2]
    put(feature, 2, "design")
    (feature / "design.md").write_text(DESIGN)
    with pytest.raises(accept.AcceptError, match="## Review"):
        accept.accept(repo, feature, "design", date="2026-11-18")
    assert status.load(feature)["stage"] == "design"


@pytest.mark.parametrize(
    "review",
    [
        "\n## Review\n\nTo be written after the reviewer pass.\n",
        "\n## Review\n\n## Plan\n\nReviewer: NO FINDINGS, 2026-11-18\n",
    ],
)
def test_tier_two_accept_needs_reviewer_line(feature: Path, review):
    repo = feature.parents[2]
    put(feature, 2, "design")
    (feature / "design.md").write_text(DESIGN + review)
    with pytest.raises(accept.AcceptError, match="Reviewer:"):
        accept.accept(repo, feature, "design", date="2026-11-18")


def test_tier_one_accept_needs_no_review_section(feature: Path):
    repo = feature.parents[2]
    put(feature, 1, "design")
    (feature / "design.md").write_text(DESIGN)
    accept.accept(repo, feature, "design", date="2026-11-18")
    assert status.load(feature)["stage"] == "build"


@pytest.mark.parametrize(("tier", "stage"), [(1, "triage"), (1, "build"), (2, "review")])
def test_accepting_at_the_wrong_stage_is_refused(feature: Path, tier, stage):
    repo = feature.parents[2]
    put(feature, tier, stage)
    (feature / "design.md").write_text(REVIEWED)
    with pytest.raises(accept.AcceptError, match="stage"):
        accept.accept(repo, feature, "design", date="2026-11-18")
    assert status.load(feature)["stage"] == stage


def test_a_tier_zero_ticket_has_no_design_to_accept(feature: Path):
    repo = feature.parents[2]
    put(feature, 0, "build")
    (feature / "design.md").write_text(DESIGN)
    with pytest.raises(accept.AcceptError, match="tier 0"):
        accept.accept(repo, feature, "design", date="2026-11-18")


def test_accepting_a_missing_file_is_refused(feature: Path):
    repo = feature.parents[2]
    put(feature, 1, "design")
    with pytest.raises(accept.AcceptError, match="design.md"):
        accept.accept(repo, feature, "design", date="2026-11-18")


def test_an_edited_accepted_design_is_accepted_again_without_moving(feature: Path):
    repo = feature.parents[2]
    put(feature, 1, "build", accepted=["design"])
    (feature / "design.md").write_text(DESIGN)
    assert status.mismatches(status.load(feature), feature) == ["design"]
    accept.accept(repo, feature, "design", date="2026-11-19")
    data = status.load(feature)
    assert data["stage"] == "build"
    assert status.mismatches(data, feature) == []
    assert data["accepted"]["design"]["date"] == "2026-11-19"
    assert git(repo, "log", "-1", "--format=%s") == "docs(design): accept the changed design"


def test_accepting_again_with_no_change_is_refused(feature: Path):
    repo = feature.parents[2]
    put(feature, 1, "build", accepted=["design"])
    with pytest.raises(accept.AcceptError, match="hasn't changed"):
        accept.accept(repo, feature, "design", date="2026-11-19")


def test_legacy_plan_is_re_accepted(feature: Path):
    repo = feature.parents[2]
    put(feature, 1, "build", accepted=["plan"])
    (feature / "plan.md").write_text("# plan, changed in the build\n")
    accept.accept(repo, feature, "plan", date="2026-11-19")
    data = status.load(feature)
    assert data["stage"] == "build"
    assert status.mismatches(data, feature) == []
    assert "Accepted: plan" in git(repo, "log", "-1", "--format=%B")


@pytest.mark.parametrize("name", ["intent", "spec", "plan"])
def test_legacy_name_not_accepted_is_refused(feature: Path, name):
    repo = feature.parents[2]
    put(feature, 2, "design")
    (feature / f"{name}.md").write_text("text\n")
    with pytest.raises(accept.AcceptError, match="design"):
        accept.accept(repo, feature, name, date="2026-11-18")


def test_the_trail_survives_a_rebase_onto_a_new_main(feature: Path):
    repo = feature.parents[2]
    put(feature, 1, "design")
    (feature / "design.md").write_text(DESIGN)
    accept.accept(repo, feature, "design", date="2026-11-18")
    old_sha = git(repo, "log", "-1", "--format=%H", "--grep=^Accepted: design")

    git(repo, "switch", "-q", "main")
    (repo / "other.txt").write_text("from another branch\n")
    git(repo, "add", "other.txt")
    git(repo, "commit", "-q", "-m", "feat: something else")
    git(repo, "switch", "-q", "34-build-mode")
    git(repo, "rebase", "-q", "main")

    new_sha = git(repo, "log", "-1", "--format=%H", "--grep=^Accepted: design")
    assert new_sha and new_sha != old_sha
    assert status.mismatches(status.load(feature), feature) == []
    assert accept.acceptance_commit(repo, "design") == new_sha


def test_the_accept_command_defaults_to_design_and_tolerates_an_unreachable_tracker(feature: Path):
    repo = feature.parents[2]
    put(feature, 1, "design")
    (feature / "design.md").write_text(DESIGN)
    result = sdlc("accept", cwd=repo)
    assert result.returncode == 0, result.stderr
    assert "accepted: design" in result.stdout
    assert "stage: build" in result.stdout
    assert "labels" in result.stderr


def test_the_accept_command_refuses_off_a_ticket_branch(repo: Path):
    result = sdlc("accept", cwd=repo)
    assert result.returncode == 1
    assert "feature folder" in result.stderr


@pytest.mark.parametrize("command", [["advance"], ["grill", "next"]])
def test_advance_and_grill_are_gone(feature: Path, command):
    result = sdlc(*command, cwd=feature.parents[2])
    assert result.returncode == 2
    assert "invalid choice" in result.stderr


def test_accept_ignores_marker_in_an_html_comment():
    text = "# T\n\n<!-- Write [NEEDS DECISION]\nfor an open choice. [NEEDS DECISION] -->\n\nDone.\n"
    assert accept.open_decisions(text) == []
    assert accept.open_decisions(text + "<!-- a --> [NEEDS DECISION]\n") == [7]


def test_a_fence_closes_only_on_its_own_kind():
    text = (
        "````\n```\n[NEEDS DECISION] in code\n```\n````\n[NEEDS DECISION] open\n~~~\n```\n~~~\n[NEEDS DECISION] again\n"
    )
    assert accept.open_decisions(text) == [6, 10]


def test_the_design_template_holds_no_open_decision():
    assert accept.open_decisions((ROOT / "templates" / "design.md").read_text()) == []


def test_a_comment_opener_in_code_or_mid_line_hides_nothing():
    assert accept.open_decisions("Use `<!--` for notes.\n[NEEDS DECISION] a or b\n") == [2]
    assert accept.open_decisions("An arrow <!-- in prose\n[NEEDS DECISION] a or b\n") == [2]
    assert accept.has_review("Use `<!--` here.\n\n## Review\n\nReviewer: NO FINDINGS, 2026-11-19\n")


def test_only_a_real_fence_opens_code():
    assert accept.open_decisions("```js `x`\n[NEEDS DECISION] a\n") == [2]
    assert accept.open_decisions("    ```\n[NEEDS DECISION] a\n") == [2]
    assert accept.open_decisions("   ```\n[NEEDS DECISION] a\n```\n") == []


def test_markers_and_review_lines_in_code_blocks_are_hidden():
    review = "## Review\n\n"
    hidden = [
        "Intro\n\n    [NEEDS DECISION] a or b\n",
        "- a\n\n  ```\n  [NEEDS DECISION] a or b\n  ```\n",
        "<!-->\n\nx\n\n<!-- `[NEEDS DECISION]` -->\n",
    ]
    for text in hidden:
        assert accept.open_decisions(text) == [], text
    assert accept.open_decisions("<!-->\n\n[NEEDS DECISION] which?\n\n<!-- x -->\n") == [3]
    assert accept.open_decisions("Uses `a\n## Decisions\n[NEEDS DECISION] pick` one\n") == [3]
    assert not accept.has_review(review + "    Reviewer: NO FINDINGS, 2026-11-28\n")
    assert not accept.has_review(review + "- a\n\n  ```\n  Reviewer: NO FINDINGS\n  ```\n")
    assert not accept.has_review(review + "Note `x\nReviewer: NO FINDINGS` here\n")
    assert accept.has_review(review + "<!-->\nReviewer: NO FINDINGS, 2026-11-28\n")
