import re
import shutil
from pathlib import Path

import pytest

from sdlc import cli, config

ROOT = Path(__file__).resolve().parent.parent


def test_the_settings_template_reads_as_the_defaults(tmp_path: Path):
    (tmp_path / ".claude").mkdir()
    shutil.copy(ROOT / "templates" / "sdlc.yaml", tmp_path / ".claude" / "sdlc.yaml")
    assert config.load(tmp_path) == config.DEFAULTS


def test_the_pr_template_has_the_three_headings():
    text = (ROOT / "templates" / "pull_request_template.md").read_text()
    for heading in ("## Testing", "## Risk", "## How to revert"):
        assert heading in text


def test_the_review_template_has_its_four_parts():
    text = (ROOT / "templates" / "REVIEW.md").read_text()
    for heading in ("## What failure looks like here", "## Evidence", "## Tags", "## Skip"):
        assert heading in text


SKILLS = sorted(path.parent.name for path in (ROOT / "skills").glob("*/SKILL.md"))


@pytest.mark.parametrize("skill", SKILLS)
def test_a_skill_has_a_name_and_a_description(skill):
    front = (ROOT / "skills" / skill / "SKILL.md").read_text().split("---")[1]
    assert f"name: {skill}" in front
    assert re.search(r"^description: \S.{40,}", front, re.MULTILINE)


@pytest.mark.parametrize("skill", SKILLS)
def test_a_skill_names_only_commands_that_exist(skill):
    known = set(cli.build_parser()._subparsers._group_actions[0].choices)
    text = (ROOT / "skills" / skill / "SKILL.md").read_text()
    used = set(re.findall(r"(?:^[ \t]*|`)sdlc ([a-z][a-z-]+)", text, re.MULTILINE))
    assert used, "the skill calls no sdlc command"
    assert used <= known, used - known


@pytest.mark.parametrize("skill", SKILLS)
def test_a_skill_points_only_at_templates_that_exist(skill):
    text = (ROOT / "skills" / skill / "SKILL.md").read_text()
    for name in re.findall(r"\$\{CLAUDE_PLUGIN_ROOT\}/templates/([\w.-]+)", text):
        assert (ROOT / "templates" / name).is_file(), name


def test_the_design_template_has_its_headings_and_no_review():
    text = (ROOT / "templates" / "design.md").read_text()
    headings = [line for line in text.splitlines() if line.startswith("## ")]
    assert headings == [
        "## Why and what", "## Design", "## Decisions", "## Behaviour", "## Plan", "## Risk and revert",
    ]  # fmt: skip
    assert "- **R1.**" in text
    for part in ("**Mark:** red-first", "**Files:**", "**Tests:**", "[NEEDS DECISION]"):
        assert part in text


def test_the_old_templates_are_gone():
    for name in ("intent.md", "spec.md", "plan.md"):
        assert not (ROOT / "templates" / name).exists(), name


def test_the_old_skills_are_gone():
    assert "design" in SKILLS
    assert "brainstorm" not in SKILLS
    assert "grill" not in SKILLS


def triage_text() -> str:
    return flat("skills", "triage", "SKILL.md")


def test_triage_can_file_an_issue_without_starting_it():
    text = triage_text()
    front = (ROOT / "skills" / "triage" / "SKILL.md").read_text().split("---")[1]
    assert "--file-only" in re.search(r"^argument-hint: .*$", front, re.MULTILINE).group(0)
    assert re.search(r"^description: .*file an issue without starting it", front, re.MULTILINE)
    for rule in [
        "**File it, don't start**",
        "sdlc issue search",
        "names it",
        "Create nothing unless the author says",
        "and stop. The skill runs no other command: no `git`, no `sdlc start`, no `sdlc pr`, no `sdlc labels`",
    ]:
        assert rule in text, rule
    assert text.index("sdlc issue search") < text.index("Show the draft")


def test_file_only_with_a_number_or_nothing():
    text = triage_text()
    assert "`--file-only` with a number: the issue already exists" in text
    assert "stops without starting it" in text
    assert "`--file-only` alone: ask what the idea is, then go on file-only" in text


def test_init_offers_the_ticket_check_without_overwriting():
    text = (ROOT / "skills" / "init" / "SKILL.md").read_text()
    assert "sdlc ci-workflow" in text
    assert ".github/workflows/sdlc-ticket.yml" in text
    assert "CI ticket check" in text
    # The exempt-branches question is asked when the CI check is chosen, whatever require_ticket is.
    assert re.search(r"question 6.{0,200}CI ticket check", text, re.IGNORECASE | re.DOTALL)
    # A refresh offers it when the file is missing.
    assert re.search(r"refresh.{0,300}sdlc-ticket\.yml.{0,40}missing", text, re.IGNORECASE | re.DOTALL)
    assert re.search(r"sdlc-ticket\.yml.{0,80}only if (that|the) file doesn't exist", text, re.DOTALL)


def flat(*parts: str) -> str:
    return " ".join((ROOT.joinpath(*parts)).read_text().split())


def test_the_design_skill_reads_the_architecture_and_asks_where_it_lands():
    text = flat("skills", "design", "SKILL.md")
    for rule in [
        "the document named by `architecture`",
        "**Where it lands**",
        "`The architecture: <path>`",
        "Only at tier 2 does the brief have the `The architecture:` line",
    ]:
        assert rule in text, rule
    brief = text[text.index("Review the design for issue") :]
    assert brief.index("The project's decisions:") < brief.index("The architecture: <path>")


def test_the_design_skill_goes_on_without_a_missing_architecture():
    text = flat("skills", "design", "SKILL.md")
    assert "isn't a readable file" in text
    assert re.search(r"isn't a readable file.{0,300}as if the setting were empty.{0,200}not a stop", text)


def test_the_design_template_asks_where_it_lands():
    text = flat("templates", "design.md")
    design = text[text.index("## Design") : text.index("## Decisions")]
    assert "architecture document" in design
    assert "where it lands" in design


def test_triage_reads_the_architecture_and_scores_a_new_component_as_new():
    text = triage_text()
    learn = text[text.index("## 3. Learn enough to judge") : text.index("## 4. Score the rubric")]
    assert "the document named by `architecture`" in learn
    assert "isn't a readable file" in learn
    score = text[text.index("## 4. Score the rubric") : text.index("## 5.")]
    assert re.search(r"adds a component, or a kind of call between components.{0,200}scores 3 for newness", score)


def test_init_asks_about_an_architecture_document_only_when_found():
    text = flat("skills", "init", "SKILL.md")
    assert re.search(r"8\. Only if you found .{0,40}architecture document", text)
    assert "question 8's answer to `architecture`" in text
    assert "A refresh doesn't ask question 8" in text
    assert "Don't ask about anything else" in text


def test_a_tier_raised_to_two_in_autopilot_owes_the_tier_two_design():
    text = flat("skills", "design", "SKILL.md")
    handover = text[text.index("## 5. Hand over") :]
    assert "A tier that rises to 2 owes what tier 2 holds" in handover
    assert "run the review again with the tier 2 brief, replacing the `## Review` section" in handover


def test_triage_applies_the_architecture_rule_only_to_a_readable_document():
    assert "When the settings name an architecture document that can be read, a ticket that adds" in triage_text()


def test_init_refresh_rewrites_the_ci_ticket_check_before_the_key():
    text = flat("skills", "init", "SKILL.md")
    assert re.search(r"A refresh doesn't ask question 8.{0,400}replaced with `sdlc ci-workflow`'s output", text)
