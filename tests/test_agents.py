import re
from pathlib import Path

import pytest

from sdlc import grill

ROOT = Path(__file__).resolve().parent.parent
AGENTS = sorted(path.stem for path in (ROOT / "agents").glob("*.md"))
READ_ONLY = {"Read", "Grep", "Glob"}


def front(name: str) -> str:
    return (ROOT / "agents" / f"{name}.md").read_text().split("---")[1]


def test_every_reviewer_a_grill_names_is_an_agent():
    named = {name for reviewers in grill.REVIEWERS.values() for name in reviewers}
    assert named == set(AGENTS)


@pytest.mark.parametrize("agent", AGENTS)
def test_an_agent_is_named_after_its_file_and_described(agent):
    assert re.search(rf"^name: {agent}$", front(agent), re.MULTILINE)
    assert re.search(r"^description: \S.{60,}", front(agent), re.MULTILINE)


@pytest.mark.parametrize("agent", AGENTS)
def test_an_agent_can_only_read(agent):
    tools = re.search(r"^tools: (.+)$", front(agent), re.MULTILINE).group(1)
    assert {tool.strip() for tool in tools.split(",")} <= READ_ONLY


@pytest.mark.parametrize(
    ("agent", "model"),
    [("critic", "inherit"), ("zoom-out", "inherit"), ("readiness", "inherit"),
     ("naive-reader", "sonnet")],
)  # fmt: skip
def test_an_agent_names_its_default_model_by_alias(agent, model):
    assert re.search(rf"^model: {model}$", front(agent), re.MULTILINE)


@pytest.mark.parametrize("agent", AGENTS)
def test_an_agent_returns_findings_in_the_form_the_skill_records(agent):
    text = (ROOT / "agents" / f"{agent}.md").read_text()
    for part in ("FINDING", "severity: blocker | major | nit", "title:", "targets:", "why:",
                 "recommendation:", "END", "NO FINDINGS"):  # fmt: skip
        assert part in text


def test_the_grill_skill_names_every_reviewer_as_a_plugin_agent():
    text = (ROOT / "skills" / "grill" / "SKILL.md").read_text()
    for agent in AGENTS:
        assert f"sdlc:{agent}" in text
