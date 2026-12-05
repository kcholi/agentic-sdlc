import subprocess
import sys
from pathlib import Path

import pytest

import sdlc
from sdlc import config, lookup
from tests.conftest import git

ROOT = Path(__file__).resolve().parent.parent


def write_config(root: Path, text: str) -> None:
    (root / ".claude").mkdir(exist_ok=True)
    (root / ".claude" / "sdlc.yaml").write_text(text)


def test_a_project_with_no_file_gets_the_defaults(tmp_path: Path):
    cfg = config.load(tmp_path)
    assert cfg["tracker"] == "github"
    assert cfg["ticket_pattern"] == r"\d+"
    assert cfg["features_dir"] == "docs/features"
    assert cfg["open_paths"] == ["docs/**"]
    assert "gates" not in cfg
    assert "legacy_gates" not in cfg
    assert cfg["tier_rules"] == []
    assert cfg["worktrees"] == {"mode": "never", "dir": "../{repo}-worktrees", "setup": []}
    assert cfg["mutation"] == {"ci_only": False, "tools": []}
    assert cfg["models"] == {}


def test_a_file_overrides_only_what_it_names(tmp_path: Path):
    write_config(tmp_path, "features_dir: features\nworktrees:\n  mode: always\n")
    cfg = config.load(tmp_path)
    assert cfg["features_dir"] == "features"
    assert cfg["worktrees"] == {"mode": "always", "dir": "../{repo}-worktrees", "setup": []}
    assert cfg["open_paths"] == ["docs/**"]


def test_model_overrides_are_read(tmp_path: Path):
    write_config(tmp_path, "models: {naive-reader: haiku}\n")
    assert config.load(tmp_path)["models"] == {"naive-reader": "haiku"}


def test_an_unknown_key_is_refused_by_name(tmp_path: Path):
    write_config(tmp_path, "feature_dir: features\n")
    with pytest.raises(config.ConfigError, match="feature_dir"):
        config.load(tmp_path)


def test_an_unknown_worktree_mode_is_refused(tmp_path: Path):
    write_config(tmp_path, "worktrees:\n  mode: sometimes\n")
    with pytest.raises(config.ConfigError, match="mode"):
        config.load(tmp_path)


def test_a_ticket_pattern_that_is_not_a_regex_is_refused(tmp_path: Path):
    write_config(tmp_path, "ticket_pattern: '['\n")
    with pytest.raises(config.ConfigError, match="ticket_pattern"):
        config.load(tmp_path)


def test_a_file_outside_the_simple_form_is_refused(tmp_path: Path):
    write_config(tmp_path, "test_globs: |\n  tests/**\n")
    with pytest.raises(config.ConfigError):
        config.load(tmp_path)


@pytest.mark.parametrize(
    ("branch", "pattern", "ticket"),
    [
        ("34-build-mode", r"\d+", "34"),
        ("34", r"\d+", "34"),
        ("main", r"\d+", None),
        ("scratch-34", r"\d+", None),
        ("34x-odd", r"\d+", None),
        ("PROJ-123-build-mode", r"[A-Z]+-\d+", "PROJ-123"),
        ("PROJ-123-build-mode", r"\d+", None),
        ("HEAD", r"\d+", None),
    ],
)
def test_the_ticket_is_the_start_of_the_branch_name(branch, pattern, ticket):
    assert lookup.ticket_from_branch(branch, pattern) == ticket


def test_the_folder_is_found_by_the_ticket(tmp_path: Path):
    features = tmp_path / "docs" / "features"
    (features / "34-build-mode").mkdir(parents=True)
    (features / "340-other").mkdir()
    (features / "3-short").mkdir()
    cfg = config.load(tmp_path)
    assert lookup.find_folder(tmp_path, cfg, "34") == features / "34-build-mode"
    assert lookup.find_folder(tmp_path, cfg, "3") == features / "3-short"
    assert lookup.find_folder(tmp_path, cfg, "35") is None


def test_no_features_dir_means_no_folder(tmp_path: Path):
    assert lookup.find_folder(tmp_path, config.load(tmp_path), "34") is None


def test_two_folders_with_one_ticket_is_an_error_that_names_both(tmp_path: Path):
    features = tmp_path / "docs" / "features"
    (features / "34-build-mode").mkdir(parents=True)
    (features / "34-build-mode-again").mkdir()
    with pytest.raises(lookup.FolderError, match="34-build-mode.*34-build-mode-again"):
        lookup.find_folder(tmp_path, config.load(tmp_path), "34")


def test_the_branch_and_root_come_from_git(repo: Path):
    git(repo, "switch", "-q", "-c", "34-build-mode")
    sub = repo / "docs"
    sub.mkdir()
    assert lookup.current_branch(sub) == "34-build-mode"
    assert lookup.repo_root(sub) == repo


def test_outside_a_repo_there_is_no_branch(tmp_path: Path):
    assert lookup.current_branch(tmp_path) is None
    assert lookup.repo_root(tmp_path) is None


def test_the_branch_is_its_plain_name_when_a_tag_shares_it(repo: Path):
    git(repo, "switch", "-q", "-c", "34-build-mode")
    git(repo, "tag", "34-build-mode")
    assert lookup.current_branch(repo) == "34-build-mode"


def test_a_tag_named_head_does_not_hide_the_branch(repo: Path):
    git(repo, "update-ref", "refs/tags/HEAD", "HEAD")
    assert lookup.current_branch(repo) == "main"


def test_a_detached_head_and_a_branch_with_no_commits(repo: Path, tmp_path: Path):
    git(repo, "switch", "-q", "--detach")
    assert lookup.current_branch(repo) == "HEAD"
    fresh = tmp_path / "fresh"
    fresh.mkdir()
    git(fresh, "init", "-q", "-b", "34-build-mode")
    assert lookup.current_branch(fresh) is None


def test_a_tag_named_head_does_not_stand_in_for_a_branch_with_no_commits(repo: Path):
    git(repo, "update-ref", "refs/tags/HEAD", "HEAD")
    git(repo, "symbolic-ref", "HEAD", "refs/heads/34-build-mode")
    assert lookup.current_branch(repo) is None


def test_locate_ties_branch_to_folder(feature: Path):
    repo = feature.parents[2]
    found = lookup.locate(repo)
    assert found.ticket == "34"
    assert found.folder == feature
    assert found.root == repo


def test_locate_works_from_a_worktree(feature: Path, tmp_path: Path):
    repo = feature.parents[2]
    git(repo, "add", ".")
    git(repo, "commit", "-q", "-m", "docs: status")
    git(repo, "switch", "-q", "main")
    tree = tmp_path / "trees" / "34-build-mode"
    git(repo, "worktree", "add", "-q", str(tree), "34-build-mode")
    found = lookup.locate(tree)
    assert found.ticket == "34"
    assert found.root == tree
    assert found.folder == tree / "docs" / "features" / "34-build-mode"


def test_locate_on_main_has_no_ticket(repo: Path):
    found = lookup.locate(repo)
    assert found.ticket is None
    assert found.folder is None


def test_a_gate_named_true_is_a_command_not_a_yes(tmp_path: Path):
    write_config(tmp_path, "gates:\n  - true\n  - false\n  - 42\n")
    assert config.load(tmp_path)["legacy_gates"] == ["true", "false", "42"]


def test_the_two_ticket_settings_default_to_off_and_empty(tmp_path: Path):
    cfg = config.load(tmp_path)
    assert cfg["require_ticket"] is False
    assert cfg["exempt_branches"] == []


def test_require_ticket_and_exempt_branches_are_read(tmp_path: Path):
    write_config(tmp_path, 'require_ticket: true\nexempt_branches: [main, "release/**"]\n')
    cfg = config.load(tmp_path)
    assert cfg["require_ticket"] is True
    assert cfg["exempt_branches"] == ["main", "release/**"]


def test_require_ticket_must_be_true_or_false(tmp_path: Path):
    write_config(tmp_path, "require_ticket: maybe\n")
    with pytest.raises(config.ConfigError, match="require_ticket.*true or false"):
        config.load(tmp_path)


def test_ship_tidy_defaults_to_true_and_must_be_bool(tmp_path: Path):
    assert config.load(tmp_path)["ship_tidy"] is True
    write_config(tmp_path, "ship_tidy: false\n")
    assert config.load(tmp_path)["ship_tidy"] is False
    write_config(tmp_path, "ship_tidy: maybe\n")
    with pytest.raises(config.ConfigError, match="ship_tidy.*true or false"):
        config.load(tmp_path)


def test_an_exempt_entry_must_be_text(tmp_path: Path):
    write_config(tmp_path, "exempt_branches: [2024]\n")
    with pytest.raises(config.ConfigError, match="exempt_branches.*text"):
        config.load(tmp_path)


def test_the_template_has_both_ticket_settings_with_a_comment_each():
    template = Path(__file__).resolve().parent.parent / "templates" / "sdlc.yaml"
    lines = template.read_text().splitlines()
    for setting in ("require_ticket: false", "exempt_branches: []"):
        assert setting in lines
        assert lines[lines.index(setting) - 1].startswith("#")


def ticket_cfg(**over):
    cfg = config.load("/nonexistent")
    cfg.update(over)
    return cfg


@pytest.mark.parametrize("branch", ["fix-wheels", "main", "34-x", "HEAD", None])
def test_lacks_ticket_is_never_true_with_the_setting_off(branch):
    assert lookup.lacks_ticket(ticket_cfg(require_ticket=False), branch) is False


@pytest.mark.parametrize(
    ("branch", "expected"),
    [
        ("fix-wheels", True),
        ("main", True),
        ("feature/11-foo", True),
        ("11_fix", True),
        ("11.x", True),
        ("11foo", True),
        ("2024cleanup", True),
        ("34-x", False),
        ("34", False),
        ("2024-cleanup", False),
    ],
)
def test_lacks_ticket_with_the_setting_on(branch, expected):
    assert lookup.lacks_ticket(ticket_cfg(require_ticket=True), branch) is expected


def test_an_exempt_branch_has_no_missing_ticket():
    cfg = ticket_cfg(require_ticket=True, exempt_branches=["main", "release/**", "hotfix/*"])
    for branch in ("main", "release/1.2/rc", "hotfix/x"):
        assert lookup.lacks_ticket(cfg, branch) is False
    for branch in ("hotfix/a/b", "fix-wheels"):
        assert lookup.lacks_ticket(cfg, branch) is True
    narrow = ticket_cfg(require_ticket=True, exempt_branches=["release/*"])
    assert lookup.lacks_ticket(narrow, "release/1.2/rc") is True


def test_lacks_ticket_does_not_judge_an_unknown_or_detached_branch():
    cfg = ticket_cfg(require_ticket=True)
    assert lookup.lacks_ticket(cfg, None) is False
    assert lookup.lacks_ticket(cfg, "HEAD") is False


def test_lacks_ticket_follows_the_ticket_pattern():
    cfg = ticket_cfg(require_ticket=True, ticket_pattern=r"[A-Z]+-\d+")
    assert lookup.lacks_ticket(cfg, "PROJ-123-fix") is False
    assert lookup.lacks_ticket(cfg, "34-x") is True


def test_architecture_defaults_to_none(tmp_path: Path):
    assert config.load(tmp_path)["architecture"] is None
    write_config(tmp_path, "architecture:\n")
    assert config.load(tmp_path)["architecture"] is None


def test_architecture_is_read_as_a_path(tmp_path: Path):
    write_config(tmp_path, "architecture: docs/architecture.md\n")
    assert config.load(tmp_path)["architecture"] == "docs/architecture.md"


@pytest.mark.parametrize(
    "value", ["42", "[docs/a.md]", "''", "'  '", "/etc/architecture.md", "../other/architecture.md", "docs/../../a.md"]
)
def test_a_bad_architecture_is_refused(tmp_path: Path, value: str):
    write_config(tmp_path, f"architecture: {value}\n")
    with pytest.raises(config.ConfigError, match="`architecture` must be a path inside the repo"):
        config.load(tmp_path)


def test_the_template_has_the_architecture_setting_with_a_comment():
    template = Path(__file__).resolve().parent.parent / "templates" / "sdlc.yaml"
    lines = template.read_text().splitlines()
    assert "architecture:" in lines
    assert lines[lines.index("architecture:") - 1].startswith("#")


@pytest.mark.parametrize("value", ["C:/arch.md", "'..\\\\outside.md'", "'docs\\\\a.md'", "~/arch.md", "' docs/a.md'"])
def test_an_architecture_in_another_spelling_is_refused(tmp_path: Path, value: str):
    write_config(tmp_path, f"architecture: {value}\n")
    with pytest.raises(config.ConfigError, match="`architecture` must be a path inside the repo"):
        config.load(tmp_path)


@pytest.mark.parametrize("value", ["a:b.md", "~arch.md", "docs/~draft.md"])
def test_an_architecture_that_only_looks_like_a_drive_or_home_is_read(tmp_path: Path, value: str):
    write_config(tmp_path, f"architecture: '{value}'\n")
    assert config.load(tmp_path)["architecture"] == value


# #86: settings written for a newer sdlc. `99.0.0` stands for any version above this one.


def load_twice(root: Path) -> subprocess.CompletedProcess:
    """`config.load`, twice in a fresh process: the notices are printed once in a process."""
    code = "from sdlc import config; import sys; config.load(sys.argv[1]); config.load(sys.argv[1])"
    return subprocess.run([sys.executable, "-c", code, str(root)], cwd=ROOT, capture_output=True, text=True)


# R1, R2
@pytest.mark.parametrize(
    ("text", "name"),
    [("feature_dir: features\n", "`feature_dir`"), ("worktrees:\n  prune: true\n", "`worktrees.prune`")],
)
def test_a_refusal_names_this_version_and_the_ways_out(tmp_path: Path, text: str, name: str):
    write_config(tmp_path, text)
    with pytest.raises(config.ConfigError) as caught:
        config.load(tmp_path)
    message = str(caught.value)
    assert f"{name} is not a setting in sdlc v{sdlc.__version__}." in message
    assert "If a newer sdlc added it, set `sdlc_version` to that version" in message
    assert "`sdlc hooks install` moves the git hooks" in message
    assert "`sdlc ci-workflow`'s output replaces the CI check" in message
    assert "the plugin updates in Claude Code" in message


# R3
@pytest.mark.parametrize("version", ["0.0.1", sdlc.__version__])
def test_an_unknown_key_is_refused_at_or_above_the_files_version(tmp_path: Path, version: str):
    write_config(tmp_path, f"sdlc_version: {version}\nfeature_dir: features\n")
    with pytest.raises(config.ConfigError) as caught:
        config.load(tmp_path)
    assert "`feature_dir` is not a setting" in str(caught.value)
    assert "`sdlc_version` is not a setting" not in str(caught.value)


# R4
def test_an_older_sdlc_ignores_keys_it_does_not_know(tmp_path: Path, monkeypatch):
    write_config(
        tmp_path,
        "review_depth: deep\nworktrees:\n  mode: always\n  prune: true\nmutation:\n  budget: 5\n"
        "features_dir: features\nsdlc_version: 99.0.0\n",
    )
    cfg = config.load(tmp_path)
    assert "review_depth" not in cfg
    assert cfg["worktrees"] == {"mode": "always", "dir": "../{repo}-worktrees", "setup": []}
    assert cfg["mutation"] == {"ci_only": False, "tools": []}
    assert cfg["features_dir"] == "features"

    # By number, not as text: 0.10.0 is newer than 0.9.0.
    monkeypatch.setattr(sdlc, "__version__", "0.9.0")
    write_config(tmp_path, "sdlc_version: 0.10.0\nreview_depth: deep\n")
    assert "review_depth" not in config.load(tmp_path)
    monkeypatch.setattr(sdlc, "__version__", "0.10.0")
    write_config(tmp_path, "sdlc_version: 0.9.0\nreview_depth: deep\n")
    with pytest.raises(config.ConfigError, match="`review_depth` is not a setting"):
        config.load(tmp_path)


# R5
def test_a_bad_value_is_refused_under_a_newer_version(tmp_path: Path):
    write_config(tmp_path, "sdlc_version: 99.0.0\nworktrees:\n  mode: sometimes\n")
    with pytest.raises(config.ConfigError, match=r"`worktrees\.mode` is `sometimes`"):
        config.load(tmp_path)


# R6
def test_ignored_keys_are_named_once_on_stderr(tmp_path: Path):
    write_config(tmp_path, "sdlc_version: 99.0.0\nreview_depth: deep\nworktrees:\n  prune: true\n")
    ran = load_twice(tmp_path)
    assert ran.returncode == 0, ran.stderr
    assert ran.stderr == (
        f"sdlc: .claude/sdlc.yaml is written for sdlc v99.0.0 and this is v{sdlc.__version__}, so these keys "
        "are ignored: `review_depth`, `worktrees.prune`. Update this sdlc to use them.\n"
    )

    write_config(tmp_path, "sdlc_version: 99.0.0\nfeatures_dir: features\n")
    quiet = load_twice(tmp_path)
    assert quiet.returncode == 0, quiet.stderr
    assert quiet.stderr == ""

    # Its own once-flag: the `gates` notice doesn't take its place.
    write_config(tmp_path, "gates:\n  - uv run pytest -q\nsdlc_version: 99.0.0\nreview_depth: deep\n")
    both = load_twice(tmp_path)
    assert both.returncode == 0, both.stderr
    assert both.stderr.count("no longer read") == 1
    assert both.stderr.count("these keys are ignored: `review_depth`") == 1


# R7
def test_the_result_holds_the_version_and_the_ignored_keys(tmp_path: Path):
    assert config.load(tmp_path)["sdlc_version"] is None
    write_config(tmp_path, "sdlc_version:\n")
    assert config.load(tmp_path)["sdlc_version"] is None
    write_config(tmp_path, "sdlc_version: 99.0.0\n")
    cfg = config.load(tmp_path)
    assert cfg["sdlc_version"] == "99.0.0"
    assert "ignored_keys" not in cfg
    write_config(tmp_path, "worktrees:\n  prune: true\nsdlc_version: 99.0.0\nreview_depth: deep\n")
    assert config.load(tmp_path)["ignored_keys"] == ["worktrees.prune", "review_depth"]
    write_config(tmp_path, "sdlc_version: 999999999.0.0\n")
    assert config.load(tmp_path)["sdlc_version"] == "999999999.0.0"


# R8
@pytest.mark.parametrize(
    "value",
    [
        "0.9",
        "v0.9.0",
        "1",
        "[0, 9, 0]",
        "0.9.0.1",
        "0.9.x",
        "' 0.9.0'",
        # A number has at most nine digits.
        "1234567890.0.0",
        "0.1234567890.0",
        "0.0.1234567890",
        pytest.param("9" * 5000 + ".0.0", id="thousands-of-digits"),
    ],
)
def test_a_malformed_sdlc_version_is_refused(tmp_path: Path, value: str):
    write_config(tmp_path, f"feature_dir: features\nsdlc_version: {value}\n")
    with pytest.raises(config.ConfigError, match="`sdlc_version` must be a version such as 0.9.0, not "):
        config.load(tmp_path)


# R12
def test_the_template_has_the_sdlc_version_setting_with_a_comment():
    lines = (ROOT / "templates" / "sdlc.yaml").read_text().splitlines()
    # Commented out: sdlc 0.7.0 and older refuse the key even when it is empty.
    assert not [line for line in lines if line.lstrip().startswith("sdlc_version")]
    assert "# sdlc_version: 0.8.0" in lines
    at = lines.index("# sdlc_version: 0.8.0")
    start = at
    while start > 0 and lines[start - 1].startswith("#"):
        start -= 1
    comment = " ".join(line.lstrip("# ") for line in lines[start:at])
    assert "An sdlc older than it ignores the keys it doesn't know" in comment
    assert "Needs sdlc 0.8.0 or later everywhere first" in comment
    assert "`sdlc hooks install`" in comment
    assert "`sdlc ci-workflow`'s output" in comment
