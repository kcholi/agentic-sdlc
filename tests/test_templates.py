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
