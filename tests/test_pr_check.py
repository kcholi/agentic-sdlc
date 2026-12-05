"""`sdlc pr-check`: a PR's branch names an open, tiered issue, and the PR closes it (#14)."""

from pathlib import Path

import pytest

from sdlc import cli, config, prcheck, tracker

BRANCH_LINE = "branch `fix-wheels` doesn't start with a ticket id"
MISSING_LINE = "issue #34 doesn't exist"
CLOSED_LINE = "issue #34 is closed"
TIER_LINE = "issue #34 has no tier label (tier:0, tier:1 or tier:2)"
CLOSES_LINE = "the PR's description doesn't close #34"


def cfg(**over):
    out = config.load(Path("/nonexistent"))
    out.update(over)
    return out


def issue(state="OPEN", labels=("tier:2",)) -> tracker.Issue:
    return tracker.Issue(id="34", title="Build mode", body="", state=state, labels=list(labels))


def run(repo: Path, monkeypatch, branch: str, body: str | None) -> int:
    monkeypatch.chdir(repo)
    args = ["pr-check", "--branch", branch]
    path = repo.parent / "pr-body.md"
    if body is not None:
        path.write_text(body)
    args += ["--body-file", str(path)]
    return cli.main(args)


def test_a_branch_with_no_ticket_fails_without_asking_the_tracker(gh, repo, monkeypatch, capsys):
    assert run(repo, monkeypatch, "fix-wheels", "Closes #34") == 1
    err = capsys.readouterr().err
    assert BRANCH_LINE in err
    assert "ticket_pattern `\\d+`" in err
    assert len([line for line in err.splitlines() if line.startswith("  - ")]) == 1
    assert gh() == []


def test_an_exempt_branch_passes_without_asking_the_tracker(gh, repo, monkeypatch, capsys):
    (repo / ".claude").mkdir()
    (repo / ".claude" / "sdlc.yaml").write_text("exempt_branches: [sdlc-init, dependabot/**]\n")
    assert run(repo, monkeypatch, "dependabot/pip/x", "") == 0
    assert "branch `dependabot/pip/x` is exempt from the ticket check" in capsys.readouterr().out
    assert gh() == []


def test_a_missing_issue_fails_and_the_description_is_still_checked(gh, repo, monkeypatch, capsys):
    monkeypatch.setenv("FAKE_GH_ISSUE_MISSING", "1")
    assert run(repo, monkeypatch, "34-build-mode", "No closing line.") == 1
    err = capsys.readouterr().err
    assert MISSING_LINE in err
    assert CLOSES_LINE in err
    assert CLOSED_LINE not in err
    assert "tier label" not in err


def test_a_closed_issue_fails():
    found = prcheck.problems(cfg(), "34-build-mode", "Closes #34", issue(state="CLOSED"), "34")
    assert len(found) == 1 and found[0].startswith(CLOSED_LINE)


def test_an_issue_with_no_tier_label_fails():
    found = prcheck.problems(cfg(), "34-build-mode", "Closes #34", issue(labels=["stage:build", "bug", "tier:9"]), "34")
    assert len(found) == 1 and found[0].startswith(TIER_LINE)
    assert prcheck.problems(cfg(), "34-build-mode", "Closes #34", issue(labels=["bug", "tier:0"]), "34") == []


@pytest.mark.parametrize(
    "body, closes",
    [
        ("Closes #14", True),
        ("fixes #14", True),
        ("Resolved: #14", True),
        ("This work closes #14.", True),
        ("Closes #140", False),
        ("Closes #1", False),
        ("#14", False),
        ("Closes 14", False),
        ("Encloses #14", False),
        ("Closes owner/repo#14", False),
    ],
)
def test_which_descriptions_close_the_ticket(body, closes):
    assert prcheck.closes(body, "14") is closes


def test_every_problem_is_reported_in_order(gh, repo, monkeypatch, capsys):
    monkeypatch.setenv("FAKE_GH_ISSUE_STATE", "CLOSED")
    monkeypatch.setenv("FAKE_GH_ISSUE_LABELS", '["bug"]')
    assert run(repo, monkeypatch, "34-build-mode", "") == 1
    lines = [line for line in capsys.readouterr().err.splitlines() if line.startswith("  - ")]
    assert len(lines) == 3
    assert CLOSED_LINE in lines[0]
    assert TIER_LINE in lines[1]
    assert CLOSES_LINE in lines[2]


def test_a_pr_that_meets_all_four_passes(gh, repo, monkeypatch, capsys):
    monkeypatch.setenv("FAKE_GH_ISSUE_LABELS", '["tier:2", "stage:build"]')
    assert run(repo, monkeypatch, "34-build-mode", "Closes #34\n\nMore text.") == 0
    out = capsys.readouterr().out
    assert "sdlc: PR check passed: #34 is open, has tier:2, and this PR closes it." in out


def test_a_gh_failure_is_not_reported_as_a_missing_issue(gh, repo, monkeypatch, capsys):
    monkeypatch.setenv("FAKE_GH_FAIL", "1")
    assert run(repo, monkeypatch, "34-build-mode", "Closes #34") == 1
    err = capsys.readouterr().err
    assert "could not read issue #34" in err
    assert "doesn't exist" not in err


def test_an_empty_or_missing_body_file(gh, repo, monkeypatch, capsys):
    monkeypatch.setenv("FAKE_GH_ISSUE_LABELS", '["tier:1"]')
    assert run(repo, monkeypatch, "34-build-mode", "") == 1
    lines = [line for line in capsys.readouterr().err.splitlines() if line.startswith("  - ")]
    assert len(lines) == 1 and CLOSES_LINE in lines[0]
    missing = repo.parent / "pr-body.md"
    missing.unlink()
    assert run(repo, monkeypatch, "34-build-mode", None) == 1
    err = capsys.readouterr().err
    assert str(missing) in err
    assert "Traceback" not in err


# Batch 2: the workflow a project adds, init's offer, and this repo's own CI.

ROOT = Path(__file__).resolve().parent.parent


def workflow(capsys) -> str:
    assert cli.main(["ci-workflow"]) == 0
    return capsys.readouterr().out


def test_the_workflow_pins_the_plugins_repository_and_version(capsys):
    import json

    manifest = json.loads((ROOT / ".claude-plugin" / "plugin.json").read_text())
    text = workflow(capsys)
    assert "repository: kcholi/agentic-sdlc\n" in text
    assert f"ref: v{manifest['version']}\n" in text
    assert "{repository}" not in text and "{rev}" not in text
    assert "types: [opened, edited, reopened, synchronize]" in text
    for permission in ("contents: read", "issues: read", "pull-requests: read"):
        assert permission in text
    assert "write" not in text
    assert "path: .sdlc/plugin" in text
    assert "token:" not in text and "SDLC_PLUGIN_TOKEN" not in text


def test_the_workflow_passes_the_pr_only_through_env(capsys):
    text = workflow(capsys)
    for line in (
        "GH_TOKEN: ${{ github.token }}",
        "HEAD_REF: ${{ github.head_ref }}",
        "PR_BODY: ${{ github.event.pull_request.body }}",
    ):
        assert line in text
    run = text[text.index("run: |") :]
    assert "${{" not in run
    assert 'printf \'%s\' "$PR_BODY" > "$RUNNER_TEMP/pr-body.md"' in run
    assert 'python3 .sdlc/plugin/bin/sdlc pr-check --branch "$HEAD_REF" --body-file "$RUNNER_TEMP/pr-body.md"' in run


def test_this_repos_ci_runs_the_ticket_check():
    text = (ROOT / ".github" / "workflows" / "ci.yml").read_text()
    assert "permissions:" in text
    for permission in ("contents: read", "issues: read", "pull-requests: read"):
        assert permission in text
    step = text[text.index("name: Ticket") :]
    assert "if: github.event_name == 'pull_request'" in step
    assert "GH_TOKEN: ${{ github.token }}" in step
    assert "HEAD_REF: ${{ github.head_ref }}" in step
    assert "PR_BODY: ${{ github.event.pull_request.body }}" in step
    assert 'python3 bin/sdlc pr-check --branch "$HEAD_REF" --body-file' in step


# Code review fixes.


@pytest.mark.parametrize(
    "body",
    [
        "Add `Closes #14` to it",
        "``Closes #14``",
        "<!-- Closes #14 -->",
        "```\nCloses #14\n```",
        "~~~md\nfixes #14\n~~~",
        "Closes\n#14",
    ],
)
def test_a_closing_line_in_code_a_comment_or_across_lines_does_not_count(body):
    assert prcheck.closes(body, "14") is False


def test_a_closing_line_beside_code_still_counts():
    assert prcheck.closes("Run `sdlc pr-check`.\n\nCloses #14\n<!-- note -->", "14") is True


def test_an_exempt_branch_passes_without_reading_the_body(gh, repo, monkeypatch, capsys):
    (repo / ".claude").mkdir()
    (repo / ".claude" / "sdlc.yaml").write_text("exempt_branches: [sdlc-init]\n")
    assert run(repo, monkeypatch, "sdlc-init", None) == 0
    assert gh() == []


def test_a_ticket_with_leading_zeros_is_checked_as_the_issue_s_number():
    found = prcheck.problems(cfg(), "034-build-mode", "Closes #34", issue(), "034")
    assert found == []


def test_a_stray_backtick_does_not_hide_a_later_closing_line():
    assert prcheck.closes("Don't type ` here.\n\nCloses #14 and ` there.", "14") is True


@pytest.mark.parametrize(
    "body, closes",
    [
        ("```sdlc pr-check``` runs it.\n\nCloses #14\n\n```\ncode\n```", True),
        ("````md\n```\nCloses #14\n```\n````", False),
        ("```\nx\n```py\nCloses #14\n```", False),
        ("Notes\n\n```\nCloses #14\n", False),
        ("<!-- template\nCloses #14", False),
    ],
)
def test_fences_and_comments_are_read_as_commonmark_does(body, closes):
    assert prcheck.closes(body, "14") is closes


def test_a_branch_with_leading_zeros_passes_through_the_tracker(gh, repo, monkeypatch, capsys):
    monkeypatch.setenv("FAKE_GH_ISSUE_LABELS", '["tier:1"]')
    assert run(repo, monkeypatch, "034-build-mode", "Closes #34") == 0
    assert "#34 is open" in capsys.readouterr().out
    assert gh()[0][:3] == ["issue", "view", "034"]


def test_an_unmatched_backtick_before_the_keyword_does_not_hide_it():
    assert prcheck.closes("a `Closes #14", "14") is True


@pytest.mark.parametrize(
    "body",
    [
        "Text <!-- a\nCloses #14 -->\nmore",
        "Run `sdlc\nCloses #14` now",
        "Intro\n\n    Closes #14",
        "> ```\n> Closes #14\n> ```",
        "> Run `x\nCloses #14` now",
        "- a\n\n  ```\n  Closes #14\n  ```",
        "- Uses `x\nCloses #14` here",
        "Intro `x\n2. Closes #14` y",
        "> <!--\n> note\n\nCloses #14",
    ],
)
def test_a_closing_line_in_each_hidden_form_does_not_count(body):
    assert prcheck.closes(body, "14") is False


# #86 R15
def test_pr_check_runs_under_settings_for_a_newer_sdlc(gh, repo, monkeypatch, capsys):
    (repo / ".claude").mkdir()
    (repo / ".claude" / "sdlc.yaml").write_text("sdlc_version: 99.0.0\nreview_depth: deep\n")
    monkeypatch.setenv("FAKE_GH_ISSUE_LABELS", '["tier:2", "stage:build"]')
    assert run(repo, monkeypatch, "34-build-mode", "Closes #34") == 0
    assert "sdlc: PR check passed" in capsys.readouterr().out
    assert run(repo, monkeypatch, "34-build-mode", "No closing line.") == 1
    assert CLOSES_LINE in capsys.readouterr().err
