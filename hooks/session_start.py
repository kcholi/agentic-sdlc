#!/usr/bin/env python3
"""SessionStart hook. What it prints goes into Claude's context: the ticket, tier and stage."""

import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


def main() -> int:
    try:
        raw = sys.stdin.read()
        event = json.loads(raw) if raw.strip() else {}
        cwd = event.get("cwd") or os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()

        from sdlc import session

        text = session.summary(Path(cwd))
    except Exception as error:  # noqa: BLE001 - a broken hook must not break the session
        print(f"sdlc: the session-start hook failed. {type(error).__name__}: {error}")
        return 0
    if text:
        print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
