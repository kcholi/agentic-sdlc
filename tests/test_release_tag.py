"""`scripts/release_tag.py`: push `v<version>` when a push to main changes plugin.json's version (#73)."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

from tests.conftest import git

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "release_tag.py"
MANIFEST = Path(".claude-plugin") / "plugin.json"
ZEROS = "0" * 40


@pytest.fixture
def origin(repo: Path, tmp_path: Path) -> Path:
    """A bare repo added to `repo` as `origin`, with main pushed to it. It reads hooks only from its own folder."""
    bare = tmp_path / "origin.git"
    subprocess.run(["git", "init", "-q", "--bare", str(bare)], check=True, capture_output=True)
    git(bare, "config", "core.hooksPath", str(bare / "hooks"))
    git(repo, "remote", "add", "origin", str(bare))
    git(repo, "push", "-q", "origin", "main")
    return bare


def commit_manifest(repo: Path, content: str | dict, message: str = "chore: manifest") -> str:
    """Commit `.claude-plugin/plugin.json` with `content` (a dict is written as JSON) and return the commit."""
    path = repo / MANIFEST
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(content) if isinstance(content, dict) else content)
    git(repo, "add", ".")
    git(repo, "commit", "-q", "-m", message)
    return git(repo, "rev-parse", "HEAD")


def version(v: str, **extra: str) -> dict:
    return {"name": "sdlc", "version": v, **extra}


def run(repo: Path, before: str, after: str, *extra: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCRIPT), "--before", before, "--after", after, *extra],
        cwd=repo,
        capture_output=True,
        text=True,
    )


def remote_tags(bare: Path) -> dict[str, str]:
    """Each tag on the remote, by name, with the object it names (not peeled)."""
    out = git(bare, "for-each-ref", "refs/tags", "--format=%(refname:short) %(objectname)")
    return dict(line.split() for line in out.splitlines())


def test_a_changed_version_is_tagged_at_after(repo, origin):
    before = commit_manifest(repo, version("0.7.0"))
    after = commit_manifest(repo, version("0.8.0"))

    result = run(repo, before, after)

    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == f"tagged v0.8.0 at {after}"
    assert remote_tags(origin) == {"v0.8.0": after}
    assert git(origin, "cat-file", "-t", "v0.8.0") == "commit"  # lightweight


def test_an_unchanged_version_pushes_nothing(repo, origin):
    before = commit_manifest(repo, version("0.7.0"))
    (repo / "notes.txt").write_text("unrelated\n")
    git(repo, "add", ".")
    git(repo, "commit", "-q", "-m", "docs: notes")
    after = git(repo, "rev-parse", "HEAD")

    result = run(repo, before, after)

    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "version 0.7.0 unchanged; nothing to tag"
    assert remote_tags(origin) == {}


def test_other_manifest_changes_push_nothing(repo, origin):
    before = commit_manifest(repo, version("0.7.0"))
    after = commit_manifest(repo, version("0.7.0", description="a new description"))

    result = run(repo, before, after)

    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "version 0.7.0 unchanged; nothing to tag"
    assert remote_tags(origin) == {}


@pytest.mark.parametrize("annotated", [False, True], ids=["lightweight", "annotated"])
def test_a_tag_already_at_after_is_left_alone(repo, origin, annotated):
    before = commit_manifest(repo, version("0.7.0"))
    after = commit_manifest(repo, version("0.8.0"))
    if annotated:
        git(repo, "tag", "-a", "-m", "release 0.8.0", "v0.8.0", after)
    else:
        git(repo, "tag", "v0.8.0", after)
    git(repo, "push", "-q", "origin", "v0.8.0")
    tags = remote_tags(origin)

    result = run(repo, before, after)

    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == f"v0.8.0 is already at {after}; nothing to do"
    assert remote_tags(origin) == tags


def test_a_tag_at_another_commit_is_never_moved(repo, origin):
    start = git(repo, "rev-parse", "HEAD")
    before = commit_manifest(repo, version("0.7.0"))
    after = commit_manifest(repo, version("0.8.0"))
    git(repo, "switch", "-q", "-c", "side", start)
    elsewhere = commit_manifest(repo, version("0.8.0"), "chore: a reused version off main")
    git(repo, "push", "-q", "origin", f"{elsewhere}:refs/tags/v0.8.0")
    git(repo, "switch", "-q", "main")

    result = run(repo, before, after)

    assert result.returncode == 1
    assert f"v0.8.0 already exists at {elsewhere}, not {after}; a tag is never moved" in result.stderr
    assert remote_tags(origin) == {"v0.8.0": elsewhere}


def test_a_revert_to_a_released_version_pushes_nothing(repo, origin):
    first = commit_manifest(repo, version("0.7.0"))
    bump = commit_manifest(repo, version("0.8.0"))
    git(repo, "push", "-q", "origin", f"{first}:refs/tags/v0.7.0", f"{bump}:refs/tags/v0.8.0")
    tags = remote_tags(origin)

    revert = commit_manifest(repo, version("0.7.0"), "revert: the bump")
    result = run(repo, bump, revert)
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == f"v0.7.0 is already at {first}, an ancestor of {revert}; nothing to do"

    again = commit_manifest(repo, version("0.8.0"), "revert: the revert")
    result = run(repo, revert, again)
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == f"v0.8.0 is already at {bump}, an ancestor of {again}; nothing to do"

    assert remote_tags(origin) == tags


def test_an_unreadable_remote_fails(repo, origin, tmp_path):
    before = commit_manifest(repo, version("0.7.0"))
    after = commit_manifest(repo, version("0.8.0"))

    result = run(repo, before, after, "--remote", str(tmp_path / "no-such-remote.git"))

    assert result.returncode == 1
    assert "could not read tags from" in result.stderr
    assert remote_tags(origin) == {}


def test_a_refused_push_fails(repo, origin):
    hook = origin / "hooks" / "pre-receive"
    hook.write_text(
        "#!/bin/sh\n"
        "while read old new ref; do\n"
        '  case "$ref" in refs/tags/*) echo "tags are refused here"; exit 1;; esac\n'
        "done\n"
    )
    hook.chmod(0o755)
    before = commit_manifest(repo, version("0.7.0"))
    after = commit_manifest(repo, version("0.8.0"))

    result = run(repo, before, after)

    assert result.returncode == 1
    assert "could not push v0.8.0:" in result.stderr
    assert "tags are refused here" in result.stderr
    assert remote_tags(origin) == {}


@pytest.mark.parametrize("kind", ["zeros", "not-in-repo", "no-manifest", "no-version", "not-json"])
def test_an_unknown_before_counts_as_changed(repo, origin, kind):
    start = git(repo, "rev-parse", "HEAD")  # the fixture's commit has no plugin.json
    before = {
        "zeros": lambda: ZEROS,
        "not-in-repo": lambda: "deadbeef" * 5,
        "no-manifest": lambda: start,
        "no-version": lambda: commit_manifest(repo, {"name": "sdlc"}),
        "not-json": lambda: commit_manifest(repo, "{not json"),
    }[kind]()
    after = commit_manifest(repo, version("0.8.0"))

    result = run(repo, before, after)

    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == f"tagged v0.8.0 at {after}"
    assert remote_tags(origin) == {"v0.8.0": after}


@pytest.mark.parametrize(
    ("content", "reason"),
    [
        (None, "missing"),
        ("{not json", "not JSON"),
        ({"name": "sdlc"}, "no version"),
        (version("1.0.0-rc1"), 'version "1.0.0-rc1" is not N.N.N'),
        (version("0.8"), 'version "0.8" is not N.N.N'),
    ],
    ids=["missing", "not-json", "no-version", "pre-release", "two-parts"],
)
def test_a_bad_manifest_at_after_fails(repo, origin, content, reason):
    before = commit_manifest(repo, version("0.7.0"))
    if content is None:
        git(repo, "rm", "-q", str(MANIFEST))
        git(repo, "commit", "-q", "-m", "chore: drop the manifest")
        after = git(repo, "rev-parse", "HEAD")
    else:
        after = commit_manifest(repo, content)

    result = run(repo, before, after)

    assert result.returncode == 1
    assert f"plugin.json at {after}: {reason}" in result.stderr
    assert remote_tags(origin) == {}


def test_the_release_workflow_tags_on_push_to_main_only():
    text = (ROOT / ".github" / "workflows" / "release.yml").read_text()
    assert "on:\n  push:\n    branches: [main]\n" in text
    for absent in ("pull_request", "paths:", "concurrency"):
        assert absent not in text
    assert "permissions:\n  contents: write\n" in text
    assert "fetch-depth: 0" in text
    assert "BEFORE: ${{ github.event.before }}" in text
    assert "AFTER: ${{ github.sha }}" in text
    run_line = next(line for line in text.splitlines() if line.strip().startswith("run:"))
    assert run_line.strip() == 'run: python3 scripts/release_tag.py --before "$BEFORE" --after "$AFTER"'


def test_the_design_doc_names_the_release_workflow():
    text = (ROOT / "docs" / "design.md").read_text()
    paragraph = text[text.index("**Releases.**") :].split("\n\n", 1)[0]
    assert "`release` workflow" in paragraph
    assert "never moved" in paragraph
    assert "git tag v<version> <merge commit> && git push origin v<version>" in paragraph


# Code review fixes.


def test_a_tag_at_an_ancestor_with_another_version_is_never_moved(repo, origin):
    first = commit_manifest(repo, version("0.7.0"))
    after = commit_manifest(repo, version("0.8.0"))
    git(repo, "push", "-q", "origin", f"{first}:refs/tags/v0.8.0")  # tagged by hand at the wrong commit

    result = run(repo, first, after)

    assert result.returncode == 1
    assert f"v0.8.0 is at {first}, an ancestor of {after}, but plugin.json there isn't 0.8.0" in result.stderr
    assert remote_tags(origin) == {"v0.8.0": first}


@pytest.mark.parametrize("where", ["ancestor", "off-main"])
def test_an_unknown_before_still_respects_existing_tags(repo, origin, where):
    start = git(repo, "rev-parse", "HEAD")
    released = commit_manifest(repo, version("0.8.0"))
    after = commit_manifest(repo, version("0.8.0", description="later"))
    if where == "off-main":
        git(repo, "switch", "-q", "-c", "side", start)
        released = commit_manifest(repo, version("0.8.0"), "chore: a reused version off main")
        git(repo, "switch", "-q", "main")
    git(repo, "push", "-q", "origin", f"{released}:refs/tags/v0.8.0")

    result = run(repo, ZEROS, after)

    assert remote_tags(origin) == {"v0.8.0": released}
    if where == "ancestor":
        assert result.returncode == 0, result.stderr
        assert result.stdout.strip() == f"v0.8.0 is already at {released}, an ancestor of {after}; nothing to do"
    else:
        assert result.returncode == 1
        assert "a tag is never moved" in result.stderr


def test_a_non_ascii_version_fails(repo, origin):
    before = commit_manifest(repo, version("0.7.0"))
    after = commit_manifest(repo, version("０.８.０"))  # full-width digits

    result = run(repo, before, after)

    assert result.returncode == 1
    assert "is not N.N.N" in result.stderr
    assert remote_tags(origin) == {}


def test_short_and_empty_commits_are_resolved(repo, origin):
    commit_manifest(repo, version("0.7.0"))
    after = commit_manifest(repo, version("0.8.0"))

    result = run(repo, "", after[:10])  # an empty before is unknown; a short after is resolved to the full sha

    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == f"tagged v0.8.0 at {after}"
    assert remote_tags(origin) == {"v0.8.0": after}


def test_an_after_that_isnt_a_commit_fails(repo, origin):
    commit_manifest(repo, version("0.7.0"))

    result = run(repo, ZEROS, "deadbeef" * 5)

    assert result.returncode == 1
    assert f"{'deadbeef' * 5} isn't a commit in this checkout" in result.stderr
    assert remote_tags(origin) == {}


def test_an_empty_after_fails(repo, origin):
    commit_manifest(repo, version("0.7.0"))

    result = run(repo, ZEROS, "")

    assert result.returncode == 1
    assert "--after isn't a commit in this checkout" in result.stderr
    assert remote_tags(origin) == {}
