"""`sdlc <command>`: the exact steps that the skills and hooks rely on."""

from __future__ import annotations

import argparse
import datetime
import re
import sys
from pathlib import Path

from sdlc import (
    accept,
    build,
    bypass,
    commits,
    config,
    gate,
    githooks,
    grill,
    lookup,
    session,
    status,
    tiers,
    tracker,
    worktree,
)

SLUG = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
ERRORS = (
    status.StatusError,
    config.ConfigError,
    lookup.FolderError,
    bypass.BypassError,
    tiers.TierError,
    tracker.TrackerError,
    worktree.WorktreeError,
    githooks.HooksError,
    accept.AcceptError,
    grill.GrillError,
    build.BuildError,
)


class UsageError(ValueError):
    """The command was asked for something it can't do here."""


def _today() -> str:
    return datetime.date.today().isoformat()


def _root() -> Path:
    root = lookup.repo_root(Path.cwd())
    if root is None:
        raise UsageError("this is not a git repository")
    return root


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
        if found.config is not None and lookup.lacks_ticket(found.config, found.branch):
            bypass.grant_without_ticket(found.root, args.session, args.reason)
            print(
                "The gate is open for this session on a branch with no ticket. "
                f"The reason is kept only in .sdlc/bypass/: {args.reason.strip()}"
            )
            return 0
        raise bypass.BypassError("this branch has no feature folder, so there is no gate to open")
    bypass.grant(found.root, found.folder, args.session, args.reason, _today())
    print(f"The gate is open for this session. Recorded in {found.folder.name}/status.yaml: {args.reason.strip()}")
    return 0


def cmd_tier(args: argparse.Namespace) -> int:
    cfg = config.load(_root())
    result = tiers.apply_rules(args.rubric, args.path or [], args.needs_adr, cfg)
    print(f"tier: {result.tier}")
    print(f"rubric: {args.rubric}")
    for reason in result.raised_by:
        print(f"raised: {reason}")
    print(f"artifacts: {', '.join(tiers.artifacts_for(result.tier)) or 'none'}")
    print(f"stages: {', '.join(tiers.stages_for(result.tier))}")
    return 0


def cmd_start(args: argparse.Namespace) -> int:
    root = _root()
    cfg = config.load(root)
    if not re.fullmatch(cfg["ticket_pattern"], args.ticket):
        raise UsageError(f"`{args.ticket}` doesn't match this project's ticket_pattern, `{cfg['ticket_pattern']}`")
    if not SLUG.match(args.slug):
        raise UsageError(f"the slug `{args.slug}` must be lower-case words joined by `-`")
    existing = lookup.find_folder(root, cfg, args.ticket)
    if existing is not None:
        raise UsageError(f"ticket {args.ticket} already has a folder: {existing.name}")
    data = status.new(args.ticket, args.slug, args.tier, args.reason or [])
    if cfg["require_ticket"]:
        if cfg["tracker"] != "github":
            print(
                f"note: the tracker `{cfg['tracker']}` has no implementation, "
                f"so ticket {args.ticket} was not confirmed.",
                file=sys.stderr,
            )
        else:
            try:
                issue = tracker.get(cfg, root).get_issue(args.ticket)
            except tracker.TrackerError as error:
                raise tracker.TrackerError(f"could not confirm that issue {args.ticket} is open: {error}") from error
            if issue.state != "OPEN":
                raise UsageError(f"issue {args.ticket} is {issue.state.lower()}, not open")

    branch = f"{args.ticket}-{args.slug}"
    base = args.base or worktree.default_base(root)
    choice = worktree.decide(root, cfg)
    if choice.use_worktree:
        where = worktree.create(root, cfg, branch, base)
    else:
        worktree.create_branch(root, branch, base)
        where = root

    print(f"branch: {branch} (from {base})")
    if choice.use_worktree:
        print(f"worktree: {where} ({choice.reason}). The work happens there: open a session there.")
    else:
        print(f"checkout: {where} ({choice.reason})")
    folder = where / cfg["features_dir"] / branch
    folder.mkdir(parents=True)
    status.set_stage(data, tiers.next_stage(args.tier, "triage"))
    status.save(folder, data)
    print(f"folder: {folder}")
    print(f"stage: {data['stage']}")
    return 0


def cmd_commit_msg(args: argparse.Namespace) -> int:
    root = _root()
    cfg = config.load(root)
    branch = lookup.current_branch(root)
    ticket = lookup.ticket_from_branch(branch, cfg["ticket_pattern"]) if branch else None
    path = Path(args.file)
    original = path.read_text(encoding="utf-8")
    message = commits.add_refs(original, ticket)
    if message != original:
        path.write_text(message, encoding="utf-8")
    problems = commits.check(message, ticket, commits.staged_paths(root), cfg)
    if problems:
        print("sdlc: this commit message was refused.", file=sys.stderr)
        for problem in problems:
            print(f"  - {problem}", file=sys.stderr)
        print("  The form is `feat(scope): subject`, with footers after a blank line.",
              file=sys.stderr)  # fmt: skip
        return 1
    return 0


def _report(problems: list[str]) -> int:
    if not problems:
        return 0
    print("sdlc: these commits can't go as they are.", file=sys.stderr)
    for problem in problems:
        print(f"  - {problem}", file=sys.stderr)
    return 1


def cmd_commit_check(args: argparse.Namespace) -> int:
    root = _root()
    cfg = config.load(root)
    branch = args.branch or lookup.current_branch(root)
    ticket = lookup.ticket_from_branch(branch, cfg["ticket_pattern"]) if branch else None
    problems = []
    for sha in commits.commits_in(root, args.range):
        problems += commits.check_commit(root, sha, ticket, cfg, args.allow_working)
    return _report(problems)


FETCH_HINT = (
    "If a commit that names another ticket isn't yours, run `git fetch` and push again. If it is yours, fix its footer."
)


def cmd_pre_push(args: argparse.Namespace) -> int:
    root = _root()
    cfg = config.load(root)
    problems = []
    for line in sys.stdin.read().splitlines():
        parts = line.split()
        if len(parts) != 4:
            continue
        local_ref, local_sha, remote_ref, remote_sha = parts
        if local_sha == commits.ZERO:
            continue
        remote_name = None
        if remote_ref.startswith("refs/heads/"):
            remote_name = remote_ref[len("refs/heads/") :]
            if lookup.lacks_ticket(cfg, remote_name, head_is_detached=False):
                problems.append(
                    f"branch `{remote_name}` has no ticket, and this project requires one. "
                    "Start it with /sdlc:triage, or push it under a name that begins with "
                    "its ticket id"
                )
        if not local_ref.startswith("refs/heads/"):
            continue
        local_name = local_ref[len("refs/heads/") :]
        ticket = lookup.ticket_from_branch(local_name, cfg["ticket_pattern"])
        if cfg["require_ticket"] and remote_name is not None:
            remote_ticket = lookup.ticket_from_branch(remote_name, cfg["ticket_pattern"])
            if ticket and remote_ticket and ticket != remote_ticket:
                problems.append(
                    f"`{local_name}` is being pushed as `{remote_name}`: its commits are for "
                    f"{commits.ref_text(ticket)} and the branch is for "
                    f"{commits.ref_text(remote_ticket)}. Push it under a name for "
                    f"{commits.ref_text(ticket)}, or fix the footers and the branch name"
                )
                continue
            ticket = ticket or remote_ticket
        if remote_ref in commits.BASE_REFS:
            # A push to a base branch is judged as a push of that branch: its commits are for many tickets.
            ticket = None
        known = ["--remotes", *commits.base_refs(root, local_ref, remote_ref)]
        if remote_sha != commits.ZERO:
            known += ["--ignore-missing", remote_sha]
        shas = commits.commits_in(root, local_sha, "--not", *known)
        for sha in shas:
            problems += commits.check_commit(root, sha, ticket, cfg)
    code = _report(problems)
    if code != 0 and any(commits.WRONG_TICKET in problem for problem in problems):
        print(FETCH_HINT, file=sys.stderr)
    return code


def cmd_hooks(args: argparse.Namespace) -> int:
    root = _root()
    if args.action == "status":
        print(githooks.state(root))
        return 0
    folder = githooks.install(root)
    print(f"git hooks installed in {folder}: {', '.join(githooks.HOOKS)}")
    return 0


def cmd_issue(args: argparse.Namespace) -> int:
    root = _root()
    remote = tracker.get(config.load(root), root)
    if args.action == "create":
        print(remote.create_issue(args.title, args.body or ""))
        return 0
    issue = remote.get_issue(args.id)
    print(f"id: {issue.id}\ntitle: {issue.title}\nstate: {issue.state}")
    print(f"labels: {', '.join(issue.labels) or 'none'}")
    print(f"\n{issue.body}")
    return 0


def cmd_labels(args: argparse.Namespace) -> int:
    root = _root()
    remote = tracker.get(config.load(root), root)
    if args.action == "ensure":
        remote.ensure_labels()
        print("labels: tier:0 to tier:3 and one per stage are in place")
        return 0
    if args.action == "set":
        if args.issue is None or args.tier is None or args.stage is None:
            raise UsageError("`labels set` needs --issue, --tier and --stage")
        if args.stage not in status.STAGES:
            raise UsageError(f"`{args.stage}` is not a stage: {status.STAGES}")
        remote.set_labels(args.issue, args.tier, args.stage)
        print(f"labels: issue {args.issue} carries tier:{args.tier} and stage:{args.stage}")
        return 0
    found = lookup.locate(root)
    if found.folder is None:
        raise UsageError("this branch has no feature folder to sync labels from")
    data = status.load(found.folder)
    remote.set_labels(data["issue"], data["tier"], data["stage"])
    print(f"labels: issue {data['issue']} carries tier:{data['tier']} and stage:{data['stage']}")
    return 0


def _sync_labels(root: Path, data: dict) -> None:
    """Mirror the tier and stage on the ticket. The file is the truth, so a failure only warns."""
    try:
        remote = tracker.get(config.load(root), root)
        remote.set_labels(data["issue"], data["tier"], data["stage"])
    except tracker.TrackerError as error:
        print(f"sdlc: the labels weren't synced ({error}). /sdlc:next will try again.",
              file=sys.stderr)  # fmt: skip


def _ticket_folder() -> tuple[Path, Path]:
    found = lookup.locate(Path.cwd())
    if found.folder is None:
        raise UsageError("this branch has no feature folder. Start the ticket with /sdlc:triage.")
    return found.root, found.folder


def cmd_accept(args: argparse.Namespace) -> int:
    root, folder = _ticket_folder()
    data = accept.accept(root, folder, args.artifact, _today())
    print(f"accepted: {args.artifact} ({data['accepted'][args.artifact]['hash']})")
    print(f"stage: {data['stage']}")
    _sync_labels(root, data)
    return 0


def cmd_advance(args: argparse.Namespace) -> int:
    root, folder = _ticket_folder()
    data = accept.advance(root, folder)
    print(f"stage: {data['stage']}")
    _sync_labels(root, data)
    return 0


def _show(branch: grill.Branch) -> str:
    lines = [f"branch: {branch.id}", f"title: {branch.title}"]
    lines += [f"{key}: {value}" for key, value in branch.fields.items()]
    return "\n".join(lines)


def cmd_grill(args: argparse.Namespace) -> int:
    root, folder = _ticket_folder()
    data = status.load(folder)
    reviewers = grill.stage_reviewers(data)
    path = grill.record_path(folder, data["stage"])
    doc = grill.load(folder, data["stage"]) if path.is_file() else grill.new(folder, data)
    action = args.action

    if action == "next":
        step, what = grill.next_step(doc)
        if step == "round":
            print(f"start a round: `sdlc grill round`. Reviewers: {', '.join(reviewers)}")
        elif step == "reviewer":
            print(f"reviewer: {what}")
            print(f"round {doc.round} of {data['stage']}: run it, then record how it went")
        elif step == "branch":
            print(_show(doc.branch(what)))
        elif step == "nits":
            open_nits = [b for b in doc.branches if b.fields["status"] == "open" and b.fields["severity"] == "nit"]
            print("nits: " + ", ".join(b.id for b in open_nits))
            for branch in open_nits:
                print(f"  {branch.id} {branch.title}")
        else:
            print(f"done: round {doc.round} has nothing open")
        return 0
    if action == "show":
        print(_show(doc.branch(args.id)) if args.id else grill.dumps(doc), end="")
        if args.id:
            print()
        return 0
    if action == "counts":
        for key, value in grill.counts(doc).items():
            print(f"{key}: {', '.join(value) if isinstance(value, list) else value}")
        for reason in grill.blocking(doc):
            print(f"blocking: {reason}")
        return 0

    if action == "round":
        chosen = args.reviewers.split(",") if args.reviewers else reviewers
        number = grill.start_round(doc, data["stage"], chosen, extra=args.extra)
        print(f"round {number} of {data['stage']}: {', '.join(chosen)}")
    elif action == "reviewer":
        if args.status == "ran":
            grill.reviewer_ran(doc, args.id)
        elif args.status == "not-run":
            grill.reviewer_failed(doc, args.id, args.reason or "")
        else:
            grill.reviewer_deferred(doc, args.id, args.reason or "")
        print(f"reviewer: {args.id} is {args.status}")
    elif action == "add":
        needed = ("title", "severity", "reviewer", "targets", "why", "recommendation")
        missing = [name for name in needed if not getattr(args, name)]
        if missing:
            raise UsageError("`grill add` needs " + ", ".join(f"--{name}" for name in missing))
        branch = grill.add(
            doc, title=args.title, severity=args.severity, reviewer=args.reviewer,
            targets=args.targets, why=args.why, recommendation=args.recommendation,
            parent=args.parent,
        )  # fmt: skip
        print(f"added: {branch.id}")
    elif action == "stance":
        grill.set_stance(doc, args.id, args.stance or "", args.evidence)
        print(f"stance: {args.id} is {args.stance}")
    elif action == "resolve":
        grill.resolve(doc, args.id, args.resolution or "", applied=args.applied)
        print(f"resolved: {args.id}")
    elif action == "defer":
        grill.defer(doc, args.id, args.reason or "")
        print(f"deferred: {args.id}")
    elif action == "reject":
        grill.reject(doc, args.id, args.reason or "")
        print(f"rejected: {args.id}")
    elif action == "reopen":
        grill.reopen(doc, args.id, args.reason or "")
        print(f"reopened: {args.id}")
    elif action == "duplicate":
        if not args.of:
            raise UsageError("`grill duplicate <id>` needs --of <the branch that stays>")
        grill.duplicate(doc, args.id, of=args.of)
        print(f"duplicate: {args.id} is closed in favour of {args.of}")
    elif action == "decline-nits":
        print("declined: " + (", ".join(grill.decline_nits(doc)) or "none"))
    elif action == "apply":
        changed = [
            name for name in ("spec", "plan", "intent")
            if accept._git(root, "status", "--porcelain", "--", str(folder / f"{name}.md"))
        ]  # fmt: skip
        if not changed:
            raise UsageError(
                f"there is no change to a document in {folder.name}/ to apply for {args.id}. "
                "Edit the document first, or use `sdlc grill resolve` for a branch that needs none."
            )
        grill.resolve(doc, args.id, args.resolution or "", applied=True)
        grill.save(folder, doc, data["stage"])
        grill.sync(folder, doc, data)
        scope = data["stage"].removeprefix("grill-")
        scope = scope if scope in changed else changed[0]
        message = f"docs({scope}): grill fix {args.id}\n\nGrill: {args.id}\n"
        names = [f"{name}.md" for name in changed] + [path.name, status.FILE]
        accept._commit(root, folder, names, message, data["issue"])
        print(f"applied: {args.id}, in one commit with the footer `Grill: {args.id}`")
        return 0

    grill.save(folder, doc, data["stage"])
    grill.sync(folder, doc, data)
    return 0


def cmd_batch(args: argparse.Namespace) -> int:
    root, folder = _ticket_folder()
    if args.action == "red":
        if not args.test or not args.path:
            raise UsageError("`batch red` needs a --test command and a --path for each test file")
        paths = [str((Path.cwd() / path).resolve()) for path in args.path]
        build.red(root, folder, args.batch, args.test, paths)
        print(f"batch {args.batch} is red: {len(args.test)} test command(s) fail, as they should.")
        print("The tests are in a working commit. Write the code without editing them.")
        return 0
    if not args.message:
        raise UsageError("`batch green` needs --message, the commit message for the batch")
    notes, folded = build.green(root, folder, args.batch, args.message, config.load(root), last=args.last)
    for note in notes:
        print(note, file=sys.stderr)
    data = status.load(folder)
    print(f"batch {args.batch} is green: the gates pass, and it is one commit "
          f"({folded} working commit(s) folded in).")  # fmt: skip
    print(f"stage: {data['stage']}")
    if args.last:
        _sync_labels(root, data)
    return 0


def cmd_tidy(args: argparse.Namespace) -> int:
    root = _root()
    cfg = config.load(root)
    branch = lookup.current_branch(root)
    ticket = lookup.ticket_from_branch(branch, cfg["ticket_pattern"]) if branch else None
    folded = build.tidy(root, args.message, ticket, cfg)
    print(f"tidied: {folded} working commit(s) and the uncommitted changes are one commit")
    return 0


SKILL_FOR = {
    "triage": "triage", "intent": "brainstorm", "spec": "brainstorm", "plan": "brainstorm",
    "grill-spec": "grill", "grill-plan": "grill", "build": "build", "review": "ship",
}  # fmt: skip


def cmd_next(args: argparse.Namespace) -> int:
    found = lookup.locate(Path.cwd())
    if found.folder is None:
        print("stage: none (this branch has no ticket folder)")
        print("skill: sdlc:triage")
        return 0
    data = status.load(found.folder)
    if data["stage"] not in tiers.stages_for(data["tier"]):
        status.set_stage(data, tiers.next_stage(data["tier"], data["stage"]))
        status.save(found.folder, data)
    for name in status.mismatches(data, found.folder):
        print(f"first: {name}.md changed since it was accepted. Show the author the change, "
              f"and on their word run `sdlc accept {name}`.")  # fmt: skip
    _sync_labels(found.root, data)
    print(f"issue: {data['issue']}")
    print(f"tier: {data['tier']}")
    print(f"stage: {data['stage']}")
    skill = SKILL_FOR.get(data["stage"])
    print(f"skill: sdlc:{skill}" if skill else "skill: none (the ticket is done)")
    return 0


def cmd_ship(args: argparse.Namespace) -> int:
    root, folder = _ticket_folder()
    cfg = config.load(root)
    data = status.load(folder)
    if data["stage"] != "review":
        now = data["stage"]
        raise UsageError(f"shipping closes the review stage, and the ticket is at `{now}`")
    tier_zero = data["tier"] == 0
    if not tier_zero and not (folder / "summary.md").is_file():
        raise UsageError(f"summary.md isn't in {folder.name}/ yet. Write it first.")
    changed = status.mismatches(data, folder)
    if changed:
        names = ", ".join(f"{name}.md" for name in changed)
        raise UsageError(f"{names} changed since it was accepted. Accept it again first.")
    if build.has_working_commits(root):
        raise UsageError("the branch still has a working commit. Fold it with `sdlc tidy`.")
    for note in build.run_gates(root, cfg):
        print(note, file=sys.stderr)

    status.set_stage(data, "done")
    status.save(folder, data)
    message = "docs: ship the tier-0 work\n" if tier_zero else "docs: summary of the work\n"
    accept._commit(root, folder, ["summary.md", status.FILE], message, data["issue"])
    branch = lookup.current_branch(root)
    if not args.no_push:
        pushed = build._git(root, "push", "-q", "-u", "origin", branch)
        if pushed.returncode != 0:
            print(f"sdlc: the push failed ({pushed.stderr.strip()}). Push it by hand.",
                  file=sys.stderr)  # fmt: skip
    try:
        remote = tracker.get(cfg, root)
        if args.pr_body:
            remote.set_pr_body(branch, Path(args.pr_body).read_text(encoding="utf-8"))
        remote.mark_ready(branch)
        remote.set_labels(data["issue"], data["tier"], data["stage"])
        print(f"pr: {remote.pr_url(branch)}")
    except tracker.TrackerError as error:
        print(f"sdlc: GitHub wasn't updated ({error}). Mark the PR ready by hand.",
              file=sys.stderr)  # fmt: skip
    if tier_zero:
        print("shipped: the gates pass, and the PR is ready for the author")
    else:
        print("shipped: the gates pass, the summary is committed, and the PR is ready for the author")
    print(f"stage: {data['stage']}")
    return 0


def cmd_retier(args: argparse.Namespace) -> int:
    found = lookup.locate(Path.cwd())
    if found.folder is None:
        raise UsageError("this branch has no feature folder. Start the ticket with `sdlc start`.")
    data = status.load(found.folder)
    tiers.retier(data, args.tier, args.reason, lower=args.lower)
    status.save(found.folder, data)
    owed = [a for a in tiers.artifacts_for(args.tier) if a not in data["accepted"]]
    print(f"tier: {args.tier}")
    print(f"stage: {data['stage']}")
    print(f"owed: {', '.join(owed) or 'nothing'}")
    return 0


def cmd_pr(args: argparse.Namespace) -> int:
    root = _root()
    remote = tracker.get(config.load(root), root)
    branch = lookup.current_branch(root)
    base = args.base or worktree.default_base(root)
    print(remote.create_draft_pr(branch=branch, base=base, title=args.title, issue=args.issue))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="sdlc", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)

    def add(name: str, run, help_text: str) -> argparse.ArgumentParser:
        sub = commands.add_parser(name, help=help_text)
        sub.set_defaults(run=run)
        return sub

    add("status", cmd_status, "where the current branch's ticket stands")

    sub = add("gate", cmd_gate, "may this file be edited now? exit 2 if not")
    sub.add_argument("--file", required=True)
    sub.add_argument("--session")

    sub = add("bypass", cmd_bypass, "open the gate for one session")
    sub.add_argument("--session", required=True)
    sub.add_argument("--reason", required=True)

    sub = add("tier", cmd_tier, "apply the project's hard rules to the rubric's tier")
    sub.add_argument("--rubric", type=int, required=True)
    sub.add_argument("--path", action="append", help="a path the work will touch; repeatable")
    sub.add_argument("--needs-adr", action="store_true")

    sub = add("start", cmd_start, "make the branch (or worktree), the folder and status.yaml")
    sub.add_argument("--ticket", required=True)
    sub.add_argument("--slug", required=True)
    sub.add_argument("--tier", type=int, required=True)
    sub.add_argument("--reason", action="append", help="why this tier; repeatable")
    sub.add_argument("--base", help="the branch to start from; default main")

    sub = add("commit-msg", cmd_commit_msg, "git's commit-msg hook: add the ticket, then check")
    sub.add_argument("file")

    sub = add("commit-check", cmd_commit_check, "check every commit in a range")
    sub.add_argument("--range", required=True)
    sub.add_argument("--branch", help="take the ticket from this branch name, not the current one")
    sub.add_argument("--allow-working", action="store_true")

    sub = add("pre-push", cmd_pre_push, "git's pre-push hook: no working or malformed commits")
    sub.add_argument("ignored", nargs="*")

    sub = add("hooks", cmd_hooks, "install git's hooks, or say whether they are installed")
    sub.add_argument("action", choices=["install", "status"])

    sub = add("issue", cmd_issue, "create or read a ticket")
    sub.add_argument("action", choices=["create", "view"])
    sub.add_argument("id", nargs="?")
    sub.add_argument("--title")
    sub.add_argument("--body")

    sub = add("labels", cmd_labels, "create the tier and stage labels, or sync a ticket's")
    sub.add_argument("action", choices=["ensure", "sync", "set"])
    sub.add_argument("--issue")
    sub.add_argument("--tier", type=int)
    sub.add_argument("--stage")

    sub = add("accept", cmd_accept, "accept an artifact: one commit with its hash and a footer")
    sub.add_argument("artifact", choices=list(status.ARTIFACTS))

    add("advance", cmd_advance, "move a finished draft on to its grill")

    sub = add("grill", cmd_grill, "record and read a grill: rounds, reviewers, findings")
    sub.add_argument(
        "action",
        choices=["next", "show", "counts", "round", "reviewer", "add", "stance", "resolve",
                 "apply", "defer", "reject", "reopen", "duplicate", "decline-nits"],
    )  # fmt: skip
    sub.add_argument("id", nargs="?", help="a branch id such as P3.1, or a reviewer's name")
    sub.add_argument("--extra", action="store_true", help="a round past the third")
    sub.add_argument("--reviewers", help="override the round's reviewers, comma-separated")
    sub.add_argument("--status", choices=["ran", "not-run", "deferred"])
    sub.add_argument("--reason")
    sub.add_argument("--title")
    sub.add_argument("--severity", choices=list(grill.SEVERITIES))
    sub.add_argument("--reviewer")
    sub.add_argument("--targets")
    sub.add_argument("--why")
    sub.add_argument("--recommendation")
    sub.add_argument("--parent")
    sub.add_argument("--of", help="for `duplicate`: the branch that stays")
    sub.add_argument("--stance", choices=list(grill.STANCES))
    sub.add_argument("--evidence")
    sub.add_argument("--resolution")
    sub.add_argument("--applied", action="store_true")

    sub = add("batch", cmd_batch, "a build batch: record red tests, or pass the gates and commit")
    sub.add_argument("action", choices=["red", "green"])
    sub.add_argument("--batch", type=int, required=True)
    sub.add_argument("--test", action="append", help="a command that runs one new test")
    sub.add_argument("--path", action="append", help="a test file to commit with the red batch")
    sub.add_argument("--message", help="the batch's commit message, in the conventional form")
    sub.add_argument("--last", action="store_true", help="the plan's last batch: move to review")

    sub = add("tidy", cmd_tidy, "fold unpushed working commits and changes into one commit")
    sub.add_argument("--message", required=True)

    add("next", cmd_next, "which skill carries the ticket on from its current stage")

    sub = add("ship", cmd_ship, "close the review stage: gates, summary, PR ready")
    sub.add_argument("--pr-body", help="a file with the PR's description")
    sub.add_argument("--no-push", action="store_true")

    sub = add("retier", cmd_retier, "change a started ticket's tier")
    sub.add_argument("--tier", type=int, required=True)
    sub.add_argument("--reason", required=True)
    sub.add_argument("--lower", action="store_true", help="allow a lower tier: the author's call")

    sub = add("pr", cmd_pr, "open a draft PR for the current branch")
    sub.add_argument("--title", required=True)
    sub.add_argument("--issue", required=True)
    sub.add_argument("--base")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.run(args)
    except (*ERRORS, UsageError) as error:
        print(f"sdlc: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
