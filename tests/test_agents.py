import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
READ_ONLY = {"Read", "Grep", "Glob"}


def front(name: str) -> str:
    return (ROOT / "agents" / f"{name}.md").read_text().split("---")[1]


def test_only_the_reviewer_agent_exists():
    assert sorted(path.stem for path in (ROOT / "agents").glob("*.md")) == ["reviewer"]


def test_the_reviewer_is_named_after_its_file_and_described():
    assert re.search(r"^name: reviewer$", front("reviewer"), re.MULTILINE)
    assert re.search(r"^description: \S.{60,}", front("reviewer"), re.MULTILINE)


def test_the_reviewer_can_only_read():
    tools = re.search(r"^tools: (.+)$", front("reviewer"), re.MULTILINE).group(1)
    assert {tool.strip() for tool in tools.split(",")} <= READ_ONLY


def test_the_reviewer_inherits_the_model():
    assert re.search(r"^model: inherit$", front("reviewer"), re.MULTILINE)


def test_the_reviewer_returns_findings_in_the_form_the_skill_reads():
    text = (ROOT / "agents" / "reviewer.md").read_text()
    for part in ("FINDING", "severity: blocker | major | nit", "title:", "targets:", "why:",
                 "recommendation:", "END", "NO FINDINGS"):  # fmt: skip
        assert part in text


def test_the_design_skill_names_the_reviewer_as_a_plugin_agent():
    assert "sdlc:reviewer" in (ROOT / "skills" / "design" / "SKILL.md").read_text()
