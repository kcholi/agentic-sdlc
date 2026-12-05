import subprocess
import sys
from pathlib import Path

import pytest

from sdlc import commits, config
from tests.conftest import clean_env, git

ROOT = Path(__file__).resolve().parent.parent
SDLC = ROOT / "bin" / "sdlc"


def cfg(**over):
    out = config.load("/nonexistent")
    out.update(over)
    return out


def sdlc(*args: str, cwd: Path, stdin: str = "", env: dict[str, str] | None = None):
    """Run sdlc. Inherited `PRE_COMMIT_*` variables are dropped, so a test run from a pre-push hook
    doesn't judge the push that ran it; `env` adds the test's own."""
    clean = clean_env()
    return subprocess.run([sys.executable, str(SDLC), *args], cwd=cwd, input=stdin, capture_output=True,
                          text=True, env={**clean, **(env or {})})  # fmt: skip


@pytest.mark.parametrize(
    "kind",
    ["feat", "fix", "docs", "style", "refactor", "perf", "test", "build", "ci", "chore", "revert"],
)
def test_each_conventional_type_is_accepted(kind):
    assert commits.check(f"{kind}: do a thing\n\nRefs: #34\n", "34", [], cfg()) == []


@pytest.mark.parametrize(
    "header",
    ["feat(engine): axles stop inside a wheel's hole", "fix(gate)!: block earlier", "feat!: new"],
)
def test_scope_and_breaking_mark_are_accepted(header):
    assert commits.check(f"{header}\n\nRefs: #34\n", "34", [], cfg()) == []


@pytest.mark.parametrize(
    "header",
    [
        "update stuff",
        "Feat: capital type",
        "feature: not a type",
        "feat:no space",
        "feat: ",
        "feat(): empty scope",
    ],
)
def test_a_header_outside_the_conventional_form_is_a_problem(header):
    problems = commits.check(f"{header}\n\nRefs: #34\n", "34", [], cfg())
    assert any("conventional" in problem for problem in problems)


def test_a_missing_ticket_is_a_problem_on_a_ticket_branch():
    problems = commits.check("feat: a thing\n", "34", [], cfg())
    assert any("Refs: #34" in problem for problem in problems)


def test_the_wrong_ticket_is_a_problem():
    problems = commits.check("feat: a thing\n\nRefs: #35\n", "34", [], cfg())
    assert any("#34" in problem for problem in problems)


def test_several_tickets_may_be_named_if_the_branchs_is_among_them():
    assert commits.check("feat: a thing\n\nRefs: #12, #34\n", "34", [], cfg()) == []


def test_a_branch_with_no_ticket_needs_only_the_form():
    assert commits.check("feat: a thing\n", None, [], cfg()) == []
    assert commits.check("a thing\n", None, [], cfg()) != []


def test_a_jira_style_ticket_has_no_hash():
    assert commits.check("feat: a thing\n\nRefs: PROJ-123\n", "PROJ-123", [], cfg()) == []
    problems = commits.check("feat: a thing\n", "PROJ-123", [], cfg())
    assert any("Refs: PROJ-123" in problem for problem in problems)


BREAKING = dict(breaking_paths=["packages/**/schemas/**"])
SCHEMA = ["packages/engine/src/schemas/part.py"]


def test_a_breaking_path_needs_the_breaking_mark():
    problems = commits.check("feat: widen RailLength\n\nRefs: #34\n", "34", SCHEMA, cfg(**BREAKING))
    assert any("breaking" in problem for problem in problems)


@pytest.mark.parametrize(
    "message",
    [
        "feat!: widen RailLength\n\nRefs: #34\n",
        "feat: widen RailLength\n\nBREAKING CHANGE: RailLength goes to 32\nRefs: #34\n",
    ],
)
def test_either_breaking_mark_satisfies_a_breaking_path(message):
    assert commits.check(message, "34", SCHEMA, cfg(**BREAKING)) == []


def test_another_path_needs_no_breaking_mark():
    message = "feat: a thing\n\nRefs: #34\n"
    assert commits.check(message, "34", ["src/a.py"], cfg(**BREAKING)) == []


@pytest.mark.parametrize(
    "message",
    [
        "Merge branch 'main' into 34-build-mode\n",
        "Merge pull request #9 from x/y\n",
        'Revert "feat: a thing"\n\nThis reverts commit abc.\n',
    ],
)
def test_merges_and_git_reverts_are_not_checked(message):
    assert commits.check(message, "34", [], cfg()) == []


def test_git_comment_lines_are_ignored():
    message = "feat: a thing\n\nRefs: #34\n# Please enter the commit message\n# On branch x\n"
    assert commits.check(message, "34", [], cfg()) == []


def test_the_footer_is_added_once():
    once = commits.add_refs("feat: a thing\n", "34")
    assert once == "feat: a thing\n\nRefs: #34\n"
    assert commits.add_refs(once, "34") == once


def test_the_footer_joins_existing_footers():
    message = "feat: a thing\n\nBody text.\n\nCo-authored-by: A <a@example.invalid>\n"
    assert commits.add_refs(message, "34") == (
        "feat: a thing\n\nBody text.\n\nCo-authored-by: A <a@example.invalid>\nRefs: #34\n"
    )


def test_the_footer_goes_before_gits_comments():
    message = "feat: a thing\n\n# Please enter the commit message\n"
    assert commits.add_refs(message, "34") == ("feat: a thing\n\nRefs: #34\n\n# Please enter the commit message\n")


def test_an_empty_message_gets_no_footer():
    message = "\n# Please enter the commit message\n"
    assert commits.add_refs(message, "34") == message


def test_another_tickets_footer_is_left_for_the_check_to_report():
    message = "feat: a thing\n\nRefs: #35\n"
    assert commits.add_refs(message, "34") == message


def test_no_ticket_means_no_footer():
    assert commits.add_refs("feat: a thing\n", None) == "feat: a thing\n"


@pytest.mark.parametrize(
    ("message", "working"),
    [
        ("test: red tests for batch 2\n\nWorking: red\nRefs: #34\n", True),
        ("fixup! feat: a thing\n", True),
        ("squash! feat: a thing\n", True),
        ("wip: half way\n", True),
        ("WIP half way\n", True),
        ("feat: a thing\n\nRefs: #34\n", False),
        ("docs: what working means\n\nRefs: #34\n", False),
    ],
)
def test_working_commits_are_told_apart(message, working):
    assert commits.is_working(message) is working


def test_a_working_commit_passes_the_message_check():
    message = "test: red tests for batch 2\n\nWorking: red\nRefs: #34\n"
    assert commits.check(message, "34", [], cfg()) == []


# The commands, as git's hooks run them.


def test_commit_msg_adds_the_footer_and_passes(feature: Path):
    repo = feature.parents[2]
    file = repo / ".git" / "COMMIT_EDITMSG"
    file.write_text("feat: a thing\n")
    result = sdlc("commit-msg", str(file), cwd=repo)
    assert result.returncode == 0, result.stderr
    assert file.read_text() == "feat: a thing\n\nRefs: #34\n"


def test_commit_msg_finds_the_ticket_when_a_tag_shares_the_branchs_name(feature: Path):
    repo = feature.parents[2]
    git(repo, "tag", "34-build-mode")
    file = repo / ".git" / "COMMIT_EDITMSG"
    file.write_text("feat: a thing\n")
    result = sdlc("commit-msg", str(file), cwd=repo)
    assert result.returncode == 0, result.stderr
    assert file.read_text() == "feat: a thing\n\nRefs: #34\n"


def test_commit_msg_rejects_a_bad_header_and_says_why(feature: Path):
    repo = feature.parents[2]
    file = repo / ".git" / "COMMIT_EDITMSG"
    file.write_text("did a thing\n")
    result = sdlc("commit-msg", str(file), cwd=repo)
    assert result.returncode == 1
    assert "conventional" in result.stderr
    assert "feat(scope): subject" in result.stderr


def test_commit_msg_checks_staged_paths_for_the_breaking_mark(feature: Path):
    repo = feature.parents[2]
    (repo / ".claude").mkdir()
    (repo / ".claude" / "sdlc.yaml").write_text('breaking_paths: ["schemas/**"]\n')
    (repo / "schemas").mkdir()
    (repo / "schemas" / "part.py").write_text("x = 1\n")
    git(repo, "add", "schemas")
    file = repo / ".git" / "COMMIT_EDITMSG"
    file.write_text("feat: widen\n")
    assert sdlc("commit-msg", str(file), cwd=repo).returncode == 1
    file.write_text("feat!: widen\n")
    assert sdlc("commit-msg", str(file), cwd=repo).returncode == 0


def test_commit_msg_off_a_ticket_branch_checks_only_the_form(repo: Path):
    file = repo / ".git" / "COMMIT_EDITMSG"
    file.write_text("feat: a thing\n")
    assert sdlc("commit-msg", str(file), cwd=repo).returncode == 0
    assert file.read_text() == "feat: a thing\n"


def commit(repo: Path, message: str, name: str = "a.txt") -> str:
    path = repo / name
    path.write_text((path.read_text() if path.exists() else "") + message)
    git(repo, "add", name)
    git(repo, "commit", "-q", "-m", message)
    return git(repo, "rev-parse", "HEAD")


def test_commit_check_passes_a_clean_range(feature: Path):
    repo = feature.parents[2]
    commit(repo, "feat: a thing\n\nRefs: #34")
    commit(repo, "docs: explain it\n\nRefs: #34")
    result = sdlc("commit-check", "--range", "main..HEAD", cwd=repo)
    assert result.returncode == 0, result.stderr


def test_commit_check_finds_the_ticket_when_a_tag_shares_the_branchs_name(feature: Path):
    repo = feature.parents[2]
    git(repo, "tag", "34-build-mode")
    bad = commit(repo, "feat: a thing\n\nRefs: #35")
    result = sdlc("commit-check", "--range", "main..HEAD", cwd=repo)
    assert result.returncode == 1
    assert bad[:7] in result.stderr


def test_commit_check_names_each_bad_commit(feature: Path):
    repo = feature.parents[2]
    commit(repo, "feat: a thing\n\nRefs: #34")
    bad = commit(repo, "did another thing")
    working = commit(repo, "test: red\n\nWorking: red\nRefs: #34")
    result = sdlc("commit-check", "--range", "main..HEAD", cwd=repo)
    assert result.returncode == 1
    assert bad[:7] in result.stderr
    assert working[:7] in result.stderr
    assert "working commit" in result.stderr


def test_commit_check_allows_working_commits_when_asked(feature: Path):
    repo = feature.parents[2]
    commit(repo, "test: red\n\nWorking: red\nRefs: #34")
    args = ["commit-check", "--range", "main..HEAD", "--allow-working"]
    assert sdlc(*args, cwd=repo).returncode == 0


def test_commit_check_takes_the_ticket_from_a_named_branch(feature: Path):
    repo = feature.parents[2]
    commit(repo, "feat: a thing\n\nRefs: #34")
    git(repo, "switch", "-q", "--detach")
    args = ["commit-check", "--range", "main..HEAD", "--branch", "34-build-mode"]
    assert sdlc(*args, cwd=repo).returncode == 0
    args[-1] = "35-other"
    assert sdlc(*args, cwd=repo).returncode == 1


ZERO = "0" * 40


def test_pre_push_rejects_a_working_commit(feature: Path):
    repo = feature.parents[2]
    commit(repo, "feat: a thing\n\nRefs: #34")
    head = commit(repo, "test: red\n\nWorking: red\nRefs: #34")
    line = f"refs/heads/34-build-mode {head} refs/heads/34-build-mode {ZERO}\n"
    result = sdlc("pre-push", cwd=repo, stdin=line)
    assert result.returncode == 1
    assert "working commit" in result.stderr
    assert "sdlc tidy" in result.stderr


def test_pre_push_passes_tidy_commits(feature: Path):
    repo = feature.parents[2]
    head = commit(repo, "feat: a thing\n\nRefs: #34")
    line = f"refs/heads/34-build-mode {head} refs/heads/34-build-mode {ZERO}\n"
    assert sdlc("pre-push", cwd=repo, stdin=line).returncode == 0


def test_pre_push_checks_only_what_the_remote_lacks(feature: Path):
    repo = feature.parents[2]
    old = commit(repo, "an old bad message that was pushed long ago")
    head = commit(repo, "feat: a thing\n\nRefs: #34")
    line = f"refs/heads/34-build-mode {head} refs/heads/34-build-mode {old}\n"
    assert sdlc("pre-push", cwd=repo, stdin=line).returncode == 0


def test_pre_push_ignores_a_branch_deletion_and_tags(feature: Path):
    repo = feature.parents[2]
    head = commit(repo, "not conventional")
    lines = f"(delete) {ZERO} refs/heads/34-build-mode {head}\nrefs/tags/v1 {head} refs/tags/v1 {ZERO}\n"
    assert sdlc("pre-push", cwd=repo, stdin=lines).returncode == 0


def settings(repo: Path, text: str) -> None:
    (repo / ".claude").mkdir(exist_ok=True)
    (repo / ".claude" / "sdlc.yaml").write_text(text)


def branch_with_commit(repo: Path, name: str, message: str = "feat: a thing") -> str:
    """A new branch off main with one commit, and its sha. A numbered branch's commit names it."""
    git(repo, "switch", "-q", "-c", name)
    return commit(repo, message)


def push_line(local: str, sha: str, remote: str, remote_sha: str = ZERO) -> str:
    return f"{local} {sha} {remote} {remote_sha}\n"


def test_pre_push_refuses_a_branch_with_no_ticket(repo: Path):
    settings(repo, "require_ticket: true\n")
    head = branch_with_commit(repo, "fix-wheels")
    result = sdlc(
        "pre-push",
        cwd=repo,
        stdin=push_line("refs/heads/fix-wheels", head, "refs/heads/fix-wheels"),
    )
    assert result.returncode == 1
    assert "fix-wheels" in result.stderr
    assert "/sdlc:triage" in result.stderr
    assert "conventional" not in result.stderr


def test_pre_push_judges_the_remote_name(repo: Path):
    settings(repo, "require_ticket: true\n")
    plain = branch_with_commit(repo, "fix-wheels", "feat: a thing\n\nRefs: #11")
    git(repo, "switch", "-q", "main")
    numbered = branch_with_commit(repo, "11-foo", "feat: a thing\n\nRefs: #11")
    to_numbered = push_line("refs/heads/fix-wheels", plain, "refs/heads/11-foo")
    assert sdlc("pre-push", cwd=repo, stdin=to_numbered).returncode == 0
    to_plain = push_line("refs/heads/11-foo", numbered, "refs/heads/fix-wheels")
    result = sdlc("pre-push", cwd=repo, stdin=to_plain)
    assert result.returncode == 1
    assert "fix-wheels" in result.stderr
    assert "/sdlc:triage" in result.stderr


def test_pre_push_checks_footers_against_the_remote_ticket_when_the_local_name_has_none(
    repo: Path,
):
    settings(repo, "require_ticket: true\n")
    head = branch_with_commit(repo, "fix-wheels")
    line = push_line("refs/heads/fix-wheels", head, "refs/heads/11-foo")
    result = sdlc("pre-push", cwd=repo, stdin=line)
    assert result.returncode == 1
    assert "Refs: #11" in result.stderr


def test_pre_push_refuses_a_branch_pushed_under_another_ticket(repo: Path):
    settings(repo, "require_ticket: true\n")
    head = branch_with_commit(repo, "11-x", "feat: a thing\n\nRefs: #11")
    result = sdlc("pre-push", cwd=repo, stdin=push_line("refs/heads/11-x", head, "refs/heads/12-y"))
    assert result.returncode == 1
    assert "11-x" in result.stderr
    assert "12-y" in result.stderr
    assert "#11" in result.stderr
    assert "#12" in result.stderr


def test_pre_push_with_the_setting_off_judges_footers_by_the_local_name(repo: Path):
    head = branch_with_commit(repo, "11-x", "feat: a thing\n\nRefs: #11")
    renamed = push_line("refs/heads/11-x", head, "refs/heads/12-y")
    assert sdlc("pre-push", cwd=repo, stdin=renamed).returncode == 0
    git(repo, "switch", "-q", "main")
    plain = branch_with_commit(repo, "fix-wheels")
    numbered = push_line("refs/heads/fix-wheels", plain, "refs/heads/11-foo")
    assert sdlc("pre-push", cwd=repo, stdin=numbered).returncode == 0


def test_pre_push_refuses_a_remote_branch_named_head(repo: Path):
    settings(repo, "require_ticket: true\n")
    head = branch_with_commit(repo, "11-x", "feat: a thing\n\nRefs: #11")
    result = sdlc("pre-push", cwd=repo, stdin=push_line("refs/heads/11-x", head, "refs/heads/HEAD"))
    assert result.returncode == 1
    assert "/sdlc:triage" in result.stderr


@pytest.mark.parametrize("local", ["sha", "HEAD"])
def test_pre_push_judges_a_sha_pushed_to_a_branch(repo: Path, local):
    settings(repo, "require_ticket: true\n")
    head = branch_with_commit(repo, "11-x", "feat: a thing\n\nRefs: #11")
    name = head if local == "sha" else local
    refused = sdlc("pre-push", cwd=repo, stdin=push_line(name, head, "refs/heads/fix-wheels"))
    assert refused.returncode == 1
    assert "fix-wheels" in refused.stderr
    assert "/sdlc:triage" in refused.stderr
    allowed = sdlc("pre-push", cwd=repo, stdin=push_line(name, head, "refs/heads/11-x"))
    assert allowed.returncode == 0


def test_pre_push_does_not_judge_tags_or_other_refs_or_deletions(repo: Path):
    settings(repo, "require_ticket: true\n")
    head = branch_with_commit(repo, "11-x", "feat: a thing\n\nRefs: #11")
    lines = [
        push_line("refs/tags/v1", head, "refs/tags/v1"),
        push_line("refs/heads/11-x", head, "refs/for/main"),
        f"(delete) {ZERO} refs/heads/fix-wheels {head}\n",
    ]
    for line in lines:
        assert sdlc("pre-push", cwd=repo, stdin=line).returncode == 0, line


def test_pre_push_passes_an_exempt_branch(repo: Path):
    settings(repo, "require_ticket: true\nexempt_branches: [main]\n")
    head = commit(repo, "feat: a thing")
    line = push_line("refs/heads/main", head, "refs/heads/main")
    assert sdlc("pre-push", cwd=repo, stdin=line).returncode == 0


def test_pre_push_judges_main_like_any_branch(repo: Path):
    settings(repo, "require_ticket: true\n")
    head = commit(repo, "feat: a thing")
    result = sdlc("pre-push", cwd=repo, stdin=push_line("refs/heads/main", head, "refs/heads/main"))
    assert result.returncode == 1
    assert "main" in result.stderr
    assert "/sdlc:triage" in result.stderr


def test_pre_push_with_the_setting_off_does_not_check_names(repo: Path):
    head = branch_with_commit(repo, "fix-wheels")
    line = push_line("refs/heads/fix-wheels", head, "refs/heads/fix-wheels")
    assert sdlc("pre-push", cwd=repo, stdin=line).returncode == 0


def test_pre_push_stops_on_a_bad_require_ticket(repo: Path):
    settings(repo, "require_ticket: maybe\n")
    head = branch_with_commit(repo, "fix-wheels")
    line = push_line("refs/heads/fix-wheels", head, "refs/heads/fix-wheels")
    result = sdlc("pre-push", cwd=repo, stdin=line)
    assert result.returncode == 1
    assert "require_ticket" in result.stderr


def remote(repo: Path, name: str, sha: str) -> None:
    """A remote-tracking ref, as a fetch would leave it."""
    git(repo, "update-ref", f"refs/remotes/origin/{name}", sha)


def caught_up(repo: Path, how: str, fetched: bool = True) -> tuple[str, str]:
    """Branch 34-x pushed at its first commit, then main gains a commit for #12 and 34-x
    takes it in by `rebase` or `merge`. Returns the old remote tip and main's commit."""
    old = branch_with_commit(repo, "34-x", "feat: a thing\n\nRefs: #34")
    git(repo, "switch", "-q", "main")
    m = commit(repo, "feat: other\n\nRefs: #12", "m.txt")
    if fetched:
        remote(repo, "main", m)
    git(repo, "switch", "-q", "34-x")
    if how == "rebase":
        git(repo, "rebase", "-q", "main")
    else:
        git(repo, "merge", "-q", "--no-edit", "main")
    return old, m


def push_34(repo: Path, old: str):
    head = git(repo, "rev-parse", "HEAD")
    return sdlc("pre-push", cwd=repo, stdin=push_line("refs/heads/34-x", head, "refs/heads/34-x", old))


def test_pre_push_after_a_rebase_onto_main_passes(repo: Path):
    old, _ = caught_up(repo, "rebase")
    assert push_34(repo, old).returncode == 0


def test_pre_push_after_merging_main_passes(repo: Path):
    old, _ = caught_up(repo, "merge")
    assert push_34(repo, old).returncode == 0


def test_pre_push_after_a_rebase_onto_an_unfetched_local_main_passes(repo: Path):
    old, _ = caught_up(repo, "rebase", fetched=False)
    assert push_34(repo, old).returncode == 0


def test_pre_push_leaves_out_a_commit_only_a_remote_branch_has(repo: Path):
    old = branch_with_commit(repo, "34-x", "feat: a thing\n\nRefs: #34")
    git(repo, "switch", "-q", "-c", "12-y", "main")
    o = commit(repo, "feat: other\n\nRefs: #12", "o.txt")
    remote(repo, "12-y", o)
    git(repo, "switch", "-q", "34-x")
    git(repo, "merge", "-q", "--no-edit", "12-y")
    git(repo, "branch", "-q", "-D", "12-y")
    assert push_34(repo, old).returncode == 0


def test_pre_push_after_a_rebase_still_refuses_an_own_bad_commit(repo: Path):
    old, m = caught_up(repo, "rebase")
    commit(repo, "not conventional\n\nRefs: #34")
    result = push_34(repo, old)
    assert result.returncode == 1
    assert "not conventional" in result.stderr
    assert m[:7] not in result.stderr


def test_pre_push_after_a_merge_still_refuses_an_own_wrong_ticket_commit(repo: Path):
    old, m = caught_up(repo, "merge")
    w = commit(repo, "feat: misfiled\n\nRefs: #12")
    result = push_34(repo, old)
    assert result.returncode == 1
    assert w[:7] in result.stderr
    assert m[:7] not in result.stderr
    assert "git fetch" in result.stderr.strip().splitlines()[-1]


def test_pre_push_judges_own_commits_when_the_old_tip_is_unknown(repo: Path):
    branch_with_commit(repo, "34-x", "not conventional\n\nRefs: #34")
    result = push_34(repo, "1234567890" * 4)
    assert result.returncode == 1
    assert "not conventional" in result.stderr


def test_pre_push_suggests_a_fetch_for_another_tickets_commit(repo: Path):
    old = branch_with_commit(repo, "34-x", "feat: a thing\n\nRefs: #34")
    commit(repo, "feat: other\n\nRefs: #12")
    result = push_34(repo, old)
    assert result.returncode == 1
    hint = result.stderr.rstrip().splitlines()[-1]
    assert "git fetch" in hint
    assert not hint.startswith(" ")
    assert "fix its footer" in hint


def test_pre_push_gives_no_fetch_hint_for_other_problems(repo: Path):
    old = branch_with_commit(repo, "34-x", "feat: a thing\n\nRefs: #34")
    commit(repo, "not conventional\n\nRefs: #34")
    result = push_34(repo, old)
    assert result.returncode == 1
    assert "git fetch" not in result.stderr


def test_pre_push_of_main_still_judges_its_new_commits(repo: Path):
    old = git(repo, "rev-parse", "HEAD")
    remote(repo, "main", old)
    head = commit(repo, "not conventional")
    result = sdlc("pre-push", cwd=repo, stdin=push_line("refs/heads/main", head, "refs/heads/main", old))
    assert result.returncode == 1
    assert "not conventional" in result.stderr


def test_pre_push_of_a_branch_to_main_judges_local_mains_unpushed_commits(repo: Path):
    old = git(repo, "rev-parse", "HEAD")
    remote(repo, "main", old)
    commit(repo, "not conventional", "m.txt")
    head = branch_with_commit(repo, "34-x", "feat: a thing\n\nRefs: #34")
    result = sdlc("pre-push", cwd=repo, stdin=push_line("refs/heads/34-x", head, "refs/heads/main", old))
    assert result.returncode == 1
    assert "not conventional" in result.stderr


def test_pre_push_of_a_branch_to_main_passes_commits_for_any_ticket(repo: Path):
    old = git(repo, "rev-parse", "HEAD")
    remote(repo, "main", old)
    commit(repo, "feat: other\n\nRefs: #12", "m.txt")
    head = branch_with_commit(repo, "34-x", "feat: a thing\n\nRefs: #34")
    result = sdlc("pre-push", cwd=repo, stdin=push_line("refs/heads/34-x", head, "refs/heads/main", old))
    assert result.returncode == 0, result.stderr


def test_pre_push_of_a_branch_to_a_new_main_asks_for_no_ticket(repo: Path):
    commit(repo, "feat: other\n\nRefs: #12", "m.txt")
    commit(repo, "feat: bare", "m.txt")
    head = branch_with_commit(repo, "34-x", "feat: a thing\n\nRefs: #34")
    result = sdlc("pre-push", cwd=repo, stdin=push_line("refs/heads/34-x", head, "refs/heads/main"))
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize("base", ["main", "master"])
def test_pre_push_of_a_branch_to_a_base_judges_form_but_no_ticket(repo: Path, base: str):
    """Accepted: a push straight to a base branch is judged as that branch, with no ticket."""
    old = git(repo, "rev-parse", "HEAD")
    remote(repo, base, old)

    def push(sha: str):
        line = push_line("refs/heads/34-x", sha, f"refs/heads/{base}", old)
        return sdlc("pre-push", cwd=repo, stdin=line)

    misfiled = push(branch_with_commit(repo, "34-x", "feat: misfiled\n\nRefs: #12"))
    assert misfiled.returncode == 0, misfiled.stderr
    bad = push(commit(repo, "not conventional"))
    assert bad.returncode == 1
    assert "not conventional" in bad.stderr
    assert "misfiled" not in bad.stderr


def test_hooks_status_before_install_is_missing(repo: Path):
    git(repo, "config", "--unset", "core.hooksPath")
    assert sdlc("hooks", "status", cwd=repo).stdout.strip() == "missing"


def test_unpushed_leaves_out_what_a_remote_has(repo: Path):
    a = branch_with_commit(repo, "34-x", "feat: a\n\nRefs: #34")
    remote(repo, "34-x", a)
    b = commit(repo, "feat: b\n\nRefs: #34", "b.txt")
    c = commit(repo, "feat: c\n\nRefs: #34", "c.txt")
    assert commits.unpushed(repo, "HEAD", "refs/heads/34-x") == [b, c]


def test_unpushed_leaves_out_a_local_base_unless_it_is_pushed(repo: Path):
    remote(repo, "main", git(repo, "rev-parse", "HEAD"))
    m = commit(repo, "feat: on main", "m.txt")
    b = branch_with_commit(repo, "34-x", "feat: b\n\nRefs: #34")
    assert commits.unpushed(repo, "HEAD", "refs/heads/34-x") == [b]
    assert commits.unpushed(repo, "HEAD", "refs/heads/34-x", "refs/heads/main") == [m, b]


def test_unpushed_leaves_out_the_old_tip_and_tolerates_a_missing_or_zero_one(repo: Path):
    remote(repo, "main", git(repo, "rev-parse", "HEAD"))
    a = branch_with_commit(repo, "34-x", "feat: a\n\nRefs: #34")
    b = commit(repo, "feat: b\n\nRefs: #34", "b.txt")
    assert commits.unpushed(repo, b, "refs/heads/34-x", old_tip=a) == [b]
    assert commits.unpushed(repo, b, "refs/heads/34-x", old_tip="1234567890" * 4) == [a, b]
    assert commits.unpushed(repo, b, "refs/heads/34-x", old_tip=commits.ZERO) == [a, b]


@pytest.mark.parametrize("base", ["main", "master"])
def test_base_refs_ignores_a_branch_below_a_base_name(repo: Path, base: str):
    git(repo, "branch", "-q", "-m", "main", "trunk")
    git(repo, "branch", "-q", f"{base}/x")
    assert commits.base_refs(repo) == []
    git(repo, "branch", "-q", "-D", f"{base}/x")
    git(repo, "branch", "-q", base)
    assert commits.base_refs(repo) == [f"refs/heads/{base}"]


def test_pre_push_of_head_to_main_judges_local_mains_unpushed_commits(repo: Path):
    old = git(repo, "rev-parse", "HEAD")
    remote(repo, "main", old)
    commit(repo, "not conventional", "m.txt")
    head = branch_with_commit(repo, "34-x", "feat: a thing\n\nRefs: #34")
    result = sdlc("pre-push", cwd=repo, stdin=push_line("HEAD", head, "refs/heads/main", old))
    assert result.returncode == 1
    assert "not conventional" in result.stderr


def test_pre_push_of_head_to_main_passes_commits_for_any_ticket(repo: Path):
    old = git(repo, "rev-parse", "HEAD")
    remote(repo, "main", old)
    commit(repo, "feat: other\n\nRefs: #12", "m.txt")
    head = branch_with_commit(repo, "34-x", "feat: a thing\n\nRefs: #34")
    result = sdlc("pre-push", cwd=repo, stdin=push_line("HEAD", head, "refs/heads/main", old))
    assert result.returncode == 0, result.stderr


def test_pre_push_of_head_judges_footers_against_the_branchs_ticket(repo: Path):
    head = branch_with_commit(repo, "34-x", "feat: misfiled\n\nRefs: #12")
    result = sdlc("pre-push", cwd=repo, stdin=push_line("HEAD", head, "refs/heads/34-x"))
    assert result.returncode == 1
    assert commits.WRONG_TICKET in result.stderr
    assert "#34" in result.stderr


def test_pre_push_of_head_under_another_ticket_is_refused(repo: Path):
    settings(repo, "require_ticket: true\n")
    head = branch_with_commit(repo, "34-x", "feat: a thing\n\nRefs: #34")
    result = sdlc("pre-push", cwd=repo, stdin=push_line("HEAD", head, "refs/heads/12-y"))
    assert result.returncode == 1
    for text in ("34-x", "12-y", "#34", "#12"):
        assert text in result.stderr


@pytest.mark.parametrize("local", ["sha", "detached"])
@pytest.mark.parametrize(
    ("message", "problem"),
    [
        ("not conventional\n\nRefs: #11", "conventional"),
        ("feat: a thing\n\nWorking: wip\nRefs: #11", "working commit"),
        ("feat: a thing\n\nRefs: #12", commits.WRONG_TICKET),
    ],
)
def test_pre_push_judges_the_commits_of_a_sha_or_detached_head(repo: Path, local, message, problem):
    settings(repo, "require_ticket: true\n")
    head = branch_with_commit(repo, "11-x", message)
    name = head
    if local == "detached":
        git(repo, "switch", "-q", "--detach")
        name = "HEAD"
    result = sdlc("pre-push", cwd=repo, stdin=push_line(name, head, "refs/heads/11-x"))
    assert result.returncode == 1
    assert problem in result.stderr


def test_pre_push_of_a_sha_to_main_refuses_a_bad_form(repo: Path):
    head = branch_with_commit(repo, "34-x", "not conventional")
    result = sdlc("pre-push", cwd=repo, stdin=push_line(head, head, "refs/heads/main"))
    assert result.returncode == 1
    assert "not conventional" in result.stderr


def test_pre_push_of_a_sha_to_main_asks_for_no_ticket(repo: Path):
    settings(repo, "require_ticket: true\nexempt_branches: [main]\n")
    head = branch_with_commit(repo, "34-x", "feat: other\n\nRefs: #12")
    result = sdlc("pre-push", cwd=repo, stdin=push_line(head, head, "refs/heads/main"))
    assert result.returncode == 0, result.stderr


def test_pre_push_of_a_sha_with_the_setting_off_does_not_judge_footers(repo: Path):
    head = branch_with_commit(repo, "11-x", "feat: a thing\n\nRefs: #12")
    result = sdlc("pre-push", cwd=repo, stdin=push_line(head, head, "refs/heads/11-x"))
    assert result.returncode == 0, result.stderr


def test_pre_push_does_not_judge_tag_pushes_or_deletions(repo: Path):
    head = branch_with_commit(repo, "11-x", "not conventional")
    git(repo, "tag", "v1")
    lines = [
        push_line("refs/tags/v1", head, "refs/tags/v1"),
        push_line(head, head, "refs/tags/v2"),
        f"(delete) {ZERO} refs/heads/11-x {head}\n",
    ]
    for line in lines:
        result = sdlc("pre-push", cwd=repo, stdin=line)
        assert result.returncode == 0, line + result.stderr


def test_pre_push_judges_a_tag_pushed_to_a_branch(repo: Path):
    head = branch_with_commit(repo, "11-x", "not conventional\n\nRefs: #11")
    git(repo, "tag", "v1")
    result = sdlc("pre-push", cwd=repo, stdin=push_line("refs/tags/v1", head, "refs/heads/11-x"))
    assert result.returncode == 1
    assert "not conventional" in result.stderr


def test_pre_push_judges_a_branch_pushed_to_a_non_branch_ref(repo: Path):
    head = branch_with_commit(repo, "11-x", "not conventional\n\nRefs: #11")
    result = sdlc("pre-push", cwd=repo, stdin=push_line("refs/heads/11-x", head, "refs/for/main"))
    assert result.returncode == 1
    assert "not conventional" in result.stderr


def test_pre_push_of_head_finds_the_branch_when_a_tag_has_its_name(repo: Path):
    head = branch_with_commit(repo, "34-x", "feat: misfiled\n\nRefs: #12")
    git(repo, "tag", "34-x")
    result = sdlc("pre-push", cwd=repo, stdin=push_line("HEAD", head, "refs/heads/34-x"))
    assert result.returncode == 1
    assert commits.WRONG_TICKET in result.stderr


def test_pre_push_of_head_under_another_ticket_is_refused_when_a_tag_has_its_name(repo: Path):
    settings(repo, "require_ticket: true\n")
    head = branch_with_commit(repo, "34-x", "feat: a thing\n\nRefs: #34")
    git(repo, "tag", "34-x")
    result = sdlc("pre-push", cwd=repo, stdin=push_line("HEAD", head, "refs/heads/12-y"))
    assert result.returncode == 1
    assert "is being pushed as `12-y`" in result.stderr


# #24: under prek and pre-commit, the hook gets no stdin, only PRE_COMMIT_* variables for one ref.


def tool_env(local: str, remote: str, to_ref: str | None = None, from_ref: str | None = None) -> dict[str, str]:
    env = {"PRE_COMMIT": "1", "PRE_COMMIT_LOCAL_BRANCH": local, "PRE_COMMIT_REMOTE_BRANCH": remote,
           "PRE_COMMIT_REMOTE_NAME": "origin"}  # fmt: skip
    if to_ref:
        env["PRE_COMMIT_TO_REF"] = to_ref
    if from_ref:
        env["PRE_COMMIT_FROM_REF"] = from_ref
    return env


@pytest.mark.parametrize("problem", ["working commit", "bad form", "no ticket"])
def test_pre_push_from_the_environment_judges_the_push(repo: Path, problem):
    settings(repo, "require_ticket: true\n")
    base = git(repo, "rev-parse", "main")
    if problem == "no ticket":
        name, head = "fix-wheels", branch_with_commit(repo, "fix-wheels")
        expected = "/sdlc:triage"
    elif problem == "bad form":
        name, head = "11-x", branch_with_commit(repo, "11-x", "not conventional")
        expected = "conventional"
    else:
        name = "11-x"
        branch_with_commit(repo, "11-x", "feat: a thing\n\nRefs: #11")
        head = commit(repo, "test: red\n\nWorking: red\nRefs: #11")
        expected = "working commit"
    ref = f"refs/heads/{name}"
    result = sdlc("pre-push", cwd=repo, env=tool_env(ref, ref, head, base))
    assert result.returncode == 1
    assert expected in result.stderr


def test_pre_push_from_the_environment_without_from_ref(feature: Path):
    repo = feature.parents[2]
    old = commit(repo, "an old bad message that a remote has")
    git(repo, "update-ref", "refs/remotes/origin/34-build-mode", old)
    head = commit(repo, "feat: a thing\n\nRefs: #34")
    ref = "refs/heads/34-build-mode"
    assert sdlc("pre-push", cwd=repo, env=tool_env(ref, ref, head)).returncode == 0
    bad = commit(repo, "not conventional either")
    result = sdlc("pre-push", cwd=repo, env=tool_env(ref, ref, bad))
    assert result.returncode == 1
    assert "not conventional either" in result.stderr


def test_pre_push_from_the_environment_without_to_ref(feature: Path):
    repo = feature.parents[2]
    commit(repo, "test: red\n\nWorking: red\nRefs: #34")
    ref = "refs/heads/34-build-mode"
    result = sdlc("pre-push", cwd=repo, env=tool_env(ref, ref))
    assert result.returncode == 1
    assert "working commit" in result.stderr


def test_pre_push_from_the_environment_refuses_a_ref_that_does_not_resolve(feature: Path):
    repo = feature.parents[2]
    result = sdlc("pre-push", cwd=repo, env=tool_env("refs/heads/no-such-branch", "refs/heads/34-build-mode"))
    assert result.returncode == 1
    assert "no-such-branch" in result.stderr


def test_pre_push_from_the_environment_resolves_head(repo: Path):
    settings(repo, "require_ticket: true\n")
    head = branch_with_commit(repo, "11-x", "feat: a thing\n\nRefs: #11")
    result = sdlc("pre-push", cwd=repo, env=tool_env("HEAD", "refs/heads/12-y", head))
    assert result.returncode == 1
    assert "11-x" in result.stderr
    assert "12-y" in result.stderr


def test_pre_push_prefers_stdin_to_the_environment(feature: Path):
    repo = feature.parents[2]
    good = commit(repo, "feat: a thing\n\nRefs: #34")
    bad = commit(repo, "test: red\n\nWorking: red\nRefs: #34")
    ref = "refs/heads/34-build-mode"
    line = push_line(ref, good, ref)
    assert sdlc("pre-push", cwd=repo, stdin=line, env=tool_env(ref, ref, bad)).returncode == 0


def test_pre_push_with_nothing_judges_nothing(feature: Path):
    repo = feature.parents[2]
    commit(repo, "test: red\n\nWorking: red\nRefs: #34")
    assert sdlc("pre-push", cwd=repo).returncode == 0


# #45: which ticket a push is judged against when the local and remote names differ.

SHARED = "require_ticket: true\nexempt_branches: [release]\n"


@pytest.mark.parametrize("setting", ["", SHARED], ids=["off", "on"])
@pytest.mark.parametrize("local", ["refs/heads/34-x", "HEAD"])
@pytest.mark.parametrize("message", ["feat: other\n\nRefs: #12", "feat: bare"], ids=["other-ticket", "no-footer"])
def test_pre_push_of_a_branch_to_a_shared_branch_judges_no_footer(repo: Path, setting, local, message):
    settings(repo, setting)
    head = branch_with_commit(repo, "34-x", message)
    result = sdlc("pre-push", cwd=repo, stdin=push_line(local, head, "refs/heads/release"))
    assert result.returncode == 0, result.stderr


def test_pre_push_to_a_shared_branch_with_the_setting_on_is_refused_by_name_only(repo: Path):
    settings(repo, "require_ticket: true\n")
    head = branch_with_commit(repo, "34-x", "feat: other\n\nRefs: #12")
    result = sdlc("pre-push", cwd=repo, stdin=push_line("refs/heads/34-x", head, "refs/heads/release"))
    assert result.returncode == 1
    assert "branch `release` has no ticket" in result.stderr
    assert commits.WRONG_TICKET not in result.stderr


def test_pre_push_to_a_name_with_a_ticket_past_its_start_judges_no_footer(repo: Path):
    head = branch_with_commit(repo, "34-x", "feat: other\n\nRefs: #12")
    result = sdlc("pre-push", cwd=repo, stdin=push_line("refs/heads/34-x", head, "refs/heads/me/34-x"))
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize(
    ("message", "problem"),
    [("not conventional\n\nRefs: #34", "conventional form"), ("feat: a\n\nWorking: wip\nRefs: #34", "working commit")],
)
def test_pre_push_of_a_branch_to_a_shared_branch_still_judges_form(repo: Path, message, problem):
    settings(repo, SHARED)
    head = branch_with_commit(repo, "34-x", message)
    result = sdlc("pre-push", cwd=repo, stdin=push_line("refs/heads/34-x", head, "refs/heads/release"))
    assert result.returncode == 1
    assert problem in result.stderr


def test_pre_push_of_main_to_a_ticket_branch_judges_its_ticket(repo: Path):
    settings(repo, "require_ticket: true\n")
    old = git(repo, "rev-parse", "HEAD")
    remote(repo, "main", old)

    def push(sha: str):
        return sdlc("pre-push", cwd=repo, stdin=push_line("refs/heads/main", sha, "refs/heads/34-x"))

    own = push(commit(repo, "feat: a thing\n\nRefs: #34"))
    assert own.returncode == 0, own.stderr
    other = push(commit(repo, "feat: other\n\nRefs: #12"))
    assert other.returncode == 1
    assert f"{commits.WRONG_TICKET}, #34" in other.stderr


def test_pre_push_of_main_to_a_ticket_branch_with_the_setting_off_judges_form(repo: Path):
    remote(repo, "main", git(repo, "rev-parse", "HEAD"))

    def push(sha: str):
        return sdlc("pre-push", cwd=repo, stdin=push_line("refs/heads/main", sha, "refs/heads/34-x"))

    other = push(commit(repo, "feat: other\n\nRefs: #12"))
    assert other.returncode == 0, other.stderr
    bad = push(commit(repo, "not conventional"))
    assert bad.returncode == 1
    assert "conventional form" in bad.stderr


@pytest.mark.parametrize("base", ["main", "master"])
@pytest.mark.parametrize("exempt", [True, False])
def test_pre_push_to_a_base_with_the_setting_on(repo: Path, base: str, exempt: bool):
    settings(repo, "require_ticket: true\n" + (f"exempt_branches: [{base}]\n" if exempt else ""))
    old = git(repo, "rev-parse", "HEAD")
    remote(repo, base, old)

    def push(sha: str):
        return sdlc("pre-push", cwd=repo, stdin=push_line("refs/heads/34-x", sha, f"refs/heads/{base}", old))

    other = push(branch_with_commit(repo, "34-x", "feat: other\n\nRefs: #12"))
    assert other.returncode == (0 if exempt else 1), other.stderr
    assert (f"branch `{base}` has no ticket" in other.stderr) is not exempt
    assert commits.WRONG_TICKET not in other.stderr
    bad = push(commit(repo, "not conventional"))
    assert bad.returncode == 1
    assert "conventional form" in bad.stderr


def test_pre_push_to_a_non_branch_ref_keeps_the_branchs_ticket(repo: Path):
    head = branch_with_commit(repo, "34-x", "feat: other\n\nRefs: #12")
    result = sdlc("pre-push", cwd=repo, stdin=push_line("refs/heads/34-x", head, "refs/for/main"))
    assert result.returncode == 1
    assert commits.WRONG_TICKET in result.stderr


@pytest.mark.parametrize("base", ["main", "master"])
def test_pre_push_to_a_base_is_shared_even_when_the_pattern_matches_its_name(repo: Path, base: str):
    settings(repo, "ticket_pattern: '[a-z]+'\n")
    head = branch_with_commit(repo, "abc-x", "feat: other\n\nRefs: xyz")
    result = sdlc("pre-push", cwd=repo, stdin=push_line("refs/heads/abc-x", head, f"refs/heads/{base}"))
    assert result.returncode == 0, result.stderr


def test_pre_push_from_the_environment_to_a_shared_branch_judges_no_footer(repo: Path):
    base = git(repo, "rev-parse", "main")
    head = branch_with_commit(repo, "34-x", "feat: other\n\nRefs: #12")
    result = sdlc("pre-push", cwd=repo, env=tool_env("refs/heads/34-x", "refs/heads/release", head, base))
    assert result.returncode == 0, result.stderr


def test_pre_push_of_commits_already_pushed_under_a_shared_name_does_not_judge_them_again(repo: Path):
    """The known cost of #45's D1: once pushed as `wip`, the commits count as known to the remote."""
    head = branch_with_commit(repo, "34-x", "feat: other\n\nRefs: #12")
    assert sdlc("pre-push", cwd=repo, stdin=push_line("refs/heads/34-x", head, "refs/heads/wip")).returncode == 0
    remote(repo, "wip", head)
    again = sdlc("pre-push", cwd=repo, stdin=push_line("refs/heads/34-x", head, "refs/heads/34-x"))
    assert again.returncode == 0, again.stderr


# #86 R10
def test_commit_msg_runs_under_settings_for_a_newer_sdlc(feature: Path):
    repo = feature.parents[2]
    (repo / ".claude").mkdir()
    (repo / ".claude" / "sdlc.yaml").write_text("sdlc_version: 99.0.0\nreview_depth: deep\n")
    file = repo / ".git" / "COMMIT_EDITMSG"
    file.write_text("feat: a thing\n")
    result = sdlc("commit-msg", str(file), cwd=repo)
    assert result.returncode == 0, result.stderr
    assert file.read_text() == "feat: a thing\n\nRefs: #34\n"
    assert "these keys are ignored: `review_depth`" in result.stderr
