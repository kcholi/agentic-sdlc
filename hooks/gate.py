#!/usr/bin/env python3
"""PreToolUse hook for file edits. Exit 2 blocks the edit and gives Claude the reason.

Anything unexpected lets the edit through with a note on stderr: the gate must never stop work
because the gate itself is broken.
"""

import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


def main() -> int:
    try:
        event = json.loads(sys.stdin.read())
        tool_input = event.get("tool_input") or {}
        file_path = tool_input.get("file_path") or tool_input.get("notebook_path")
        if not file_path:
            print("sdlc gate: no file path in this edit, so it wasn't checked.", file=sys.stderr)
            return 0
        cwd = event.get("cwd") or os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()

        from sdlc import gate

        decision = gate.decide(Path(cwd), Path(file_path), event.get("session_id"))
    except Exception as error:  # noqa: BLE001 - fail open, whatever went wrong
        reason = f"{type(error).__name__}: {error}"
        print(f"sdlc gate: not checking this edit. {reason}", file=sys.stderr)
        return 0
    if decision.warning:
        print(decision.warning, file=sys.stderr)
    if decision.blocked:
        print(decision.message, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
