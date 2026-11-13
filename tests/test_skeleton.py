import json
from pathlib import Path

import sdlc

ROOT = Path(__file__).resolve().parent.parent


def test_plugin_manifest_names_the_plugin():
    manifest = json.loads((ROOT / ".claude-plugin" / "plugin.json").read_text())
    assert manifest["name"] == "sdlc"
    assert manifest["version"] == sdlc.__version__


def test_marketplace_lists_the_plugin_at_the_repo_root():
    market = json.loads((ROOT / ".claude-plugin" / "marketplace.json").read_text())
    assert [(p["name"], p["source"]) for p in market["plugins"]] == [("sdlc", "./")]
