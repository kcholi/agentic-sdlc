import subprocess
import sys
from pathlib import Path

import pytest

from sdlc import session, status
from tests.conftest import git

ROOT = Path(__file__).resolve().parent.parent
SDLC = ROOT / "bin" / "sdlc"


def sdlc(*args: str, cwd: Path):
    return subprocess.run([sys.executable, str(SDLC), *args], cwd=cwd, capture_output=True, text=True)


def ok(*args: str, cwd: Path) -> str:
    result = sdlc(*args, cwd=cwd)
    assert result.returncode == 0, result.stderr
    return result.stdout


def put(folder: Path, tier: int = 1, stage: str = "design", **keys) -> Path:
    """Commit the ticket's status, with any of its keys set, and return the repo."""
    data = status.new(issue="34", slug="build-mode", tier=tier, reasons=[])
    data.update(keys)
    status.set_stage(data, stage)
    status.save(folder, data)
    repo = folder.parents[2]
    git(repo, "add", ".")
    git(repo, "commit", "-q", "-m", "docs: set up")
    return repo


START = ("start", "--ticket", "34", "--slug", "x", "--tier", "2")


def test_start_records_the_mode_and_scores(repo: Path):
    ok(*START, "--scores", "1,2,1", "--autopilot", cwd=repo)
    data = status.load(repo / "docs" / "features" / "34-x")
    assert data["autopilot"] is True
    assert data["scores"] == [1, 2, 1]


@pytest.mark.parametrize(
    "extra",
    [
        ["--autopilot"],
        ["--scores", "1,2"],
        ["--scores", "1,2,4"],
        ["--scores", "1,2,x"],
        ["--scores", "", "--autopilot"],
    ],
)
def test_start_refuses_autopilot_without_valid_scores(repo: Path, extra):
    result = sdlc(*START, *extra, cwd=repo)
    assert result.returncode == 1
    assert "scores" in result.stderr
    assert not git(repo, "branch", "--list", "34-x")


def test_retier_sets_or_clears_the_scores(feature: Path):
    repo = put(feature, tier=1, scores=[1, 1, 1])
    ok("retier", "--tier", "1", "--reason", "riskier", "--scores", "1,3,1", cwd=repo)
    data = status.load(feature)
    assert data["tier"] == 1
    assert data["scores"] == [1, 3, 1]
    assert "riskier" in data["tier_reasons"][-1]
    assert sdlc("retier", "--tier", "1", "--reason", "same", cwd=repo).returncode == 1
    assert status.load(feature)["scores"] == [1, 3, 1]
    assert sdlc("retier", "--tier", "2", "--reason", "bad", "--scores", "9,9,9", cwd=repo).returncode == 1
    assert status.load(feature)["tier"] == 1
    ok("retier", "--tier", "2", "--reason", "bigger", cwd=repo)
    assert status.load(feature)["scores"] is None


def test_the_autopilot_command_saves_without_a_commit(feature: Path):
    repo = put(feature)
    head = git(repo, "rev-parse", "HEAD")
    for value in ("on", "on", "off", "off"):
        assert f"autopilot: {value}" in ok("autopilot", value, cwd=repo)
        assert status.load(feature)["autopilot"] is (value == "on")
    ok("autopilot", "on", cwd=repo)
    assert git(repo, "rev-parse", "HEAD") == head


def test_the_autopilot_command_refusals(feature: Path):
    repo = put(feature, stage="done")
    result = sdlc("autopilot", "on", cwd=repo)
    assert result.returncode == 1
    assert "done" in result.stderr
    assert status.load(feature)["autopilot"] is False
    git(repo, "switch", "-q", "main")
    for value in ("on", "off"):
        result = sdlc("autopilot", value, cwd=repo)
        assert result.returncode == 1
        assert "no feature folder" in result.stderr


def test_next_and_the_summary_name_the_mode(feature: Path, gh):
    repo = put(feature)
    assert "autopilot: off" in ok("next", cwd=repo)
    assert "autopilot" not in session.summary(repo)
    ok("autopilot", "on", cwd=repo)
    assert "autopilot: on" in ok("next", cwd=repo)
    assert "stage design, autopilot on." in session.summary(repo)


REVIEW = "\n## Review\n\nReviewer: NO FINDINGS, 2026-11-23\n"


def design_text(files: str = "- **Files:** `src/a.py`, `tests/test_a.py`", review: str = REVIEW) -> str:
    top = "# X\n\n## Behaviour\n\n- **R1.** It works.\n\n## Plan\n\n### Batch 1: it\n\n"
    return f"{top}{files}\n- **Tests:** `t` (R1)\n{review}"


def ready(folder: Path, text: str | None = None, tier: int = 1, **keys) -> Path:
    """A ticket at design that `--auto` accepts, unless `text` or `keys` say otherwise."""
    root = folder.parents[2]
    (root / ".claude").mkdir(exist_ok=True)
    (root / ".claude" / "sdlc.yaml").write_text('protected_paths: ["hooks/**"]\n')
    (root / "src").mkdir(exist_ok=True)
    (root / "src" / "a.py").write_text("x\n")
    repo = put(folder, tier=tier, **{"autopilot": True, "scores": [1, 2, 1], **keys})
    (folder / "design.md").write_text(design_text() if text is None else text)
    return repo


def refused(folder: Path, *words: str, artifact: str = "design") -> None:
    """`accept --auto` exits 1 with every word in its message, and changes nothing."""
    repo = folder.parents[2]
    before = ((folder / "status.yaml").read_text(), git(repo, "rev-parse", "HEAD"), git(repo, "status", "--porcelain"))
    result = sdlc("accept", artifact, "--auto", cwd=repo)
    assert result.returncode == 1, result.stdout + result.stderr
    for word in words:
        assert word in result.stderr
    after = ((folder / "status.yaml").read_text(), git(repo, "rev-parse", "HEAD"), git(repo, "status", "--porcelain"))
    assert after == before


@pytest.mark.parametrize("tier", [1, 2])
@pytest.mark.parametrize(
    "files",
    [
        "- **Files:** `src/a.py`, `tests/test_a.py`",
        "- **Files:**\n  - `src/a.py`\n  - `./new/b.py`",
        "- **Files:** `src/a.py`,\n`src/b.py`",
    ],
)
def test_auto_accept_records_autopilot(feature: Path, gh, tier, files):
    repo = ready(feature, design_text(files), tier=tier)
    ok("accept", "design", "--auto", cwd=repo)
    data = status.load(feature)
    assert data["stage"] == "build"
    assert data["accepted"]["design"]["by"] == "autopilot"
    assert "Accepted: design" in git(repo, "log", "-1", "--format=%B")
    assert status.mismatches(data, feature) == []


def test_auto_accept_refuses_with_the_mode_off(feature: Path):
    ready(feature, autopilot=False)
    refused(feature, "autopilot is off")


@pytest.mark.parametrize("scores", [None, [3, 0, 0], [0, 3, 0], [0, 0, 3]])
def test_auto_accept_refuses_a_score_of_three_or_none(feature: Path, scores):
    ready(feature, scores=scores)
    refused(feature, "score")


BATCH_TWO = "- **Files:** `src/a.py`\n- **Tests:** `t`\n\n### Batch 2: more\n\n- **Files:** "


@pytest.mark.parametrize(
    "files",
    [
        "- **Files:** `src/a.py`, `hooks/gate.py`",
        "- **Files:** `./hooks/gate.py`",
        "- **Files:** `src/../hooks/gate.py`",
        BATCH_TWO + "`hooks/gate.py`",
        "- **Files:** `src/a.py`,\n  `hooks/gate.py`",
        "- **Files:** `src/a.py`,\n`hooks/gate.py`",
        "- **Files:**\n  - `src/a.py`\n  - ``hooks/gate.py``",
    ],
)
def test_auto_accept_refuses_a_protected_file(feature: Path, files):
    ready(feature, design_text(files))
    refused(feature, "hooks/**", "protected")


@pytest.mark.parametrize(
    "files",
    [
        "",
        "- **Files:**",
        "- **Files:** hooks/gate.py",
        "- **Files:** `src/a.py`, hooks/gate.py",
        "- **Files:** `src/a.py` and others",
        "- **Files:** `src/a.py`\n- **Files:** `src/b.py`",
        BATCH_TWO,
        "- **Files:** `src/*.py`",
        "- **Files:** `src/{a,b}.py`",
        "- **Files:** `src/`",
        "- **Files:** `src`",
        "- **Files:** `/etc/passwd`",
        "- **Files:** `../other/a.py`",
        "- **Files:** `src/a.py`, `unclosed",
    ],
)
def test_auto_accept_refuses_files_it_cannot_read(feature: Path, files):
    ready(feature, design_text(files))
    refused(feature, "files")


def test_auto_accept_at_tier_one_needs_the_review(feature: Path):
    ready(feature, design_text(review=""))
    refused(feature, "## Review")


def test_auto_accept_refuses_an_accepted_design(feature: Path, gh):
    repo = ready(feature)
    ok("accept", "design", "--auto", cwd=repo)
    refused(feature, "already accepted")
    (feature / "design.md").write_text(design_text() + "\nmore\n")
    refused(feature, "already accepted")


def test_auto_accept_refuses_a_legacy_document(feature: Path):
    ready(feature)
    (feature / "plan.md").write_text("# plan\n")
    refused(feature, "design", "--auto", artifact="plan")


def test_a_refused_auto_accept_changes_nothing_and_gives_every_reason(feature: Path):
    ready(feature, design_text("- **Files:** `hooks/gate.py`, `src/`", review=""), autopilot=False, scores=[3, 1, 1])
    refused(feature, "autopilot is off", "score", "## Review", "protected", "`src/`")


def test_the_author_accepts_with_the_mode_on(feature: Path, gh):
    repo = ready(feature, design_text("- **Files:** `hooks/gate.py`", review=""), scores=[3, 3, 3])
    ok("accept", "design", cwd=repo)
    data = status.load(feature)
    assert data["stage"] == "build"
    assert "by" not in data["accepted"]["design"]


def test_accepting_again_removes_by_autopilot(feature: Path, gh):
    repo = ready(feature)
    ok("accept", "design", "--auto", cwd=repo)
    (feature / "design.md").write_text(design_text() + "\nmore\n")
    ok("accept", "design", cwd=repo)
    assert "by" not in status.load(feature)["accepted"]["design"]


@pytest.mark.parametrize("scores", [None, [1, 3, 1]])
def test_a_risky_automatic_acceptance_goes_to_the_author(feature: Path, gh, scores):
    repo = ready(feature)
    ok("accept", "design", "--auto", cwd=repo)
    assert "first:" not in ok("next", cwd=repo)
    assert sdlc("accept", "design", cwd=repo).returncode == 1
    put(feature, stage="review", autopilot=True, scores=scores, accepted=status.load(feature)["accepted"])
    (feature / "summary.md").write_text("# Summary\n")
    assert "first:" in ok("next", cwd=repo)
    result = sdlc("ship", "--no-push", cwd=repo)
    assert result.returncode == 1
    assert "autopilot" in result.stderr
    ok("accept", "design", cwd=repo)
    data = status.load(feature)
    assert data["stage"] == "review"
    assert "by" not in data["accepted"]["design"]
    assert "first:" not in ok("next", cwd=repo)
    assert "autopilot" not in sdlc("ship", "--no-push", cwd=repo).stderr


def flat(*parts: str) -> str:
    return " ".join((ROOT / Path(*parts)).read_text().split())


def skill(name: str) -> str:
    return flat("skills", name, "SKILL.md")


@pytest.mark.parametrize(
    ("name", "rules"),
    [
        ("triage", ["--scores", "--autopilot", "only when the author picks it", "run `sdlc:next`"]),
        ("next", ["autopilot: on", "a `first:` line is a stop"]),
        (
            "design",
            [
                "sdlc accept design --auto",
                "in autopilot, at tier 1 too",
                "(autopilot)",
                "hard to undo",
                "no clear recommendation",
                "fails twice",
                "second pass still leaves a blocker",
                "sdlc retier --tier",
                "except `sdlc accept design --auto` in autopilot",
                "run `sdlc:next`",
            ],
        ),
        (
            "build",
            ["changes an R", "protected path", "three attempts", "passes before", "refused by the gate", "`sdlc:next`"],
        ),
        ("ship", ["## Autopilot decisions", "by: autopilot", "outside the ticket's folder", "still finds a blocker"]),
    ],
)
def test_each_stage_skill_names_its_autopilot_rules(name, rules):
    text = skill(name)
    for rule in ["In autopilot", *rules]:
        assert rule.lower() in text.lower(), rule


def test_the_design_skill_keeps_its_rules_with_the_mode_off():
    text = skill("design")
    assert "at tier 2 only" in text
    assert "Only the author's choice counts as acceptance, except" in text
    assert "It never accepts the design for the author, except" in text
    assert "**Accept and go on to the build**" in text
    assert "ask with the question dialog: go on to the review and ship now, or stop here" in skill("build")
    assert "tier 1 in autopilot" in flat("agents", "reviewer.md")
    assert "autopilot" in flat("templates", "agents-block.md")
    assert "autopilot" in flat("templates", "design.md")


def test_only_the_author_invokes_the_autopilot_skill():
    text = (ROOT / "skills" / "autopilot" / "SKILL.md").read_text()
    front = text.split("---")[1]
    assert "disable-model-invocation: true" in front
    assert "argument-hint: on | off" in front
    assert "sdlc autopilot" in text


@pytest.mark.parametrize(
    "files",
    [
        "**Files:** `src/a.py`\n- `hooks/gate.py`",
        "- **Files:** `src/a.py`\n- `hooks/gate.py`",
        "- **Files:** `src/link.py`",
        "- **Files:** `linked/gate.py`",
        "- **Files:** `Hooks/gate.py`",
        "- **Files:** `src/a.py`\n- **`hooks/gate.py`**",
        "- **Files:** `src/a.py`\n- **New:** `hooks//gate.py`",
        "- **Files:** `src/a.py`\n\n    ```\n    hooks/gate.py\n    ```",
        "- **Files:** `src/a.py`\n\n```\n### Batch 9\n- **Files:** `hooks/gate.py`\n```",
        "<!--\n- **Files:** `hooks/gate.py`\n-->\n- **Files:** `src/a.py`",
        "- **Files:** `src/a.py`\n\n<!-->\n\n### Batch 2\n\n- **Files:** `hooks/gate.py`\n\n<!-- x -->",
        "- **Files:** `src/a.py`\n\n<!-- ends with `-->`\n\n### Batch 2\n\n- **Files:** `hooks/gate.py`",
        "- **Files:** `src/a.py`\n\n```\n### Batch 2\n\n- **Files:** `hooks/gate.py`",
        "- **Files:** `hooks\\\\gate.py(new)`",
    ],
)
def test_auto_accept_refuses_a_protected_file_in_disguise(feature: Path, files):
    root = feature.parents[2]
    (root / "hooks").mkdir()
    (root / "hooks" / "gate.py").write_text("x\n")
    (root / "src").mkdir()
    (root / "src" / "link.py").symlink_to("../hooks/gate.py")
    (root / "linked").symlink_to("hooks")
    ready(feature, design_text(files))
    refused(feature, "protected")


@pytest.mark.parametrize(
    "files",
    [
        "- **Files:** `src/a.py, hooks/gate.py`",
        "- **Files:** `hooks/gate.py:10`",
        "- **Files:** `hooks/gate.py::decide`",
        "- **Files:** `hooks/gate.py (new)`",
        "- **Files:** `hooks\\gate.py`",
        "- **Files:** `src/a.py`,",
        "- **Files:** `outside/a.py`",
        "- **Files:** `link/../a.py`",
        "- **Files:** `src/a.py`\n- `outside/a.py`",
        "- **Files:** `src/a.py`\n- `src/*.py`",
        "- **Files:** `src/a.py`\n- **New:** `src/b.py`",
        "<!--\n- **Files:** `src/b.py`\n-->\n- **Files:** `src/a.py`",
        "- **Files:** `src/a.py`\n- **Tests:** `t`\n\n<!-- `-->`\n\n"
        "### Batch 2\n\n- **Files:** `outside/a.py`\n- **Tests:** `t`\n\n<!-- x -->",
        "- **Files:** `src/a.py`\n- x\n  ```\n### Batch 2\n\n- **Files:** `outside/a.py`\n\n  ```",
        "- **Files:** `src/a.py`\n\n```\n### Batch 2\n\n- **Files:** `linked/a.py`",
        "- **Files:** `src/a.py`\n\n<!-->\n\n### Batch 2\n\n- **Files:** `linked/a.py`\n\n<!-- x -->",
    ],
)
def test_auto_accept_refuses_unclear_paths(feature: Path, files):
    root = feature.parents[2]
    (root / "outside").symlink_to(root.parent)
    ready(feature, design_text(files, review=""))
    (feature / "design.md").write_text(REVIEW + design_text(files, review=""))
    refused(feature, "files")


def test_lowering_or_filling_in_a_score_is_the_authors(feature: Path):
    repo = put(feature, scores=[1, 3, 1])
    down = ("retier", "--tier", "1", "--reason", "less", "--scores", "1,2,1")
    result = sdlc(*down, cwd=repo)
    assert result.returncode == 1
    assert "--lower" in result.stderr
    assert status.load(feature)["scores"] == [1, 3, 1]
    ok(*down, "--lower", cwd=repo)
    assert status.load(feature)["scores"] == [1, 2, 1]
    ok("retier", "--tier", "2", "--reason", "more", cwd=repo)
    fill = ("retier", "--tier", "2", "--reason", "known", "--scores", "1,2,1")
    assert sdlc(*fill, cwd=repo).returncode == 1
    ok(*fill, "--lower", cwd=repo)


def test_a_failed_acceptance_commit_puts_the_status_back(feature: Path, gh):
    repo = ready(feature)
    before = (feature / "status.yaml").read_text()
    lock = repo / ".git" / "index.lock"
    lock.write_text("")
    assert sdlc("accept", "design", "--auto", cwd=repo).returncode == 1
    assert (feature / "status.yaml").read_text() == before
    lock.unlink()
    ok("accept", "design", "--auto", cwd=repo)


def test_a_refused_commit_message_leaves_nothing_staged(feature: Path, tmp_path: Path):
    repo = ready(feature)
    before = (git(repo, "status", "--porcelain"), (feature / "status.yaml").read_text())
    hooks = tmp_path / "no-hooks"
    hooks.mkdir()
    (hooks / "commit-msg").write_text("#!/bin/sh\nexit 1\n")
    (hooks / "commit-msg").chmod(0o755)
    assert sdlc("accept", "design", "--auto", cwd=repo).returncode == 1
    assert (git(repo, "status", "--porcelain"), (feature / "status.yaml").read_text()) == before


def test_recording_a_three_needs_no_lower(feature: Path):
    repo = put(feature, scores=None)
    ok("retier", "--tier", "2", "--reason", "risky", "--scores", "3,2,3", cwd=repo)
    assert status.load(feature)["scores"] == [3, 2, 3]


@pytest.mark.parametrize(
    ("text", "pattern", "found"),
    [
        ("see db/x.sql.", "**/*.sql", True),
        ("sdlc/gate.py@10", "sdlc/gate.py", True),
        ("sdlc/./gate.py", "sdlc/gate.py", True),
        ("app/[id]/page.tsx", "app/[id]/**", True),
        ("the hooks are kept", "hooks/**", False),
        ("sdlc/gates.py", "sdlc/gate.py", False),
        ("sdlc/gatexpy", "sdlc/gate.py", False),
        ("sdlc/gate.pyi", "sdlc/gate.py", False),
        ("webhooks/x", "hooks/**", False),
        ("_hooks/x_", "hooks/**", True),
        ("git\\_hooks.py", "git_hooks.py", True),
        ("anything", "", False),
        ("process.env.FOO", ".env", False),
        ("`.env`", ".env", True),
        ("hooks/gate.py", "hooks/", True),
    ],
)
def test_mentions_finds_a_path_anywhere(text, pattern, found):
    from sdlc import autopilot

    assert autopilot.mentions(text, pattern) is found


@pytest.mark.parametrize(
    "path", ["_../x_", "src/x/\\.\\./gate.py", "src/x/../../hook/gate.py", "`../x.py`", "a\\..\\b.py"]
)
def test_auto_accept_refuses_an_upward_path_anywhere(feature: Path, path):
    ready(feature, design_text() + f"\nSee {path}\n")
    refused(feature, "`..` part")


def test_an_interrupt_after_the_commit_keeps_the_acceptance(feature: Path, monkeypatch):
    from sdlc import accept

    repo = ready(feature)
    commit = accept._commit

    def interrupted(*args):
        commit(*args)
        raise KeyboardInterrupt

    monkeypatch.setattr(accept, "_commit", interrupted)
    with pytest.raises(KeyboardInterrupt):
        accept.accept(repo, feature, "design", date="2026-11-23")
    assert status.load(feature)["stage"] == "build"
    assert git(repo, "status", "--porcelain") == ""


@pytest.mark.parametrize(
    "files",
    [
        "Edits b.py\n\n<!--\n- **Files:** `src/a.py`\n-->",
        "- **Files:** `src/a.py`\n- **Tests:** `t`\n\n<!-->\n\n[NEEDS DECISION] which?\n\n<!-- x -->",
        "Edits b.py\n\n    - **Files:** `src/a.py`",
    ],
)
def test_auto_accept_refuses_what_only_hidden_text_satisfies(feature: Path, files):
    ready(feature, REVIEW + design_text(files, review=""))
    refused(feature, "design.md" if "NEEDS" in files else "files")
