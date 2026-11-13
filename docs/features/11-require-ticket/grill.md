# Grill: require-ticket

## Rounds

| Round | Stage | Reviewer | Status | Note |
| --- | --- | --- | --- | --- |
| 1 | grill-spec | zoom-out | ran | |
| 1 | grill-spec | naive-reader | ran | |
| 1 | grill-spec | critic | ran | |

## Branches

### G1 Is the testing and risks text heavier than the change needs?
- status: open
- severity: nit
- reviewer: zoom-out
- round: 1
- targets: spec.md Testing, Risks (ADR, How it is noticed, How it is undone)
- why: The design itself is right-sized and reuses existing helpers. The Risks section restates things other sections say: the 'How it is noticed' and 'How it is undone' bullets, and the long ADR paragraph.
- recommendation: Optionally trim those Risks bullets to one line each. No design change is needed.

### G2 What are open_paths, ticket_pattern, breaking_paths and "granted bypass" in this project?
- status: resolved
- severity: major
- reviewer: naive-reader
- round: 1
- targets: spec.md Summary, Approach item 1, R3-R5, Risks (Breaking paths)
- why: open_paths decides what is editable on a ticketless branch, but the spec never says what it contains or where it is defined. ticket_pattern, breaking_paths and "a granted bypass" (/sdlc:bypass) have the same problem. A newcomer cannot tell what R4 or the tests should allow.
- recommendation: Add a short list of the existing settings used here. For each, give a one-line meaning and a default, or link to where it is defined.
- stance: fix
- resolution: Added an 'Existing pieces this relies on' section defining ticket_pattern, open_paths, breaking_paths and the bypass.
- applied: yes

### G3 What is the "edit gate" today, and what does "returns allowed early when the branch has no ticket" mean?
- status: resolved
- severity: major
- reviewer: naive-reader
- round: 1
- targets: spec.md Approach item 1; R8
- why: The text goes from the current behaviour to the new behaviour without saying what decide does for numbered branches. It does not say what feature folder, tier 0, plan accepted or stages mean for the gate. "Judged as it is today" (R8) has no content in the text.
- recommendation: Add two or three sentences describing the gate existing decision flow. Define tier 0 and feature folder in passing.
- stance: fix
- resolution: The 'Existing pieces' section now describes the gate today: feature folder, stages, open paths, tier 0 and the no-ticket case.
- applied: yes

### G4 Which behaviour applies when the settings file is broken or the key is missing?
- status: resolved
- severity: major
- reviewer: naive-reader
- round: 1
- targets: spec.md Failure handling first bullet vs Risks first bullet
- why: The spec says that with a broken settings file the gate and session hook behave as now, but lacks_ticket needs cfg["require_ticket"]. It does not say what cfg is used when loading fails, so the fail-open path is not traceable. The Risks bullet about an older plugin rejecting unknown keys is a different failure and is not tied to this one.
- recommendation: State what the gate and session hook do when config.load raises, and whether lacks_ticket is skipped. Keep the older-plugin case separate.
- stance: fix
- resolution: Failure handling explains the ConfigError path; the older-plugin case is stated as a separate failure.
- applied: yes

### G5 What does sdlc start do, and what is --ticket N?
- status: resolved
- severity: major
- reviewer: naive-reader
- round: 1
- targets: spec.md Approach (sdlc start), R11
- why: sdlc start is called the place where a ticket is made. R11 introduces --ticket N with no explanation. "Creates no branch or folder" is stated without saying how start relates to /sdlc:triage, which the refusal messages point to. It is unclear which command creates the ticket and branch.
- recommendation: Say in one sentence what sdlc start does, how --ticket is used, and how it relates to /sdlc:triage.
- stance: fix
- resolution: Existing pieces now explains triage and sdlc start --ticket; R11 says N is the issue number.
- applied: yes

### G6 What is the CI check split out in #14, and what is the intent?
- status: resolved
- severity: nit
- reviewer: naive-reader
- round: 1
- targets: spec.md Failure handling third bullet; Out of scope; line 3
- why: #14 is mentioned as covering the nonexistent-issue case with no description of what it checks. The spec also depends on intent.md without restating it.
- recommendation: Give a one-line description of the #14 check. Restate the intent in a sentence or two in the Summary.
- resolution: The Summary restates the intent and says what #14 is.
- applied: yes

### G7 What does the pre-push hook receive, and what are "problems"?
- status: resolved
- severity: nit
- reviewer: naive-reader
- round: 1
- targets: spec.md Approach item 2; Testing
- why: The text assumes knowledge of git pre-push input and of how cmd_pre_push collects and reports problems. It also says "the commit-message checks" with no description of them.
- recommendation: Add a short note on the hook input and on how problems become a failure.
- resolution: Existing pieces describes the pre-push input and how problems become a refusal; the older-plugin risk now states what each caller does.
- applied: yes

### G8 Why is tier 0 a numbered branch with no folder, and what are tiers?
- status: resolved
- severity: nit
- reviewer: naive-reader
- round: 1
- targets: spec.md Set aside (Requiring a feature folder), R8
- why: "Tier 0 has no folder" is used as a reason with no explanation of tiers. CLAUDE.md mentions tiers only in passing.
- recommendation: Define tiers in a line, or link to docs/design.md.
- resolution: Existing pieces defines tiers and links the design doc.
- applied: yes

### G9 Can Claude turn the setting on at all, given the gate blocks edits to .claude/sdlc.yaml?
- status: resolved
- severity: major
- reviewer: critic
- round: 1
- targets: spec.md Approach Skills (init writes the answers), R3, R14, Risks (A wrong refusal)
- why: The settings file lives in .claude/, which is not under the default open_paths (docs/**). Once require_ticket is on, a session on main or any ticketless branch cannot edit .claude/sdlc.yaml, so it cannot change exempt_branches or turn the setting off. Re-running /sdlc:init hits the same refusal. The spec lists turning the setting off as a mitigation without saying how it gets past its own gate.
- recommendation: Say how the settings file is edited under the gate: the gate always allows .claude/sdlc.yaml, or init tells the author to edit it outside Claude, or the refusal message mentions the bypass. Add a test for whichever is chosen.
- stance: fix
- resolution: The refusal message and init say that .claude/sdlc.yaml is under the gate and only the author opens it with /sdlc:bypass; R3, R14, Risks and Testing updated.
- applied: yes

### G10 The gate fail-open on a bad settings file has no test, and neither do the new failure paths
- status: resolved
- severity: major
- reviewer: critic
- round: 1
- targets: spec.md Failure handling and Testing
- why: The spec promises that a broken settings file or a bad require_ticket value makes the gate and the session hook warn and not block, and that sdlc start refuses cleanly when gh is down. No listed test covers any of these. locate raises ConfigError before lacks_ticket runs, so a mistake in the ordering would block edits or crash.
- recommendation: Add tests: (a) the gate with an invalid require_ticket on an unnumbered branch gives a warning and no block; (b) the session hook gives its "can not read" line; (c) sdlc start with a tracker that raises TrackerError creates no branch or folder and exits non-zero; (d) pre-push with a bad config stops.
- stance: fix
- resolution: Failure tests for a bad require_ticket added to Testing (gate, session hook, pre-push); the start/TrackerError test came with G11.
- applied: yes

### G11 sdlc start cannot tell a missing issue from an unreachable tracker, and the OPEN check is underspecified
- status: resolved
- severity: major
- reviewer: critic
- round: 1
- targets: spec.md sdlc start paragraph, R11, Failure handling bullet 2
- why: tracker.get_issue runs gh issue view and raises TrackerError on any non-zero exit, so missing and unreachable look the same. The spec gives them different outcomes and tests only missing and closed. It does not say whether TrackerError is caught in cmd_start or left to the top-level handler. Offline sdlc start works today and will stop with the setting on.
- recommendation: Say that any TrackerError is one refusal with the underlying message, or say how the two are told apart. Say where the exception is caught. Add the test.
- stance: fix
- resolution: Any TrackerError is one refusal with the tracker's message, handled by the existing top-level handler; R11, Failure handling and Testing updated.
- applied: yes

### G12 Exempt-glob and branch-name edge cases are undefined
- status: resolved
- severity: major
- reviewer: critic
- round: 1
- targets: spec.md predicate paragraph, R6, R7
- why: paths.matches treats * as one path segment, so release/* does not exempt release/1.2/rc, and dependabot/* does not exempt dependabot/npm_and_yarn/foo. A branch like feature/11-foo is ticketless, because ticket_from_branch anchors at the start, and nothing says so. A numbered branch such as 2024-cleanup counts as ticketed. That is accepted by the name-only design but not stated.
- recommendation: State in the spec and in the init text that * does not cross / and ** does. Add predicate tests for a nested exempt name and for a prefixed branch such as feature/11-x.
- stance: fix
- resolution: The glob rule (* does not cross /), the start-of-name ticket rule and the init text are stated; predicate tests added.
- applied: yes

### G13 Pre-push judges only the local ref name and applies to every branch including main, with no stated outcome
- status: resolved
- severity: major
- reviewer: critic
- round: 1
- targets: spec.md Approach item 2, R10, R6
- why: The hook takes the name from local_ref. git push origin fix-wheels:11-foo is refused while git push origin 11-foo:fix-wheels is accepted. A project that sets require_ticket without exempting main cannot push main at all. The intent may allow this, but the first push after enabling will fail, so the spec should say so.
- recommendation: State which side (local or remote ref) is judged, and add a test for a mismatched refspec. Have init warn that main is refused until it is exempted, and test that.
- stance: fix
- resolution: Pre-push judges both the local and the remote name; main is judged like any branch and init warns; R10 and Testing updated.
- applied: yes

### G14 Edge states for the branch lookup are not tested or stated
- status: resolved
- severity: nit
- reviewer: critic
- round: 1
- targets: spec.md R9, predicate paragraph
- why: A freshly initialised repository with no commits makes git rev-parse --abbrev-ref HEAD fail, so the lookup returns None and fails open. In a linked worktree, the root used for open_paths is the worktree top. Neither is stated or tested.
- recommendation: Add an unborn-branch case and a worktree case to the gate tests, or note them as covered by R9.
- resolution: Testing lists the no-commits and linked-worktree cases for the gate.
- applied: yes

### G15 The session-start line replaces the hook-state line, and no test pins the exact output
- status: resolved
- severity: nit
- reviewer: critic
- round: 1
- targets: spec.md R12, session.summary
- why: For a ticketless branch the spec returns one line. For a numbered branch with a folder the output also carries the git-hooks warning, which a ticketless branch never shows. Single line can be tested two ways, for example when the config is also broken.
- recommendation: Say that the ticketless line is returned instead of any other line, and test it with the hooks not installed.
- resolution: R12 says the ticketless line replaces any other; the session test covers missing git hooks.
- applied: yes
