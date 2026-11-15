import subprocess
import sys
from pathlib import Path

import pytest

from sdlc import accept, grill, status
from tests.conftest import git

ROOT = Path(__file__).resolve().parent.parent
SDLC = ROOT / "bin" / "sdlc"

DESIGN_BRANCH = """\
# Grill: build mode

## Rounds

| Round | Stage | Reviewer | Status | Note |
| --- | --- | --- | --- | --- |
| 1 | grill-spec | critic | ran | |

## Branches

### G3 What does a phone see when it loses the session?
- status: open
- severity: major
- reviewer: critic
- round: 1
- targets: spec.md R6
- why: the spec is silent on it
- recommendation: say that the phone shows the last step and retries

### G3.1 What happens when the join code expires mid-claim?
- status: resolved
- severity: major
- reviewer: critic
- round: 1
- parent: G3
- targets: spec.md R7
- why: two phones can hold the same sub-build
- recommendation: the claim is atomic on the server; the loser is told
- stance: fix
- resolution: accepted as recommended
- applied: yes
"""


def test_the_designs_example_branch_parses():
    doc = grill.loads(DESIGN_BRANCH)
    assert doc.title == "build mode"
    assert [b.id for b in doc.branches] == ["G3", "G3.1"]
    child = doc.branch("G3.1")
    assert child.title == "What happens when the join code expires mid-claim?"
    assert child.fields["status"] == "resolved"
    assert child.fields["parent"] == "G3"
    assert child.fields["targets"] == "spec.md R7"
    assert child.fields["applied"] == "yes"
    assert doc.rounds == [
        {"round": 1, "stage": "grill-spec", "reviewer": "critic", "status": "ran", "note": ""}
    ]


def test_dump_then_load_round_trips():
    doc = grill.loads(DESIGN_BRANCH)
    assert grill.loads(grill.dumps(doc)) == doc
    assert grill.dumps(grill.loads(grill.dumps(doc))) == grill.dumps(doc)


@pytest.mark.parametrize(
    "text",
    [
        "### G1 A branch before any heading\n- status: open\n",
        "# Grill: x\n\n## Branches\n\n### G1 No status\n- severity: major\n",
        "# Grill: x\n\n## Branches\n\n### G1 Bad status\n- status: maybe\n- severity: major\n",
        "# Grill: x\n\n## Branches\n\n### G1 Bad severity\n- status: open\n- severity: huge\n",
        "# Grill: x\n\n## Branches\n\n### G1 A\n- status: open\n- severity: nit\n\n"
        "### G1 Again\n- status: open\n- severity: nit\n",
        "# Grill: x\n\n## Branches\n\n### G2.1 Orphan\n- status: open\n- severity: nit\n"
        "- parent: G2\n",
    ],
)
def test_a_malformed_file_is_refused(text):
    with pytest.raises(grill.GrillError):
        grill.loads(text)


def new_doc(*reviewers: str, stage: str = "grill-spec") -> grill.Doc:
    doc = grill.Doc(title="build mode")
    grill.start_round(doc, stage, list(reviewers or ["critic"]))
    return doc


def add(doc, severity="major", reviewer="critic", parent=None, title="A finding"):
    return grill.add(
        doc, title=title, severity=severity, reviewer=reviewer, targets="spec.md R1",
        why="because", recommendation="do this", parent=parent,
    )  # fmt: skip


def test_ids_count_up_and_nest():
    doc = new_doc()
    assert add(doc).id == "G1"
    assert add(doc).id == "G2"
    assert add(doc, parent="G1").id == "G1.1"
    assert add(doc, parent="G1").id == "G1.2"
    assert add(doc, parent="G1.1").id == "G1.1.1"
    assert add(doc).id == "G3"
    assert [b.id for b in doc.branches] == ["G1", "G1.1", "G1.1.1", "G1.2", "G2", "G3"]


def test_a_branch_under_an_unknown_parent_is_refused():
    with pytest.raises(grill.GrillError, match="G9"):
        add(new_doc(), parent="G9")


def test_a_branch_needs_a_round_to_belong_to():
    with pytest.raises(grill.GrillError, match="round"):
        add(grill.Doc(title="x"))


def test_a_new_branch_is_open_in_the_current_round():
    doc = new_doc()
    branch = add(doc)
    assert branch.fields["status"] == "open"
    assert branch.fields["round"] == "1"


def test_resume_lands_on_the_first_open_branch_in_tree_order():
    doc = new_doc()
    add(doc)
    add(doc)
    add(doc, parent="G1")
    grill.reviewer_ran(doc, "critic")
    grill.resolve(doc, "G1", "fixed", applied=True)
    assert grill.next_step(doc) == ("branch", "G1.1")
    grill.resolve(doc, "G1.1", "fixed", applied=True)
    assert grill.next_step(doc) == ("branch", "G2")


def test_resume_lands_on_a_reviewer_that_has_not_run_before_any_branch():
    doc = new_doc("zoom-out", "critic")
    grill.reviewer_ran(doc, "zoom-out")
    add(doc, reviewer="zoom-out")
    assert grill.next_step(doc) == ("reviewer", "critic")


def test_blockers_and_majors_come_before_nits_in_the_walk():
    doc = new_doc()
    grill.reviewer_ran(doc, "critic")
    add(doc, severity="nit")
    add(doc, severity="major")
    assert grill.next_step(doc) == ("branch", "G2")
    grill.resolve(doc, "G2", "fixed", applied=True)
    assert grill.next_step(doc) == ("nits", "G1")


def test_nothing_left_means_the_round_is_done():
    doc = new_doc()
    grill.reviewer_ran(doc, "critic")
    assert grill.next_step(doc) == ("done", "")


def test_a_deferral_or_rejection_needs_a_reason():
    doc = new_doc()
    add(doc)
    with pytest.raises(grill.GrillError, match="reason"):
        grill.defer(doc, "G1", " ")
    with pytest.raises(grill.GrillError, match="reason"):
        grill.reject(doc, "G1", "")
    grill.defer(doc, "G1", "out of scope until v2")
    assert doc.branch("G1").fields["status"] == "deferred"
    assert doc.branch("G1").fields["resolution"] == "out of scope until v2"


def test_a_contest_needs_evidence():
    doc = new_doc()
    add(doc)
    with pytest.raises(grill.GrillError, match="evidence"):
        grill.set_stance(doc, "G1", "contest")
    grill.set_stance(doc, "G1", "contest", evidence="ADR 12 decides this: docs/adr/0012.md")
    assert doc.branch("G1").fields["stance"] == "contest"


def test_a_naive_reader_finding_cannot_be_contested():
    doc = new_doc("naive-reader")
    add(doc, reviewer="naive-reader")
    with pytest.raises(grill.GrillError, match="naive-reader"):
        grill.set_stance(doc, "G1", "contest", evidence="it is defined in the glossary")
    grill.set_stance(doc, "G1", "fix")


def test_only_a_nit_can_be_declined():
    doc = new_doc()
    add(doc, severity="major")
    add(doc, severity="nit")
    with pytest.raises(grill.GrillError, match="nit"):
        grill.set_stance(doc, "G1", "decline")
    grill.set_stance(doc, "G2", "decline")


def test_an_unknown_stance_is_refused():
    doc = new_doc()
    add(doc)
    with pytest.raises(grill.GrillError, match="stance"):
        grill.set_stance(doc, "G1", "ignore")


def test_severity_is_fixed_once_given():
    doc = new_doc()
    add(doc, severity="blocker")
    assert not hasattr(grill, "set_severity")
    assert doc.branch("G1").fields["severity"] == "blocker"


def test_nits_are_declined_in_one_batch():
    doc = new_doc()
    add(doc, severity="nit")
    add(doc, severity="major")
    add(doc, severity="nit")
    assert grill.decline_nits(doc) == ["G1", "G3"]
    assert doc.branch("G1").fields["status"] == "rejected"
    assert doc.branch("G2").fields["status"] == "open"


def test_a_fixed_branch_reopens_in_the_current_round():
    doc = new_doc()
    add(doc)
    grill.reviewer_ran(doc, "critic")
    grill.resolve(doc, "G1", "fixed", applied=True)
    grill.start_round(doc, "grill-spec", ["critic"])
    grill.reopen(doc, "G1", "the fix left the retry case out")
    branch = doc.branch("G1")
    assert branch.fields["status"] == "open"
    assert branch.fields["round"] == "2"
    assert "retry case" in branch.fields["reopened"]


def test_a_deferred_or_rejected_branch_stays_settled():
    doc = new_doc()
    add(doc)
    grill.defer(doc, "G1", "later")
    with pytest.raises(grill.GrillError, match="settled"):
        grill.reopen(doc, "G1", "again")


def test_a_fourth_round_is_refused_unless_the_author_says_go_on():
    doc = new_doc()
    for _ in range(2):
        grill.reviewer_ran(doc, "critic")
        grill.start_round(doc, "grill-spec", ["critic"])
    grill.reviewer_ran(doc, "critic")
    with pytest.raises(grill.GrillError, match="three rounds"):
        grill.start_round(doc, "grill-spec", ["critic"])
    assert grill.start_round(doc, "grill-spec", ["critic"], extra=True) == 4


def test_a_round_cannot_start_while_the_last_one_is_unfinished():
    doc = new_doc("zoom-out", "critic")
    grill.reviewer_ran(doc, "zoom-out")
    with pytest.raises(grill.GrillError, match="critic"):
        grill.start_round(doc, "grill-spec", ["critic"])


def test_a_reviewer_not_in_the_round_is_refused():
    with pytest.raises(grill.GrillError, match="readiness"):
        grill.reviewer_ran(new_doc(), "readiness")


def test_counts_separate_what_shuts_the_gate_from_what_does_not():
    doc = new_doc("zoom-out", "critic")
    grill.reviewer_ran(doc, "zoom-out")
    add(doc, severity="blocker", reviewer="zoom-out")
    add(doc, severity="major", reviewer="zoom-out")
    add(doc, severity="nit", reviewer="zoom-out")
    add(doc, severity="major", reviewer="zoom-out")
    grill.defer(doc, "G4", "later")
    assert grill.counts(doc) == {
        "round": 1, "open": 2, "nits": 1, "deferred": 1, "not_run": ["critic"],
    }  # fmt: skip


def gate(doc: grill.Doc) -> list[str]:
    return grill.blocking(doc)


def test_an_open_major_shuts_the_gate_and_an_open_nit_does_not():
    doc = new_doc()
    grill.reviewer_ran(doc, "critic")
    add(doc, severity="nit")
    assert gate(doc) == []
    add(doc, severity="major")
    assert any("G2" in reason for reason in gate(doc))


def test_a_reviewer_that_did_not_run_shuts_the_gate_until_deferred():
    doc = new_doc("zoom-out", "critic")
    grill.reviewer_ran(doc, "zoom-out")
    grill.reviewer_failed(doc, "critic", "timed out twice")
    assert any("critic" in reason for reason in gate(doc))
    assert grill.counts(doc)["not_run"] == ["critic"]
    grill.reviewer_deferred(doc, "critic", "the author accepts without it: small change")
    assert gate(doc) == []


def test_deferring_a_reviewer_needs_a_reason():
    doc = new_doc()
    with pytest.raises(grill.GrillError, match="reason"):
        grill.reviewer_deferred(doc, "critic", "")


def test_a_grill_that_never_ran_shuts_the_gate():
    assert gate(grill.Doc(title="x")) != []


def test_a_clean_round_with_no_findings_opens_the_gate():
    doc = new_doc()
    grill.reviewer_ran(doc, "critic")
    assert gate(doc) == []
    assert "found nothing" in grill.dumps(doc)


@pytest.mark.parametrize(
    ("tier", "stage", "reviewers"),
    [
        (2, "grill-plan", ["critic", "readiness"]),
        (3, "grill-spec", ["zoom-out", "naive-reader", "critic"]),
        (3, "grill-plan", ["zoom-out", "critic", "readiness"]),
    ],
)
def test_each_grill_has_its_reviewers(tier, stage, reviewers):
    assert grill.reviewers_for(tier, stage) == reviewers


@pytest.mark.parametrize(("tier", "stage"), [(1, "plan"), (2, "grill-spec"), (2, "spec")])
def test_a_stage_with_no_grill_has_no_reviewers(tier, stage):
    with pytest.raises(grill.GrillError):
        grill.reviewers_for(tier, stage)


# With the files and the command.


def put(folder: Path, tier: int, stage: str, accepted=()) -> Path:
    data = status.new(issue="34", slug="build-mode", tier=tier, reasons=[])
    status.set_stage(data, stage)
    for artifact in accepted:
        (folder / f"{artifact}.md").write_text(f"# {artifact}\n")
        status.record_acceptance(data, folder, artifact, date="2026-11-15")
    status.save(folder, data)
    repo = folder.parents[2]
    git(repo, "add", ".")
    git(repo, "commit", "-q", "-m", "docs: set up")
    return repo


def sdlc(*args: str, cwd: Path):
    return subprocess.run(
        [sys.executable, str(SDLC), *args], cwd=cwd, capture_output=True, text=True
    )


def ok(*args: str, cwd: Path) -> str:
    result = sdlc(*args, cwd=cwd)
    assert result.returncode == 0, result.stderr
    return result.stdout


FINDING = ["--severity", "major", "--reviewer", "critic", "--targets", "spec.md R1",
           "--why", "because", "--recommendation", "do this"]  # fmt: skip


def test_acceptance_waits_for_the_grill(feature: Path):
    repo = put(feature, 3, "grill-spec", accepted=["intent"])
    (feature / "spec.md").write_text("# spec\n")

    refused = sdlc("accept", "spec", cwd=repo)
    assert refused.returncode == 1
    assert "grill" in refused.stderr

    out = ok("grill", "round", cwd=repo)
    assert "zoom-out, naive-reader, critic" in out
    for name in ("zoom-out", "naive-reader"):
        ok("grill", "reviewer", name, "--status", "ran", cwd=repo)
    refused = sdlc("accept", "spec", cwd=repo)
    assert refused.returncode == 1
    assert "critic" in refused.stderr

    ok("grill", "reviewer", "critic", "--status", "ran", cwd=repo)
    assert "S1" in ok("grill", "add", "--title", "No retry case", *FINDING, cwd=repo)
    assert status.load(feature)["grill"]["spec"] == {
        "round": 1, "open": 1, "deferred": 0, "not_run": [],
    }  # fmt: skip
    refused = sdlc("accept", "spec", cwd=repo)
    assert refused.returncode == 1
    assert "S1" in refused.stderr

    ok("grill", "add", "--title", "Wording", *FINDING[:1], "nit", *FINDING[2:], cwd=repo)
    ok("grill", "stance", "S1", "--stance", "fix", cwd=repo)
    ok("grill", "resolve", "S1", "--resolution", "added R9", "--applied", cwd=repo)
    assert status.load(feature)["grill"]["spec"]["open"] == 0

    assert sdlc("accept", "spec", cwd=repo).returncode == 0
    assert status.load(feature)["stage"] == "plan"
    files = git(repo, "show", "--name-only", "--format=", "HEAD").splitlines()
    assert "docs/features/34-build-mode/grill-spec.md" in files


def test_the_next_command_says_where_to_resume(feature: Path):
    repo = put(feature, 2, "grill-plan", accepted=["intent", "spec"])
    (feature / "plan.md").write_text("# plan\n")
    assert "start a round" in ok("grill", "next", cwd=repo)
    ok("grill", "round", cwd=repo)
    assert "reviewer: critic" in ok("grill", "next", cwd=repo)
    ok("grill", "reviewer", "critic", "--status", "ran", cwd=repo)
    ok("grill", "reviewer", "readiness", "--status", "not-run", "--reason", "timed out", cwd=repo)
    assert "reviewer: readiness" in ok("grill", "next", cwd=repo)
    ok("grill", "reviewer", "readiness", "--status", "ran", cwd=repo)
    ok("grill", "add", "--title", "No retry case", *FINDING, cwd=repo)
    out = ok("grill", "next", cwd=repo)
    assert "branch: P1" in out
    assert "No retry case" in out
    ok("grill", "defer", "P1", "--reason", "v2", cwd=repo)
    assert "done" in ok("grill", "next", cwd=repo)


def test_a_fix_commit_carries_the_branch_in_a_footer(feature: Path):
    repo = put(feature, 3, "grill-spec", accepted=["intent"])
    (feature / "spec.md").write_text("# spec\n")
    git(repo, "add", ".")
    git(repo, "commit", "-q", "-m", "docs(spec): draft for the grill")
    ok("grill", "round", cwd=repo)
    ok("grill", "add", "--title", "No retry case", *FINDING, cwd=repo)
    (feature / "spec.md").write_text("# spec\n\n- **R9.** It retries.\n")
    ok("grill", "stance", "S1", "--stance", "fix", cwd=repo)
    ok("grill", "apply", "S1", "--resolution", "added R9", cwd=repo)
    message = git(repo, "log", "-1", "--format=%B")
    assert message.splitlines()[0] == "docs(spec): grill fix S1"
    assert "Grill: S1" in message
    assert "Refs: #34" in message
    doc = grill.load(feature, "grill-spec")
    assert doc.branch("S1").fields["status"] == "resolved"
    assert doc.branch("S1").fields["applied"] == "yes"
    assert git(repo, "status", "--porcelain") == ""
    assert grill.fix_commit(repo, "S1") == git(repo, "rev-parse", "HEAD")


def test_applying_with_nothing_changed_is_refused(feature: Path):
    repo = put(feature, 3, "grill-spec", accepted=["intent"])
    (feature / "spec.md").write_text("# spec\n")
    git(repo, "add", ".")
    git(repo, "commit", "-q", "-m", "docs(spec): draft for the grill")
    ok("grill", "round", cwd=repo)
    ok("grill", "add", "--title", "No retry case", *FINDING, cwd=repo)
    result = sdlc("grill", "apply", "S1", "--resolution", "added R9", cwd=repo)
    assert result.returncode == 1
    assert "no change" in result.stderr


def test_the_grill_command_refuses_at_a_stage_with_no_grill(feature: Path):
    repo = put(feature, 2, "spec", accepted=["intent"])
    result = sdlc("grill", "round", cwd=repo)
    assert result.returncode == 1
    assert "no grill" in result.stderr


def test_a_t2_grill_can_re_accept_a_spec_it_changed(feature: Path):
    repo = put(feature, 2, "grill-plan", accepted=["intent", "spec"])
    (feature / "plan.md").write_text("# plan\n")
    ok("grill", "round", cwd=repo)
    for name in ("critic", "readiness"):
        ok("grill", "reviewer", name, "--status", "ran", cwd=repo)
    (feature / "spec.md").write_text("# spec\n\n- **R9.** It retries.\n")
    assert sdlc("accept", "spec", cwd=repo).returncode == 0
    assert status.load(feature)["stage"] == "grill-plan"
    assert sdlc("accept", "plan", cwd=repo).returncode == 0
    assert status.load(feature)["stage"] == "build"


def test_accept_module_checks_the_grill_gate(feature: Path):
    repo = put(feature, 2, "grill-plan", accepted=["intent", "spec"])
    (feature / "plan.md").write_text("# plan\n")
    with pytest.raises(accept.AcceptError, match="grill"):
        accept.accept(repo, feature, "plan", date="2026-11-16")


def test_a_duplicate_is_closed_in_favour_of_the_branch_that_stays():
    doc = new_doc("naive-reader", "critic")
    add(doc, severity="major", reviewer="naive-reader")
    add(doc, severity="blocker", reviewer="critic")
    grill.duplicate(doc, "G1", of="G2")
    assert doc.branch("G1").fields["status"] == "rejected"
    assert doc.branch("G1").fields["resolution"] == "duplicate of G2"
    assert doc.branch("G2").fields["status"] == "open"


def test_the_branch_that_stays_must_be_at_least_as_severe():
    doc = new_doc("naive-reader", "critic")
    add(doc, severity="major", reviewer="naive-reader")
    add(doc, severity="blocker", reviewer="critic")
    with pytest.raises(grill.GrillError, match="severe"):
        grill.duplicate(doc, "G2", of="G1")


def test_a_branch_is_not_its_own_duplicate():
    doc = new_doc()
    add(doc)
    with pytest.raises(grill.GrillError):
        grill.duplicate(doc, "G1", of="G1")


def test_the_duplicate_command(feature: Path):
    repo = put(feature, 3, "grill-spec", accepted=["intent"])
    ok("grill", "round", cwd=repo)
    ok("grill", "add", "--title", "A", *FINDING, cwd=repo)
    ok("grill", "add", "--title", "A again", *FINDING, cwd=repo)
    assert "S2" in ok("grill", "duplicate", "S2", "--of", "S1", cwd=repo)
    assert status.load(feature)["grill"]["spec"]["open"] == 1


# One record per grill stage (issue #17).


def record(folder: Path, name: str, stage: str, rounds: int, findings: int = 0,
           reviewers=("critic",)) -> None:  # fmt: skip
    """Write a grill record by hand: finished rounds, then open majors in the last one."""
    doc = grill.Doc(title="build mode")
    for _ in range(rounds):
        grill.start_round(doc, stage, list(reviewers), extra=True)
        for name_ in reviewers:
            grill.reviewer_ran(doc, name_)
    for _ in range(findings):
        add(doc)
    (folder / name).write_text(grill.dumps(doc))


def commit_all(repo: Path) -> None:
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "docs: fixture")


def changed(repo: Path) -> str:
    return git(repo, "status", "--porcelain")


def test_the_spec_grill_writes_only_its_own_record(feature: Path):
    repo = put(feature, 3, "grill-spec", accepted=["intent"])
    ok("grill", "round", cwd=repo)
    assert "S1" in ok("grill", "add", "--title", "A", *FINDING, cwd=repo)
    assert (feature / "grill-spec.md").is_file()
    assert not (feature / "grill-plan.md").exists()
    assert not (feature / "grill.md").exists()


def test_the_plan_grill_never_touches_the_spec_record(feature: Path):
    repo = put(feature, 3, "grill-plan", accepted=["intent", "spec"])
    record(feature, "grill-spec.md", "grill-spec", rounds=2, findings=1)
    commit_all(repo)
    ok("grill", "round", cwd=repo)
    assert "P1" in ok("grill", "add", "--title", "A", *FINDING, cwd=repo)
    assert (feature / "grill-plan.md").is_file()
    assert "grill-spec.md" not in changed(repo)
    assert not (feature / "grill.md").exists()


def test_a_legacy_record_is_used_at_both_stages_spec(feature: Path):
    repo = put(feature, 3, "grill-spec", accepted=["intent"])
    record(feature, "grill.md", "grill-spec", rounds=1, findings=1)
    commit_all(repo)
    ok("grill", "round", cwd=repo)
    assert "G2" in ok("grill", "add", "--title", "B", *FINDING, cwd=repo)
    assert "grill.md" in changed(repo)
    assert not (feature / "grill-spec.md").exists()
    assert not (feature / "grill-plan.md").exists()


def test_a_legacy_record_is_used_at_both_stages_plan(feature: Path):
    repo = put(feature, 3, "grill-plan", accepted=["intent", "spec"])
    record(feature, "grill.md", "grill-spec", rounds=3, findings=1)
    commit_all(repo)
    refused = sdlc("grill", "round", cwd=repo)
    assert refused.returncode == 1
    assert "three rounds have run" in refused.stderr
    ok("grill", "round", "--extra", cwd=repo)
    assert "G2" in ok("grill", "add", "--title", "B", *FINDING, cwd=repo)
    assert "grill.md" in changed(repo)
    assert not (feature / "grill-spec.md").exists()
    assert not (feature / "grill-plan.md").exists()


def test_a_plan_grill_counts_its_own_rounds(feature: Path):
    repo = put(feature, 3, "grill-plan", accepted=["intent", "spec"])
    record(feature, "grill-spec.md", "grill-spec", rounds=3)
    commit_all(repo)
    assert "round 1 of grill-plan" in ok("grill", "round", cwd=repo)
    assert grill.load(feature, "grill-plan").round == 1
    for number in (1, 2, 3):
        if number > 1:
            assert f"round {number} of grill-plan" in ok("grill", "round", cwd=repo)
        for name in ("zoom-out", "critic", "readiness"):
            ok("grill", "reviewer", name, "--status", "ran", cwd=repo)
    refused = sdlc("grill", "round", cwd=repo)
    assert refused.returncode == 1
    assert "three rounds have run" in refused.stderr


def test_ids_carry_the_records_prefix(tmp_path: Path):
    spec = grill.new(tmp_path, {"slug": "build-mode", "stage": "grill-spec", "tier": 3})
    grill.start_round(spec, "grill-spec", ["critic"])
    assert add(spec).id == "S1"
    assert add(spec).id == "S2"
    assert add(spec, parent="S1").id == "S1.1"
    plan = grill.new(tmp_path, {"slug": "build-mode", "stage": "grill-plan", "tier": 3})
    grill.start_round(plan, "grill-plan", ["critic"])
    assert add(plan).id == "P1"
    assert add(plan, parent="P1").id == "P1.1"


EVERY_PREFIX = """\
# Grill: mixed

## Branches

### S1 Spec finding
- status: open
- severity: major

### P2 Plan finding
- status: resolved
- severity: blocker

### G3 Old finding
- status: deferred
- severity: major

### G3.1 Old child
- status: open
- severity: nit
- parent: G3

### X1 Not a branch
- status: rejected
- severity: nit
"""


def test_the_reader_takes_every_prefix():
    doc = grill.loads(EVERY_PREFIX)
    assert [b.id for b in doc.branches] == ["S1", "P2", "G3", "G3.1"]
    child = doc.branch("G3.1")
    assert child.fields["status"] == "open"
    assert child.fields["severity"] == "nit"


@pytest.mark.parametrize(
    ("tier", "stage", "line"),
    [
        (3, "grill-spec", "Grills spec.md."),
        (3, "grill-plan", "Grills plan.md."),
        (2, "grill-plan", "Grills plan.md and spec.md together."),
    ],
)
def test_a_new_record_says_what_it_grills(feature: Path, tier, stage, line):
    accepted = ["intent"] if stage == "grill-spec" else ["intent", "spec"]
    repo = put(feature, tier, stage, accepted=accepted)
    ok("grill", "round", cwd=repo)
    name = f"{stage}.md"
    lines = (feature / name).read_text().splitlines()
    assert lines[0] == "# Grill: build-mode"
    assert lines[2] == line
    doc = grill.load(feature, stage)
    assert doc.grills == line
    assert grill.loads(grill.dumps(doc), prefix=doc.prefix) == doc


def test_apply_commits_the_stages_record(feature: Path):
    repo = put(feature, 3, "grill-plan", accepted=["intent", "spec"])
    (feature / "plan.md").write_text("# plan\n")
    commit_all(repo)
    ok("grill", "round", cwd=repo)
    ok("grill", "add", "--title", "No retry case", *FINDING, cwd=repo)
    (feature / "plan.md").write_text("# plan\n\nIt retries.\n")
    ok("grill", "stance", "P1", "--stance", "fix", cwd=repo)
    ok("grill", "apply", "P1", "--resolution", "added the retry", cwd=repo)
    files = set(git(repo, "show", "--name-only", "--format=", "HEAD").splitlines())
    folder = "docs/features/34-build-mode"
    assert files == {f"{folder}/plan.md", f"{folder}/grill-plan.md", f"{folder}/status.yaml"}
    assert "Grill: P1" in git(repo, "log", "-1", "--format=%B")


def test_apply_commits_a_legacy_record(feature: Path):
    repo = put(feature, 3, "grill-plan", accepted=["intent", "spec"])
    (feature / "plan.md").write_text("# plan\n")
    record(feature, "grill.md", "grill-spec", rounds=1)
    commit_all(repo)
    ok("grill", "round", cwd=repo)
    assert "G1" in ok("grill", "add", "--title", "No retry case", *FINDING, cwd=repo)
    (feature / "plan.md").write_text("# plan\n\nIt retries.\n")
    ok("grill", "stance", "G1", "--stance", "fix", cwd=repo)
    ok("grill", "apply", "G1", "--resolution", "added the retry", cwd=repo)
    files = set(git(repo, "show", "--name-only", "--format=", "HEAD").splitlines())
    folder = "docs/features/34-build-mode"
    assert files == {f"{folder}/plan.md", f"{folder}/grill.md", f"{folder}/status.yaml"}
    assert changed(repo) == ""
    assert not (feature / "grill-plan.md").exists()


def test_legacy_record_wins_over_a_new_one(feature: Path):
    repo = put(feature, 2, "grill-plan", accepted=["intent", "spec"])
    record(feature, "grill.md", "grill-plan", rounds=1)
    record(feature, "grill-plan.md", "grill-plan", rounds=1)
    commit_all(repo)
    ok("grill", "round", cwd=repo)
    ok("grill", "add", "--title", "A", *FINDING, cwd=repo)
    status_lines = changed(repo)
    assert "grill.md" in status_lines
    assert "grill-plan.md" not in status_lines


def test_a_broken_record_is_named_in_the_error(feature: Path):
    repo = put(feature, 2, "grill-plan", accepted=["intent", "spec"])
    (feature / "grill-plan.md").write_text(
        "# Grill: build-mode\n\n## Rounds\n\n" + grill.ROUNDS_HEAD + "\n"
        "| --- | --- | --- | --- | --- |\n| x | grill-plan | critic | ran | |\n"
    )
    result = sdlc("grill", "next", cwd=repo)
    assert result.returncode == 1
    assert "grill-plan.md: line" in result.stderr


def test_status_takes_each_stages_own_round(feature: Path):
    repo = put(feature, 3, "grill-plan", accepted=["intent", "spec"])
    record(feature, "grill-spec.md", "grill-spec", rounds=3)
    data = status.load(feature)
    data["grill"]["spec"] = {"round": 3, "open": 0, "deferred": 0, "not_run": []}
    status.save(feature, data)
    commit_all(repo)
    ok("grill", "round", cwd=repo)
    assert (feature / "grill-plan.md").is_file()
    data = status.load(feature)
    assert data["grill"]["plan"]["round"] == 1
    assert data["grill"]["spec"] == {"round": 3, "open": 0, "deferred": 0, "not_run": []}
