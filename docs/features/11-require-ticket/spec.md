# Spec: Require a ticket: no source edits or pushes on a branch without an issue

Issue #11. As of 2026-11-14. Answers [intent.md](intent.md).

## Summary

A project can set `require_ticket: true` in `.claude/sdlc.yaml`. A branch then needs a ticket, which means its name starts with an id that matches `ticket_pattern` (for example `11-require-ticket`). On a branch without one, the edit gate refuses Claude's edits outside `open_paths`, the pre-push hook refuses to push the branch, the session-start message says so, and `sdlc start` refuses an issue that doesn't exist or is closed. The test is on the branch name alone, with no call to GitHub, except in `sdlc start`. With the setting off (the default), nothing changes. The intent (in [intent.md](intent.md)) is that a project can require all work to start from an issue, so that skipping the process by not opening one is not possible by accident. The CI check that a PR's branch names an open, tiered issue and that the PR closes it is a separate issue, #14.

## Existing pieces this relies on

These already exist. Tiers, stages and the accept flow are in [docs/design.md](../../design.md).

- **Ticket, issue, feature folder.** A *ticket* is a unit of work, identified by an id such as `11`. The *issue* is its record in the tracker, and the *feature folder* (`docs/features/<id>-<slug>/`) is its folder in the repository. Here a branch "has a ticket" only when its name starts with a ticket id; `99-foo` has one even if issue 99 doesn't exist.
- **Settings** in `.claude/sdlc.yaml`: `ticket_pattern` (a regular expression for the id at the start of a branch name; default `\d+`), `open_paths` (globs that may be edited before a ticket's plan is accepted; default `docs/**`), `breaking_paths` (globs whose commits must be marked breaking) and `tracker` (the issue tracker; only `github` has an implementation today).
- **Starting a ticket.** `/sdlc:triage <issue>` scores the issue and runs `sdlc start --ticket <ticket id> --slug <slug> --tier <tier>`, which makes the branch `<id>-<slug>` and, from tier 1, the feature folder. Tier 0 (docs and tooling) has a branch but no folder.
- **The edit gate** (`sdlc/gate.py`, run by `hooks/gate.py` before each of Claude's file edits). Until the ticket's plan is accepted (`sdlc accept`), it refuses an edit outside the feature folder and `open_paths`, unless a bypass is granted; after that it allows every edit. On a branch with no ticket, or a numbered branch with no feature folder, it allows every edit, and a path outside the repository root. This change alters the no-ticket case only.
- **Bypass.** The `/sdlc:bypass <reason>` skill, which only the author runs, calls `sdlc bypass --session ${CLAUDE_SESSION_ID}`. It writes a marker file named for that session under `.sdlc/bypass/` (never committed) and records the reason in the ticket's `status.yaml`. The gate, which gets the same session id from Claude, opens when it finds that marker. Today `sdlc bypass` refuses on a branch with no feature folder.
- **The pre-push hook** (`sdlc pre-push`, installed as git's `pre-push` hook by `/sdlc:init`). Git gives it a line per ref, `<local ref> <local sha> <remote ref> <remote sha>`. It checks the commit messages of the commits being pushed, collects the problems, and exits non-zero (so git refuses the push) if there are any.
- **The session-start message** (`hooks/session_start.py` calling `session.summary`). It runs when a Claude session opens, and its output goes into Claude's context: the ticket, tier and stage on a branch with a feature folder, with extra lines for a changed accepted document and for git hooks that are missing or stale (installed for another copy of the plugin), or a "can't read" line when the settings are bad. On a branch with no feature folder it prints nothing.
- **Finding the branch** (`lookup.locate`) returns the repository root, the branch name (`None` outside a repository or when git can't name it, `HEAD` when detached), the ticket id from `ticket_from_branch` (`None` when there is none) and the feature folder.

## Approach

**One predicate, three callers.** A new function in `sdlc/lookup.py` answers "does this branch lack a ticket that the project requires?":

```python
def lacks_ticket(cfg: dict, branch: str | None) -> bool
```

It is true only when all of these hold: `cfg["require_ticket"]` is on; `branch` is a name (not `None`, which means outside a repository, and not `HEAD`, which git reports for a detached head); `ticket_from_branch(branch, cfg["ticket_pattern"])` finds nothing; and the branch matches none of the globs in `cfg["exempt_branches"]`. Exempt globs are matched against the whole branch name with the existing `paths.matches_any`, so `release/*` covers `release/1.2` and `main` covers `main`. In these globs `*` stays inside one `/` segment and `**` crosses them, so `release/*` does not cover `release/1.2/rc`; that needs `release/**`. The ticket id must start the branch name and be followed by `-` or the end of the name, as `ticket_from_branch` already requires. So `11`, `11-fix-wheels` and `2024-cleanup` (under the default `\d+`) have a ticket, and `feature/11-foo`, `11_fix`, `11.x`, `11foo` and `2024cleanup` do not; refusing `11_fix` is intended. That follows from the name-only test.

Three places use it, so they cannot disagree:

1. **The edit gate** (`sdlc/gate.py`, `decide`). Today it returns "allowed" early when the branch has no ticket. When `lacks_ticket` is true, it instead judges the file: a path matching `open_paths`, or a granted bypass, passes; any other path is blocked, with a message that names the branch, says the project requires a ticket, and points at `/sdlc:triage`. The message also says that the settings file `.claude/sdlc.yaml` is under the same gate (it is not in `open_paths` by default), and that only the author can open the gate, with `/sdlc:bypass <reason>`. There is no special allowance for the settings file, so Claude cannot turn the setting off or widen `exempt_branches` for itself. Everything else in `decide` is untouched, so a numbered branch (including tier 0, which has no feature folder) behaves as it does now. `hooks/gate.py` already turns a blocked decision into exit 2 and prints the message, so it needs no change.
2. **The pre-push hook** (`sdlc/cli.py`, `cmd_pre_push`). For each ref line, it judges the remote ref, the name that lands on the server, and only when it is under `refs/heads/` (the prefix is stripped). If `lacks_ticket` is true for that name, it adds a problem naming the branch and pointing at `/sdlc:triage`. The local ref is not judged: `git push origin fix-wheels:11-foo` passes because the name that lands has a ticket, and `git push origin 11-foo:fix-wheels` is refused. This runs for any push to a branch, even when none of its commits fail the commit-message checks. `main` is judged like any other branch, so a project that turns the setting on without exempting `main` cannot push it; `skills/init` warns about this (see Skills below). A remote ref that is not under `refs/heads/` (a tag, `refs/for/...`) is not judged, and a deletion (local sha all zeros) is skipped, as today.

   What each ref line gets (the commit-message checks are the ones the hook runs today; they need a local branch ref, so they do not run when the local ref is a sha):

   | Local ref | Remote ref | Ticket check on the remote name | Commit-message checks |
   | --- | --- | --- | --- |
   | `refs/heads/fix-wheels` | `refs/heads/fix-wheels` | refused | run |
   | `refs/heads/fix-wheels` | `refs/heads/11-foo` | passes | run |
   | a sha or `HEAD~1` | `refs/heads/fix-wheels` | refused | not run |
   | any | `refs/tags/x`, `refs/for/main` | not judged | as today |
   | local sha all zeros (a deletion) | any | skipped | skipped |
3. **The session-start message** (`sdlc/session.py`, `summary`). When `lacks_ticket` is true for the current branch, it returns one line saying the branch has no ticket, that source edits are refused, and to run `/sdlc:triage`. When the branch has a ticket, the message is as it is now.

**Bypass on a branch with no ticket** (`sdlc/cli.py` `cmd_bypass`, `sdlc/bypass.py`). With the setting on, on a branch that `lacks_ticket` judges ticketless, `sdlc bypass` no longer refuses. It writes only the session marker, with the reason in it, and records nothing in `status.yaml`, since there is none. In every other case `sdlc bypass` is unchanged. Without this, the route that the refusal message names (`/sdlc:bypass`) would not work on the branches where the refusal happens. The `/sdlc:bypass` skill text (`skills/bypass/SKILL.md`), which today says the command appends the reason to the ticket's `status.yaml`, is updated to say that on a branch with no ticket it writes the marker only. The session id comes from Claude (`${CLAUDE_SESSION_ID}` for the skill, the hook event's `session_id` for the gate), so the command and the gate agree on the marker's name. This is the only route past a refusal that the spec adds: the refusal message does not tell the author to edit the settings file by hand.

**`sdlc start`** (`sdlc/cli.py`, `cmd_start`). When `require_ticket` is on, before it creates anything, it asks the tracker for the issue (`tracker.get(...).get_issue`, the call `sdlc issue view` already makes) and refuses if the issue's state is not `OPEN`. Any `TrackerError` (a missing issue, an unreachable or unauthenticated `gh`) is one refusal, `could not confirm that issue N is open: <the tracker's own message>`; the existing top-level handler in `sdlc/cli.py` already turns a `TrackerError` into an error exit, so `cmd_start` doesn't catch it. `tracker.get_issue` (in `sdlc/tracker.py`) also turns a response it can't read (invalid JSON, or no `state` field) into a `TrackerError`, so that case gets the same refusal. A number that belongs to a pull request is not specially handled: the check judges only the state it is given, and the CI check in #14 is where that belongs. The check runs before any branch or folder is made. Where the project's `tracker` has no implementation (today only `github` has one, so a Jira project with a `ticket_pattern` such as `[A-Z]+-\d+` has none), the check is skipped and `sdlc start` prints a one-line note that the ticket was not confirmed; the name-only checks still apply. With the setting off it makes no such call, as today.

**Settings** (`sdlc/config.py`, `templates/sdlc.yaml`). Two new keys: `require_ticket` (a boolean, default `false`) and `exempt_branches` (a list of globs, default empty). A non-boolean `require_ticket`, or an `exempt_branches` entry that is not a string (YAML reads `2024` as a number and `1.10` as 1.1, so converting could exempt the wrong branch), is a `ConfigError` naming the key, like the other bad values. `exempt_branches` is added to the list keys. The template carries both keys with a comment each.

**Skills.** `skills/init` asks whether to require a ticket and, if so, which branches are exempt, and writes the answers into `.claude/sdlc.yaml`. `skills/triage` gains a short note on what a "no ticket" refusal means and that triage is the way out.

**Set aside:**
- *Asking the tracker in the gate and the push hook.* It would catch a branch named `99-foo` for an issue that doesn't exist, but it adds a network call to every edit and push and blocks offline work. `sdlc start` is where a ticket is made, so the check is there.
- *Requiring a feature folder.* Tier 0 has no folder, so tier 0 work would be refused, against the intent.
- *A separate allow-list for ticketless branches.* `open_paths` already says what is editable before a plan; a second list would be a second place to keep in step.

## Requirements

- **R1.** `require_ticket` defaults to `false` and `exempt_branches` to an empty list. A `require_ticket` that is not a boolean, or an `exempt_branches` entry that is not a string, makes `config.load` raise `ConfigError` naming the key.
- **R2.** With `require_ticket` off, the gate's decisions, the pre-push hook's results, `sdlc start`'s behaviour (including making no tracker call) and the session-start message are the same as before this change, on every branch.
- **R3.** With it on, on a branch whose name has no ticket and is not exempt, the gate blocks an edit to a path that matches none of `open_paths`. The message names the branch and `/sdlc:triage`, and says that `.claude/sdlc.yaml` is also refused and that only the author can open the gate with `/sdlc:bypass`.
- **R4.** In the same case, an edit to a path matching `open_paths` is allowed.
- **R5.** In the same case, an edit is allowed when the session has a granted bypass (`/sdlc:bypass`).
- **R6.** The default branch gets no special treatment: `main` with no ticket is blocked as in R3, and is allowed only if `exempt_branches` matches it.
- **R7.** A branch matching a glob in `exempt_branches` is not blocked by the gate, not refused by the pre-push hook, and gets no session-start line.
- **R8.** A numbered branch is judged as it is today, whether or not it has a feature folder. In particular a tier 0 branch (numbered, no folder) is not blocked.
- **R9.** On a detached head (`HEAD`), outside a repository, or where the branch can't be found (a repository with no commits, or a git call that times out or fails), the gate does not block on account of a missing ticket.
- **R10.** With it on, `sdlc pre-push` fails when the remote ref of a pushed line is under `refs/heads/` and its branch name has no ticket and is not exempt. Its message names the branch and `/sdlc:triage`. This holds when the branch's commits are otherwise valid, and whatever the local ref is (a branch, a sha, `HEAD~1`). Pushing a tag or a ref outside `refs/heads/`, or deleting a branch, is not affected.
- **R11.** With it on and a tracker that has an implementation, `sdlc start --ticket N` (N is the ticket id, the issue number on GitHub) exits with an error, and creates no branch or folder, when ticket N is not `OPEN` or the tracker can't confirm it (a missing issue and an unreachable tracker are the same refusal, with the tracker's message). When ticket N is open, it proceeds as today. With a tracker that has no implementation, `sdlc start` skips the check, prints a one-line note, and proceeds as today.
- **R12.** With it on, on a branch without a ticket that is not exempt, the session-start message is a single line that names the branch, says source edits are refused, and names `/sdlc:triage`. This line is returned instead of any other, including the line about missing git hooks. On a numbered branch with no folder it still prints nothing.
- **R13.** `templates/sdlc.yaml` contains `require_ticket: false` and `exempt_branches: []`, each with a comment, and loads without error.
- **R14.** `skills/init` asks about both settings, explains the glob rule above (`*` does not cross `/`, `**` does), warns that `main` is refused on push unless it is exempted, says where they are written, and says that once the setting is on, the file can be edited on a branch with no ticket only after the author runs `/sdlc:bypass`; `skills/triage` says what a "no ticket" refusal means and points the author at triage as the remedy.
- **R15.** With it on, on a branch with no ticket that is not exempt, `sdlc bypass --reason <text>` succeeds, writes the marker for the session, and does not touch any `status.yaml`; the gate then allows edits in that session (R5). With it off, or on a branch that has a ticket, `sdlc bypass` behaves as today, including refusing when the branch has no feature folder.

## Failure handling

- A broken or unreadable settings file, or a `require_ticket` that is not a boolean: `lookup.locate` loads the settings before anything else and raises `ConfigError`. The gate and the session-start message already catch it, so `lacks_ticket` is never called and they behave as now (a warning, never a block). The pre-push hook and `sdlc start` already stop on a `ConfigError`, as they do today.
- The tracker is unreachable, `gh` fails, or the issue is missing, during `sdlc start` with the setting on: it refuses with the tracker's message and creates nothing. Starting a ticket offline therefore stops working while the setting is on. The author can retry or turn the setting off. It does not guess.
- A ticket number in the branch name for an issue that doesn't exist, on a branch that was not made by `sdlc start`: the gate and the push hook accept it, because they check the name only. The CI check split out in #14 covers that.
- A project with an unusual `ticket_pattern`: the predicate uses the same `ticket_from_branch` that the rest of the plugin uses, so it agrees with it.

## Testing

- Unit tests for `lookup.lacks_ticket`: setting off; setting on with numbered, unnumbered, `main`, exempt, nested-exempt (`release/1.2/rc` against `release/*` and against `release/**`), prefixed (`feature/11-x`), digit-led with a dash (`2024-cleanup`, ticketed), and without a dash or with another separator (`2024cleanup`, `11_fix`, ticketless), `HEAD` and `None` branches (R1, R2, R6, R7, R8, R9).
- Gate tests in `tests/test_gate.py`, on a temporary repository with each branch shape: block outside `open_paths`, allow inside, allow a path outside the repository root, allow with a bypass, allow on tier 0, setting off changes nothing (R2 to R9).
- A gate test that an edit to `.claude/sdlc.yaml` on a ticketless branch is blocked, that the message names `/sdlc:bypass`, and that it passes once a bypass is granted with `sdlc bypass` run on that branch (R3, R5, R15).
- Bypass tests: on a ticketless branch with the setting on, `sdlc bypass` writes a marker and no `status.yaml`; with the setting off, or with a numbered branch with no folder, it still refuses as today (R2, R15).
- A pre-push test that feeds ref lines on stdin: an unnumbered remote branch is refused, an exempt one passes, `fix-wheels:11-foo` passes and `11-foo:fix-wheels` is refused, a sha pushed to `refs/heads/fix-wheels` is refused and to `refs/heads/11-x` passes, a tag, a push to `refs/for/main` and a deletion are not judged, and the setting off changes nothing (R2, R7, R10).
- A `sdlc start` test with a fake tracker: with a tracker that has no implementation the check is skipped with a note and `start` proceeds; a closed issue, a tracker response that can't be read (the `get_issue` test), and a tracker that raises `TrackerError` (which stands for a missing issue and for an unreachable `gh`) are each refused with a non-zero exit and leave no branch or folder; an open issue proceeds; setting off makes no tracker call (R2, R11).
- Session tests for the line (with the git hooks installed and with them missing, so the line is the only output), the exempt case and the numbered-no-folder case (R12).
- Edge states for the gate (R9): a repository with no commits yet (git can't name the branch, so the lookup returns none and the gate allows the edit), and a linked worktree (the worktree's own top is the root used to match `open_paths`).
- Bad settings (R1 and Failure handling): `config.load` rejects `require_ticket: maybe` and `exempt_branches: [2024]` with a `ConfigError` naming the key; with the first of these on an unnumbered branch the gate warns and does not block, the session-start message prints its "can't read this project's state" line, and `sdlc pre-push` stops with the error.
- Defaults and template: `require_ticket` is false and `exempt_branches` empty when absent, and the template loads (R1, R13).
- Not tested automatically: the wording of the `init` and `triage` skills (R14). The plugin's skill text is checked by reading it in review, and by `tests/test_templates.py` only for structure.

## Out of scope

- The CI check (issue #14).
- Checking that the issue exists or is open in the gate or the push hook.
- A separate list of paths editable without a ticket.
- Changing what a ticketed branch does, or any tier or stage rule.

## Risks

- **Projects depend on the settings file.** Two new keys appear in `.claude/sdlc.yaml`. Both are optional. Separately from a bad value, an older plugin reading a file that has them would reject them as unknown keys (`config.load` raises on a key that is not a setting), and so the gate and the session-start message would warn and not check, while the pre-push hook and `sdlc start` would stop with the error. A project that turns the setting on must have the plugin updated first; the `init` skill says so.
- **A wrong refusal is costly.** If the predicate wrongly judges a branch ticketless, Claude's edits are blocked mid-work. The limits are `open_paths`, the bypass command (which also covers editing `.claude/sdlc.yaml`), and the exempt list. Bypass is the one route past a refusal, and `sdlc bypass` is the author's own command. A bad settings file still fails open.
- **A marker-only bypass leaves no committed record.** On a ticketless branch there is no feature folder to hold the reason, so it is kept only in the marker under `.sdlc/bypass/`, which is never committed. That bypass can edit `.claude/sdlc.yaml` and turn the setting off. This is accepted: the change to the settings file itself shows in git, and only the author can run `sdlc bypass`.
- **A failed branch lookup lets edits through silently.** If git times out or fails inside a repository, the branch is unknown and the gate allows the edit with no warning, so a refusal can vanish for that one edit. This is accepted: the gate fails open by design, and the pre-push hook still judges the branch name before anything leaves the machine.
- **Branches nobody names by hand.** Rebases and bisects leave a detached head, which R9 lets through. Tools that create branches with their own names (a release script) will be refused until the project exempts them; `init` asks about this.
- **Breaking paths.** The commits for `templates/**` and `skills/**` fall under the project's `breaking_paths`, so they must be marked breaking (`!` or a `BREAKING CHANGE:` footer) even though the change is additive and off by default.
- **How it is noticed.** The refusal message and the session-start line appear in the session at once; there is no silent failure.
- **How it is undone.** Set `require_ticket: false`, or revert the commits; no data is stored.
- **ADR.** This project has no ADR folder; its decisions live in `docs/design.md`. The decisions here (name-only test, `open_paths` as the allowance, empty exempt list) are recorded in this spec, and no ADR file is drafted. If the author wants one, it would be a new `docs/adr/` folder, which this ticket does not create.
