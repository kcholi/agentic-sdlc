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


def test_the_reviewer_checks_the_design_against_the_architecture():
    text = " ".join((ROOT / "agents" / "reviewer.md").read_text().split())
    given = text[text.index("## What you are given") : text.index("## Four questions")]
    assert "`The architecture:`" in given
    one = text[text.index("1. **Does it match the code?**") : text.index("2. **How does it fail?**")]
    for part in ("`The architecture:` line", "named as new", "follow the document's rules", "extend the component"):
        assert part in one, part
    four = text[text.index("4. **Is anything over-built?**") :]
    assert "unless it encapsulates a volatility the architecture document names" in four


def test_the_reviewer_makes_no_architecture_check_without_the_line():
    text = " ".join((ROOT / "agents" / "reviewer.md").read_text().split())
    assert "Without that line, make no architecture check" in text
    assert "with a `The architecture:` line in the brief: unless it encapsulates" in text
