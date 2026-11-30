#!/usr/bin/env python3
"""Push `v<version>` when a push to main changes the version in `.claude-plugin/plugin.json` (#73).

Run by `.github/workflows/release.yml` with the push's `before` and `after` commits, in a checkout with all
history. A tag is never moved and the push is never forced. Every error exits 1 with nothing pushed.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys

MANIFEST = ".claude-plugin/plugin.json"
VERSION = re.compile(r"\d+\.\d+\.\d+")


class Failed(Exception):
    """An outcome that ends the run with exit 1."""


def _git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], capture_output=True, text=True)


def _version(commit: str) -> str:
    """The version in plugin.json at `commit`. Raises ValueError with the reason when it can't be read."""
    shown = _git("show", f"{commit}:{MANIFEST}")
    if shown.returncode != 0:
        raise ValueError("missing")
    try:
        data = json.loads(shown.stdout)
    except json.JSONDecodeError:
        raise ValueError("not JSON") from None
    if not isinstance(data, dict) or "version" not in data:
        raise ValueError("no version")
    return str(data["version"])


def _released_version(after: str) -> str:
    try:
        version = _version(after)
    except ValueError as error:
        raise Failed(f"plugin.json at {after}: {error}") from None
    if not VERSION.fullmatch(version):
        raise Failed(f'plugin.json at {after}: version "{version}" is not N.N.N')
    return version


def _previous_version(before: str) -> str | None:
    """The version at `before`, or None when it is unknown: all zeros, a commit not in the checkout (a force
    push), or no readable plugin.json with a version. Unknown counts as changed."""
    try:
        return _version(before)
    except ValueError:
        return None


def _remote_tag(remote: str, tag: str) -> str | None:
    """The commit `tag` names on `remote`, peeled when it is annotated, or None when it is absent."""
    listed = _git("ls-remote", "--tags", remote)
    if listed.returncode != 0:
        raise Failed(f"could not read tags from {remote}: {listed.stderr.strip()}")
    pairs = (line.split("\t", 1) for line in listed.stdout.splitlines() if "\t" in line)
    refs = {name: sha for sha, name in pairs}
    ref = f"refs/tags/{tag}"
    return refs.get(f"{ref}^{{}}") or refs.get(ref)


def release_tag(before: str, after: str, remote: str) -> str:
    """Tag `after` when the version changed, and return the line to print. Raises Failed otherwise."""
    version = _released_version(after)
    if _previous_version(before) == version:
        return f"version {version} unchanged; nothing to tag"
    tag = f"v{version}"
    tagged = _remote_tag(remote, tag)
    if tagged == after:
        return f"{tag} is already at {after}; nothing to do"
    if tagged is not None:
        if _git("merge-base", "--is-ancestor", tagged, after).returncode == 0:
            return f"{tag} is already at {tagged}, an ancestor of {after}; nothing to do"
        raise Failed(f"{tag} already exists at {tagged}, not {after}; a tag is never moved")
    pushed = _git("push", remote, f"{after}:refs/tags/{tag}")
    if pushed.returncode != 0:
        raise Failed(f"could not push {tag}: {pushed.stderr.strip()}")
    return f"tagged {tag} at {after}"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--before", required=True, help="the commit main was at before the push")
    parser.add_argument("--after", required=True, help="the commit the push left main at")
    parser.add_argument("--remote", default="origin")
    args = parser.parse_args(argv)
    try:
        print(release_tag(args.before, args.after, args.remote))
    except Failed as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
