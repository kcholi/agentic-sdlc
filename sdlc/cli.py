"""`sdlc <command>`: the exact steps that the skills and hooks rely on."""

from __future__ import annotations

import argparse
import datetime
import sys
from pathlib import Path

from sdlc import bypass, config, gate, lookup, session, status


def _today() -> str:
    return datetime.date.today().isoformat()


def cmd_status(args: argparse.Namespace) -> int:
    text = session.summary(Path.cwd())
    print(text or "sdlc: this branch has no ticket folder.")
    return 0


def cmd_gate(args: argparse.Namespace) -> int:
    decision = gate.decide(Path.cwd(), Path(args.file), args.session)
    if decision.warning:
        print(decision.warning, file=sys.stderr)
    if decision.blocked:
        print(decision.message, file=sys.stderr)
        return 2
    return 0


def cmd_bypass(args: argparse.Namespace) -> int:
    found = lookup.locate(Path.cwd())
    if found.folder is None:
        raise bypass.BypassError("this branch has no feature folder, so there is no gate to open")
    bypass.grant(found.root, found.folder, args.session, args.reason, _today())
    print(
        f"The gate is open for this session. Recorded in {found.folder.name}/status.yaml: "
        f"{args.reason.strip()}"
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="sdlc", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)

    commands.add_parser("status", help="where the current branch's ticket stands").set_defaults(
        run=cmd_status
    )

    gate_parser = commands.add_parser("gate", help="may this file be edited now? exit 2 if not")
    gate_parser.add_argument("--file", required=True)
    gate_parser.add_argument("--session")
    gate_parser.set_defaults(run=cmd_gate)

    bypass_parser = commands.add_parser("bypass", help="open the gate for one session")
    bypass_parser.add_argument("--session", required=True)
    bypass_parser.add_argument("--reason", required=True)
    bypass_parser.set_defaults(run=cmd_bypass)

    args = parser.parse_args(argv)
    try:
        return args.run(args)
    except (
        status.StatusError,
        config.ConfigError,
        lookup.FolderError,
        bypass.BypassError,
    ) as error:
        print(f"sdlc: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
