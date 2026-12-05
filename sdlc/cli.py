"""`sdlc <command>`: the exact steps that the skills and hooks rely on."""

from __future__ import annotations

import argparse
import datetime
import os
import re
import sys
from pathlib import Path

from sdlc import (
    accept,
    autopilot,
    build,
    bypass,
    commits,
    config,
    gate,
    githooks,
    history,
    lookup,
    prcheck,
    review,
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
    build.BuildError,
    review.ReviewError,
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
    text = session.summary(Path.cwd(), settings_notice=False)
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


def _scores(text: str | None) -> list[int] | None:
    """The rubric's three scores from `B,N,R`, or None when they weren't given."""
    if text is None:
        return None
    try:
        scores = [int(part) for part in text.split(",")]
    except ValueError:
        scores = []
    if not status.valid_scores(scores):
        raise UsageError(f"--scores is three numbers from 0 to 3, such as 1,2,1, not `{text}`")
    return scores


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
    data["scores"] = _scores(args.scores)
    data["autopilot"] = args.autopilot
    if args.autopilot and data["scores"] is None:
        raise UsageError("--autopilot needs --scores, the rubric's three scores")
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
    if worktree.branch_exists(root, branch):
        raise worktree.WorktreeError(f"the branch `{branch}` already exists")
    if args.base:
        base = args.base
    else:
        base, warning = worktree.start_point(root)
        if warning:
            print(warning, file=sys.stderr)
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


def _push_lines(root: Path) -> list[str]:
    """Git's pre-push lines: from stdin, or, when it is empty, from the variables that prek and
    pre-commit set instead. They pass no stdin, and only the first ref that has new commits."""
    lines = [line for line in sys.stdin.read().splitlines() if line.strip()]
    if lines:
        return lines
    local = os.environ.get("PRE_COMMIT_LOCAL_BRANCH")
    remote = os.environ.get("PRE_COMMIT_REMOTE_BRANCH")
    if not (local and remote):
        # Not a push: `pre-commit run --hook-stage pre-push` names no branches. CI checks a PR's
        # commits with `sdlc commit-check --range` instead.
        return []
    sha = (
        os.environ.get("PRE_COMMIT_TO_REF")
        or build.git(root, "rev-parse", "-q", "--verify", f"{local}^{{commit}}").stdout.strip()
    )
    if not sha:
        raise UsageError(f"the pushed ref `{local}` doesn't resolve to a commit, so the push can't be checked")
    # FROM_REF is the remote's old tip when the remote has the branch, and otherwise the parent of the
    # first new commit. Either way, the remote has everything it reaches, so it serves as the old tip.
    return [f"{local} {sha} {remote} {os.environ.get('PRE_COMMIT_FROM_REF') or commits.ZERO}"]


def cmd_pre_push(args: argparse.Namespace) -> int:
    root = _root()
    cfg = config.load(root)
    problems = []
    for line in _push_lines(root):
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
        if local_ref == "HEAD":
            # Git passes the local ref as typed: `HEAD:main` is a push of the current branch.
            local_ref = lookup.current_ref(root) or local_ref
        local_name = local_ref.removeprefix("refs/heads/") if local_ref.startswith("refs/heads/") else None
        if local_name is None and remote_name is None:
            continue
        ticket = lookup.ticket_from_branch(local_name, cfg["ticket_pattern"]) if local_name else None
        if remote_name is not None:
            remote_ticket = lookup.ticket_from_branch(remote_name, cfg["ticket_pattern"])
            if remote_ticket is None or remote_ref in commits.BASE_REFS:
                # A shared branch, such as `main` or `release`: its commits are for many tickets. A base
                # branch is shared even when a loose ticket_pattern matches its name.
                ticket = None
            elif cfg["require_ticket"]:
                if ticket and ticket != remote_ticket:
                    problems.append(
                        f"`{local_name}` is being pushed as `{remote_name}`: its commits are for "
                        f"{commits.ref_text(ticket)} and the branch is for "
                        f"{commits.ref_text(remote_ticket)}. Push it under a name for "
                        f"{commits.ref_text(ticket)}, or fix the footers and the branch name"
                    )
                    continue
                ticket = remote_ticket
        shas = commits.unpushed(root, local_sha, local_ref, remote_ref, old_tip=remote_sha)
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
    checks = list(args.check or [])
    legacy = config.load(root).get("legacy_gates", [])
    moving = not checks and bool(legacy) and not (root / githooks.CONFIG).is_file()
    try:
        print(githooks.install(root, legacy if moving else checks))
    finally:
        if moving and (root / githooks.CONFIG).is_file():
            print("checks: taken from `gates` in .claude/sdlc.yaml; remove the key now")
    return 0


def cmd_issue(args: argparse.Namespace) -> int:
    if args.action == "search" and not args.terms:
        raise UsageError("give the words to search the open issues for")
    if args.action == "view" and len(args.terms) != 1:
        raise UsageError("`issue view` takes one issue id")
    if args.action == "create" and args.terms:
        raise UsageError("`issue create` takes `--title` and `--body`, not words")
    if args.action == "create" and not args.title:
        raise UsageError("`issue create` needs `--title`")
    root = _root()
    remote = tracker.get(config.load(root), root)
    if args.action == "create":
        print(remote.create_issue(args.title, args.body or ""))
        return 0
    if args.action == "search":
        hits = remote.search_issues(" ".join(args.terms))
        print("\n".join(f"#{hit.id} {hit.title}" for hit in hits) or "no open issue matches")
        return 0
    issue = remote.get_issue(args.terms[0])
    print(f"id: {issue.id}\ntitle: {issue.title}\nstate: {issue.state}")
    print(f"labels: {', '.join(issue.labels) or 'none'}")
    print(f"\n{issue.body}")
    return 0


def cmd_labels(args: argparse.Namespace) -> int:
    root = _root()
    remote = tracker.get(config.load(root), root)
    if args.action == "ensure":
        remote.ensure_labels()
        print(f"labels: tier:0 to tier:{status.MAX_TIER} and one per stage are in place")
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
    data = accept.accept(root, folder, args.artifact, _today(), config.load(root), args.auto)
    print(f"accepted: {args.artifact} ({data['accepted'][args.artifact]['hash']})")
    print(f"stage: {data['stage']}")
    _sync_labels(root, data)
    return 0


def _mode(data: dict) -> str:
    return f"autopilot: {'on' if data['autopilot'] else 'off'}"


def cmd_autopilot(args: argparse.Namespace) -> int:
    """Switch the mode. It isn't committed: a commit above a red commit stops the batch's fold."""
    _, folder = _ticket_folder()
    data = status.load(folder)
    if args.mode == "on" and data["stage"] == "done":
        raise UsageError("the ticket is done, so there is nothing left to run")
    data["autopilot"] = args.mode == "on"
    status.save(folder, data)
    print(_mode(data))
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
    print(f"batch {args.batch} is green: the checks pass, and it is one commit "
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


RISKY_ACCEPTANCE = "autopilot accepted design.md, and the scores now call for the author."
SKILL_FOR = {"triage": "triage", "design": "design", "build": "build", "review": "ship"}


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
    if autopilot.needs_author(data):
        print(f"first: {RISKY_ACCEPTANCE} Show the author the design, "
              "and on their word run `sdlc accept design`.")  # fmt: skip
    _sync_labels(found.root, data)
    print(f"issue: {data['issue']}")
    print(f"tier: {data['tier']}")
    print(f"stage: {data['stage']}")
    print(_mode(data))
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
    has_summary = (folder / "summary.md").is_file()
    if data["tier"] != 0 and not has_summary:
        raise UsageError(f"summary.md isn't in {folder.name}/ yet. Write it first.")
    changed = status.mismatches(data, folder)
    if changed:
        names = ", ".join(f"{name}.md" for name in changed)
        raise UsageError(f"{names} changed since it was accepted. Accept it again first.")
    if autopilot.needs_author(data):
        raise UsageError(f"{RISKY_ACCEPTANCE} On their word, run `sdlc accept design`.")
    if build.has_working_commits(root):
        raise UsageError("the branch still has a working commit. Fold it with `sdlc tidy`.")
    dirty = review.uncommitted(root, folder)
    if dirty:
        raise UsageError(
            "commit the changes outside the ticket's folder first, or move them out of the working tree "
            f"if they aren't the ticket's: {', '.join(dirty)}. The checks run on the working tree, "
            "and only what is committed is pushed."
        )
    try:  # read before anything is written: a wrong path must not leave a ticket done and its PR a draft
        pr_body = Path(args.pr_body).read_text(encoding="utf-8") if args.pr_body else None
    except (OSError, UnicodeDecodeError) as error:
        raise UsageError(f"the PR body {args.pr_body} can't be read: {error}") from error
    branch = lookup.current_branch(root)
    # Before the review's check: a merge would show there as a changed diff, not as what it is.
    fold_base, lease = _prepare_fold(root, folder, cfg, branch, push=not args.no_push)
    if data["tier"] != 0:
        _check_review(root, folder, data)
    for note in build.run_checks(root):
        print(note, file=sys.stderr)

    names = ["summary.md", status.FILE]
    message = "docs: summary of the work\n" if has_summary else "docs: ship the tier-0 work\n"
    before = (folder / status.FILE).read_bytes()
    head = accept.head(root)
    status.set_stage(data, "done")
    try:
        status.save(folder, data)
        accept.commit(root, folder, names, message, data["issue"])
    except BaseException:
        # Else the ticket would be done with nothing committed or pushed, and shipping again refused.
        # HEAD moving doesn't show by itself that the commit was made: a hook or another session may have moved it.
        left = build.git(root, "status", "--porcelain", "--", str(folder / status.FILE))
        moved = accept.head(root) not in ("", head)
        if moved and left.returncode == 0 and not left.stdout:  # interrupted after the commit was made
            raise
        (folder / status.FILE).write_bytes(before)
        build.git(root, "reset", "-q", "--", *(str(folder / name) for name in names))
        raise
    folded = None
    # Ship's own tip, the only one the undo moves the branch from. None when a hook has put another commit
    # on top of ship's: then neither the fold nor the undo touch the branch.
    committed: str | None = accept.head(root)
    if build.git(root, "rev-list", "--parents", "-n", "1", str(committed)).stdout.split()[1:] != [head]:
        committed = None
        if fold_base is not None:
            print("sdlc: another commit is on top of ship's, so the fold is skipped.", file=sys.stderr)
            fold_base = None
    if fold_base is not None:
        try:
            folded = history.fold(root, folder, fold_base, history.docs_message(data))
        except BaseException as error:
            undone, why = _undo_ship(root, folder, branch, names, before, head, committed)
            if not isinstance(error, history.HistoryError):  # an interrupt: it goes on as one, after saying so
                if not undone:
                    print(
                        f"sdlc: the fold was interrupted, and the ship couldn't be undone ({why}). The ticket is at "
                        f"`done` and nothing was pushed. Push by hand with `--force-with-lease`, then set the PR's "
                        "description and mark it ready.",
                        file=sys.stderr,
                    )
                raise
            if not undone:
                raise UsageError(
                    f"the fold failed ({error}), and the ship's commit couldn't be undone ({why}). The ticket is "
                    f"at `done` and nothing was pushed. Run `git push -u origin refs/heads/{branch}`, then set the "
                    "PR's description and mark it ready."
                ) from error
            raise UsageError(
                f"the fold failed ({error}). The ship was undone: its commit is removed, the ticket is back at "
                "`review`, and nothing was pushed. Fix the cause, then run `sdlc ship` again."
            ) from error
        if folded is not None:
            committed = folded.new
            print(f"tidied: {folded.kept} code commit(s) kept, {folded.dropped} bookkeeping commit(s) folded "
                  f"into one; the old tip is {folded.old}")  # fmt: skip
    push = ["push", "-q", "-u", "origin", f"refs/heads/{branch}"]
    if folded is not None and lease:
        push.insert(3, f"--force-with-lease=refs/heads/{branch}:{lease}")
    manual = "git " + " ".join(arg for arg in push if arg != "-q")
    if args.no_push and folded is not None:
        print(f"the branch was folded, so push it with: {manual}")
    if not args.no_push:
        made = accept.head(root)  # before the push: a hook or another session may move HEAD during it
        pushed = build.git(root, *push)
        if pushed.returncode != 0:
            # A pre-push hook's report is on stdout, and git's own error on stderr.
            failure = "\n".join(text for text in (pushed.stdout.strip(), pushed.stderr.strip()) if text)
            failure = failure[-build.TAIL :]
            _settle_failed_push(root, folder, branch, names, before, head, made, committed, failure, manual)
            print(f"sdlc: the push reported a failure ({failure}), but the remote has the commit.", file=sys.stderr)
    try:
        remote = tracker.get(cfg, root)
        if pr_body is not None:
            remote.set_pr_body(branch, pr_body)
        remote.mark_ready(branch)
        remote.set_labels(data["issue"], data["tier"], data["stage"])
        print(f"pr: {remote.pr_url(branch)}")
    except tracker.TrackerError as error:
        print(f"sdlc: GitHub wasn't updated ({error}). Mark the PR ready by hand.",
              file=sys.stderr)  # fmt: skip
    if has_summary:
        print("shipped: the checks pass, the summary is committed, and the PR is ready for the author")
    else:
        print("shipped: the checks pass, and the PR is ready for the author")
    print(f"stage: {data['stage']}")
    return 0


def _landed(root: Path, branch: str, made: str) -> bool | None:
    """Whether the remote's branch holds the commit. None when that can't be told."""
    url = build.git(root, "remote", "get-url", "--push", "origin")
    if url.returncode != 0:
        return None
    ref = f"refs/heads/{branch}"
    listed = build.git(root, "ls-remote", url.stdout.strip(), ref)
    if listed.returncode != 0:
        return None
    # A pattern also matches refs that end with it, so take the exact one.
    tips = [line.split("\t")[0] for line in listed.stdout.splitlines() if line.endswith(f"\t{ref}")]
    if not tips:
        return False
    if tips[0] == made:
        return True
    # The tip that was listed, not FETCH_HEAD, which another fetch may rewrite.
    ancestor = build.git(root, "merge-base", "--is-ancestor", made, tips[0]).returncode
    if ancestor not in (0, 1):  # the tip isn't here yet
        build.git(root, "fetch", "-q", "--no-tags", "--no-recurse-submodules", url.stdout.strip(), ref)
        ancestor = build.git(root, "merge-base", "--is-ancestor", made, tips[0]).returncode
    return {0: True, 1: False}.get(ancestor)


def _remote_tip(root: Path, branch: str) -> str | None:
    """The sha of the branch on origin, or None when origin lacks it. Raises when origin can't be read."""
    url = build.git(root, "remote", "get-url", "--push", "origin")
    if url.returncode != 0:
        return None
    ref = f"refs/heads/{branch}"
    listed = build.git(root, "ls-remote", url.stdout.strip(), ref)
    if listed.returncode != 0:
        detail = listed.stderr.strip() or f"exit {listed.returncode}"
        raise UsageError(f"origin's branch couldn't be read, so the fold wasn't started: {detail}")
    tips = [line.split("\t")[0] for line in listed.stdout.splitlines() if line.endswith(f"\t{ref}")]
    return tips[0] if tips else None


def _prepare_fold(root: Path, folder: Path, cfg: dict, branch: str | None, push: bool) -> tuple[str | None, str | None]:
    """The base to fold against and the sha to lease the push on, checked before ship writes anything.

    The base is None when the fold is off or skipped. Refuses a branch that can't be folded, and a
    remote branch with commits this one lacks, which a forced push would overwrite.
    """
    if not cfg["ship_tidy"]:
        return None, None
    try:
        base = review.base(root)
    except review.ReviewError as error:
        print(f"sdlc: {error} The fold is skipped.", file=sys.stderr)
        return None, None
    try:
        history.check(root, base)
    except history.HistoryError as error:
        raise UsageError(f"the branch can't be folded: {error}") from error
    refused = _refused_by_pre_push(root, folder, base, branch, cfg)
    if refused:
        left = "pushed as it is" if push else "left as it is"
        print(
            "sdlc: the fold is skipped: the pre-push hook would judge the rebuilt commits again and refuse "
            f"this one: {refused}. The branch is {left}.",
            file=sys.stderr,
        )
        return None, None
    lease = None
    if not push:  # the tracking ref; origin only when there is none, and an unreadable origin isn't an error
        tracking = build.git(root, "rev-parse", "-q", "--verify", f"refs/remotes/origin/{branch}^{{commit}}")
        lease = tracking.stdout.strip() or None
        if lease is None:
            try:
                lease = _remote_tip(root, str(branch))
            except UsageError as error:
                print(f"sdlc: {error}. The push printed below has no lease sha: check origin first.", file=sys.stderr)
    else:
        lease = _remote_tip(root, str(branch))
    if lease is not None and build.git(root, "merge-base", "--is-ancestor", lease, "HEAD").returncode != 0:
        if build.git(root, "cat-file", "-e", f"{lease}^{{commit}}").returncode != 0:
            build.git(root, "fetch", "-q", "--no-tags", "origin", f"refs/heads/{branch}")
        subject = build.git(root, "log", "-1", "--format=%s", lease).stdout.strip()
        rel = folder.resolve().relative_to(Path(root).resolve()).as_posix()
        same = build.git(root, "diff", "--quiet", lease, "HEAD", "--", ".", f":(exclude){rel}").returncode == 0
        if subject == history.SUBJECT and same:
            raise UsageError(
                f"the remote's branch already holds a folded ship of this ticket ({lease[:7]}): an earlier push "
                f"landed. Move summary.md aside, run `git fetch origin` and `git reset --keep origin/{branch}`, "
                "then set the PR's description and mark it ready."
            )
        raise UsageError(
            f"the remote's branch has commits this one doesn't (its tip is {lease[:7]}): merge or rebase them "
            "first, then run `sdlc ship` again. A forced push would overwrite them. If an earlier `sdlc ship` "
            f"pushed it, its tip is `{history.SUBJECT}`: rebase this branch's newer commits onto it instead."
        )
    return base, lease


def _refused_by_pre_push(root: Path, folder: Path, base: str, branch: str | None, cfg: dict) -> str:
    """The first of the branch's commits that the fold keeps and the pre-push hook would refuse once rebuilt
    with a new sha. Empty when there is none. A commit already on the remote may never have been judged:
    one made on GitHub, say. Folder-only commits are dropped by the fold, so they aren't judged."""
    ticket = lookup.ticket_from_branch(branch, cfg["ticket_pattern"]) if branch else None
    rel = folder.resolve().relative_to(Path(root).resolve()).as_posix() + "/"
    for sha in commits.commits_in(root, "HEAD", "--not", base, *commits.base_refs(root)):
        changed = build.git(root, "diff-tree", "--no-commit-id", "--name-only", "-r", sha).stdout.split("\n")
        if all(path.startswith(rel) for path in changed if path):
            continue
        problems = commits.check_commit(root, sha, ticket, cfg)
        if problems:
            return problems[0]
    return ""


def _undo_ship(
    root: Path, folder: Path, branch: str, names: list[str], before: bytes, head: str, made: str | None
) -> tuple[bool, str]:
    """Move the branch from `made` back to `head`, put the status back and unstage ship's files.

    Returns whether it was undone, and why not. The branch is only ever moved from `made` to `head`.
    """
    path = folder / status.FILE
    undone, why = False, ""
    if lookup.current_branch(root) != branch:
        why = f"the checkout is no longer on {branch}"
    elif accept.head(root) == head:  # a hook or another session has removed it already
        path.write_bytes(before)
        undone = True
    elif made is None or accept.head(root) != made:
        why = "HEAD isn't ship's own commit on top of the one before it"
    else:
        done = path.read_bytes()
        try:
            path.write_bytes(before)  # first, so the ticket is never left at `done` without its commit
            moved = build.git(root, "update-ref", f"refs/heads/{branch}", head, made)
            undone, why = moved.returncode == 0, moved.stderr.strip()
        finally:
            if not undone and accept.head(root) != head:
                path.write_bytes(done)
    if undone:
        build.git(root, "reset", "-q", "--", *(str(folder / name) for name in names))
    return undone, why


def _settle_failed_push(
    root: Path,
    folder: Path,
    branch: str,
    names: list[str],
    before: bytes,
    head: str,
    made: str,
    ours: str | None,
    failure: str,
    manual: str,
) -> None:
    """Return if the push landed after all. Otherwise undo the ship and raise.

    A rejected push may need a change, and so the review stage: the ticket can't stay at `done`. `made` is
    the tip that was pushed. The branch is only ever moved from `ours`, the tip ship itself made, back to
    `head`, the one before it: a commit that a hook put on top is never removed.
    """
    landed = _landed(root, branch, made)
    if landed:
        return

    undone, why = _undo_ship(root, folder, branch, names, before, head, ours)
    if not undone:
        raise UsageError(
            f"the push failed ({failure}), and the ship's commit couldn't be undone ({why}). The ticket is at "
            f"`done` and the PR wasn't touched. Run `{manual}`, then set the PR's description and mark it ready."
        )
    unsure = (
        ""
        if landed is False
        else " Whether the remote has the commit couldn't be checked. If the next push is rejected as a "
        "non-fast-forward, look at the remote's branch first."
    )
    raise UsageError(
        f"the push failed ({failure}). The ship was undone: its commit is removed, the ticket is back at `review`, "
        f"and the PR wasn't touched. Fix the cause, then run `sdlc ship` again.{unsure}"
    )


REVIEWS = {1: "`/code-review medium`", 2: "`/code-review high`, then `/security-review`,"}


def _check_review(root: Path, folder: Path, data: dict) -> None:
    """Refuse unless the recorded review covers the branch's current diff. An empty one needs none."""
    current = review.patch_id(root, folder)
    if current is None:
        return
    if not data.get("reviewed_patch"):
        raise UsageError(
            f"the code review isn't recorded. Run {REVIEWS[data['tier']]} on the branch's diff, then `sdlc review`."
        )
    if data["reviewed_patch"] != current:
        raise UsageError(
            "the diff changed since the code review was recorded. Review the change, then run `sdlc review` again."
        )


def cmd_review(args: argparse.Namespace) -> int:
    root, folder = _ticket_folder()
    data = status.load(folder)
    if data["stage"] != "review":
        raise UsageError(f"the code review is recorded at the review stage, and the ticket is at `{data['stage']}`")
    dirty = review.uncommitted(root, folder)
    if dirty:
        raise UsageError(
            f"commit the changes outside the ticket's folder first: {', '.join(dirty)}. "
            "The review covers the committed diff."
        )
    ref = review.base(root)
    patch = review.patch_id(root, folder, ref)
    if patch is None:
        raise UsageError("the branch has no changes outside its folder to review")
    if data.get("reviewed_patch") == patch and review.is_committed(root, folder / status.FILE):
        print("already recorded: the diff hasn't changed since the last `sdlc review`")
    else:
        data["reviewed_patch"] = patch
        status.save(folder, data)
        accept.commit(root, folder, [status.FILE], "docs: record the code review\n", data["issue"])
    print(f"reviewed: {patch}")
    print(f"base: {ref}")
    return 0


def cmd_retier(args: argparse.Namespace) -> int:
    found = lookup.locate(Path.cwd())
    if found.folder is None:
        raise UsageError("this branch has no feature folder. Start the ticket with `sdlc start`.")
    data = status.load(found.folder)
    tiers.retier(data, args.tier, args.reason, lower=args.lower, scores=_scores(args.scores))
    status.save(found.folder, data)
    owed = tiers.owed(data, args.tier)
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


def cmd_pr_check(args: argparse.Namespace) -> int:
    root = _root()
    cfg = config.load(root)
    branch = args.branch
    if prcheck.exempt(cfg, branch):
        print(f"sdlc: branch `{branch}` is exempt from the ticket check")
        return 0
    try:
        body = Path(args.body_file).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as error:
        raise UsageError(f"can't read the PR's description from `{args.body_file}`: {error}") from error
    ticket = lookup.ticket_from_branch(branch, cfg["ticket_pattern"])
    issue = None
    if ticket is not None:
        try:
            issue = tracker.get(cfg, root).find_issue(ticket)
        except tracker.TrackerError as error:
            raise tracker.TrackerError(f"could not read issue #{ticket}: {error}") from error
    found = prcheck.problems(cfg, branch, body, issue, ticket)
    if found:
        print("sdlc: this PR can't merge as it is.", file=sys.stderr)
        for problem in found:
            print(f"  - {problem}", file=sys.stderr)
        return 1
    print(f"sdlc: PR check passed: #{issue.id} is open, has {prcheck.tier_of(issue)}, and this PR closes it.")
    return 0


TICKET_WORKFLOW = Path(__file__).resolve().parent.parent / "templates" / "ticket-check.yml"


def cmd_ci_workflow(args: argparse.Namespace) -> int:
    # Replaced literally: the template's `${{ ... }}` expressions must come through as they are.
    repository = githooks.HOOKS_REPO.removeprefix("https://github.com/").removesuffix(".git").strip("/")
    text = TICKET_WORKFLOW.read_text(encoding="utf-8")
    print(text.replace("{repository}", repository).replace("{rev}", githooks.REV), end="")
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
    sub.add_argument("--scores", help="the rubric's scores: blast radius, newness, reversibility, such as 1,2,1")
    sub.add_argument("--autopilot", action="store_true", help="run to a ready PR: the author's call")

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
    sub.add_argument("--check", action="append", help="a check command for a new hook config; repeatable")

    sub = add("issue", cmd_issue, "create or read a ticket")
    sub.add_argument("action", choices=["create", "view", "search"])
    sub.add_argument("terms", nargs="*", help="view: the issue's id; search: the words to search for")
    sub.add_argument("--title")
    sub.add_argument("--body")

    sub = add("labels", cmd_labels, "create the tier and stage labels, or sync a ticket's")
    sub.add_argument("action", choices=["ensure", "sync"])

    sub = add("accept", cmd_accept, "accept the design: one commit with its hash and a footer")
    sub.add_argument(
        "artifact", nargs="?", default="design", choices=[*status.ARTIFACTS, *status.LEGACY_ARTIFACTS],
        help="design, or a legacy document to accept again after a change",
    )  # fmt: skip

    sub.add_argument("--auto", action="store_true", help="autopilot's acceptance: refused unless the work is low-risk")

    sub = add("autopilot", cmd_autopilot, "switch autopilot for the ticket: the author's call")
    sub.add_argument("mode", choices=["on", "off"])

    sub = add("batch", cmd_batch, "a build batch: record red tests, or pass the checks and commit")
    sub.add_argument("action", choices=["red", "green"])
    sub.add_argument("--batch", type=int, required=True)
    sub.add_argument("--test", action="append", help="a command that runs one new test")
    sub.add_argument("--path", action="append", help="a test file to commit with the red batch")
    sub.add_argument("--message", help="the batch's commit message, in the conventional form")
    sub.add_argument("--last", action="store_true", help="the plan's last batch: move to review")

    sub = add("tidy", cmd_tidy, "fold unpushed working commits and changes into one commit")
    sub.add_argument("--message", required=True)

    add("next", cmd_next, "which skill carries the ticket on from its current stage")

    add("review", cmd_review, "record that the code review covered the branch's current diff")

    sub = add("ship", cmd_ship, "close the review stage: checks, summary, PR ready")
    sub.add_argument("--pr-body", help="a file with the PR's description")
    sub.add_argument("--no-push", action="store_true")

    sub = add("retier", cmd_retier, "change a started ticket's tier")
    sub.add_argument("--tier", type=int, required=True)
    sub.add_argument("--reason", required=True)
    sub.add_argument("--lower", action="store_true", help="allow a lower tier or score: the author's call")
    sub.add_argument("--scores", help="the rubric's new scores, such as 1,2,1; left out, the old ones are cleared")

    sub = add("pr-check", cmd_pr_check, "CI: the PR's branch names an open, tiered issue and the PR closes it")
    sub.add_argument("--branch", required=True, help="the PR's head branch")
    sub.add_argument("--body-file", required=True, help="a file with the PR's description")

    add("ci-workflow", cmd_ci_workflow, "print the CI workflow that runs pr-check, pinned to this plugin")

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
