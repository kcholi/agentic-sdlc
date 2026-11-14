# Grill: require-ticket

## Rounds

| Round | Stage | Reviewer | Status | Note |
| --- | --- | --- | --- | --- |
| 1 | grill-spec | zoom-out | ran | |
| 1 | grill-spec | naive-reader | ran | |
| 1 | grill-spec | critic | ran | |
| 2 | grill-spec | zoom-out | ran | |
| 2 | grill-spec | naive-reader | ran | |
| 2 | grill-spec | critic | ran | |
| 3 | grill-spec | zoom-out | ran | |
| 3 | grill-spec | naive-reader | ran | |
| 3 | grill-spec | critic | ran | |
| 4 | grill-plan | zoom-out | ran | |
| 4 | grill-plan | critic | ran | |
| 4 | grill-plan | readiness | ran | |
| 5 | grill-plan | zoom-out | ran | |
| 5 | grill-plan | critic | ran | |
| 5 | grill-plan | readiness | ran | |

## Branches

### G1 Is the testing and risks text heavier than the change needs?
- status: rejected
- severity: nit
- reviewer: zoom-out
- round: 1
- targets: spec.md Testing, Risks (ADR, How it is noticed, How it is undone)
- why: The design itself is right-sized and reuses existing helpers. The Risks section restates things other sections say: the 'How it is noticed' and 'How it is undone' bullets, and the long ADR paragraph.
- recommendation: Optionally trim those Risks bullets to one line each. No design change is needed.
- stance: decline
- resolution: nit: declined with the others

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

### G16 Do the three bad-settings-file failure tests re-test behaviour this change does not touch?
- status: rejected
- severity: nit
- reviewer: zoom-out
- round: 2
- targets: spec.md Testing Failure tests bullet; Failure handling first bullet
- why: lookup.locate loads settings first and the gate, session hook and pre-push already catch ConfigError. The only new thing is that a non-boolean require_ticket raises it, which R1 and the config test cover. Three more end-to-end tests add little.
- recommendation: Keep the config test for require_ticket: maybe. Keep at most one integration test, on the gate. Drop the session and pre-push variants.
- stance: decline
- resolution: nit: declined with the others

### G17 Does the R14 init skill text carry too many obligations, with the glob rule duplicated?
- status: rejected
- severity: nit
- reviewer: zoom-out
- round: 2
- targets: spec.md R14; Approach exempt-glob paragraph
- why: R14 requires skills/init to explain the glob rule, warn about main, say where the settings are written, and explain the bypass. Its wording cannot be tested automatically, and the glob rule is already stated in the Approach.
- recommendation: Put the glob rule and the main warning in the exempt_branches comment in templates/sdlc.yaml, which R13 already tests. Have R14 say only that init asks about both settings and points at that comment.
- stance: decline
- resolution: nit: declined with the others

### G18 Do the new Summary sentences and the breaking_paths bullet add anything?
- status: rejected
- severity: nit
- reviewer: zoom-out
- round: 2
- targets: spec.md Summary (intent restatement and #14 sentence); Existing pieces, breaking_paths bullet
- why: The Summary restates the intent, which is a link away. The breaking_paths bullet defines a setting that only the Risks bullet on breaking paths uses, and that bullet defines it again in passing.
- recommendation: Cut the intent restatement and keep the one-line pointer to #14. Drop the breaking_paths bullet and leave the explanation in the Risks bullet.
- stance: decline
- resolution: nit: declined with the others

### G19 What does "open the gate" and "granted bypass" mean, and is it per session or per branch?
- status: resolved
- severity: major
- reviewer: naive-reader
- round: 2
- targets: spec.md Existing pieces Bypass bullet; R5; Risks (A wrong refusal is costly)
- why: Bypass opens the gate for the rest of the session, but the text never says how the gate learns a bypass was granted or where it is stored. R5 and Testing say the gate passes once a bypass is granted. A newcomer cannot build or fake that state in a test.
- recommendation: Say in one sentence what a granted bypass is (for example a marker file or a field) and how decide reads it.
- stance: fix
- resolution: Existing pieces defines the bypass marker and session scope; a new R15, an Approach paragraph and tests make sdlc bypass work, without a status.yaml record, on a ticketless branch. This also repairs the G9 route, which cmd_bypass would have refused.
- applied: yes

### G20 What is "the session-start message" and when does it run?
- status: resolved
- severity: major
- reviewer: naive-reader
- round: 2
- targets: spec.md Summary; Approach item 3; R12
- why: The session-start message, the session hook and summary are used for the same thing. Existing pieces never describes it. It does not say what it prints today, or what the line about missing git hooks is, which R12 says this change replaces. A newcomer cannot tell what the current behaviour is.
- recommendation: Add an Existing pieces bullet for the session hook: when it runs, what it prints today (including the missing-hooks line and the can not read this project state line), and use one name throughout.
- stance: fix
- resolution: Existing pieces describes the session-start message and what it prints today; the spec uses that one name.
- applied: yes

### G21 What are status.yaml stages and "plan accepted" in relation to this change?
- status: resolved
- severity: major
- reviewer: naive-reader
- round: 2
- targets: spec.md Existing pieces, edit gate bullet
- why: The gate bullet says edits are refused until the plan is accepted and that a ticket moves through stages, but not how a plan becomes accepted, or what the gate does for a numbered branch after acceptance. The new rule for ticketless branches never reaches an accepted state, and the text does not say so.
- recommendation: State in one line who or what marks the plan accepted. Say explicitly that ticketless branches have no stages, so the refusal lasts until a ticket is made.
- stance: fix
- resolution: The gate bullet says how a plan is accepted and that a ticketless branch has no stages, so its refusal lasts until triage or a bypass.
- applied: yes

### G22 Which branch is "the current branch" and how does the gate find it?
- status: resolved
- severity: nit
- reviewer: naive-reader
- round: 2
- targets: spec.md Approach item 1 and R9; Testing Edge states
- why: The text says git cannot name the branch so the lookup returns none. lookup.locate, ticket_from_branch and paths.matches_any are named as if known, but only ticket_from_branch gets a hint of what it does.
- recommendation: Add a line on what lookup.locate returns and what ticket_from_branch returns when there is no ticket.
- resolution: Existing pieces says what lookup.locate and ticket_from_branch return.
- applied: yes

### G23 What does init warn about, and what is /sdlc:init? There is also a dangling "the one above"
- status: resolved
- severity: nit
- reviewer: naive-reader
- round: 2
- targets: spec.md Approach item 2 (init warns about this); R14; Risks first bullet
- why: init warns about this appears in the pre-push section before skills/init is described, and /sdlc:init is mentioned only as what installs the hook. The Risks bullet says this is a separate failure from the one above, but there is no such one above in the Risks list.
- recommendation: Fix the dangling the one above reference. Point forward to the Skills paragraph where init is first mentioned.
- resolution: The init skill is described where first named and the dangling 'the one above' reference is reworded.
- applied: yes

### G24 Why does a numbered branch with no feature folder get no check?
- status: resolved
- severity: nit
- reviewer: naive-reader
- round: 2
- targets: spec.md Existing pieces, edit gate bullet; R8
- why: The claim that tier 0 is indistinguishable from a not-yet-started ticket is given without saying what such a branch may do. A reader does not see why allowing it is acceptable.
- recommendation: Say what the gate does today for a numbered branch with no folder (allows every edit), and that this change leaves it that way.
- resolution: The gate bullet says a numbered branch with no folder is allowed every edit and stays so.
- applied: yes

### G25 Can a ticketless remote name slip past pre-push when the pushed source is not a refs/heads/ ref?
- status: resolved
- severity: major
- reviewer: critic
- round: 2
- targets: spec.md Approach item 2 (cmd_pre_push), R10, Testing pre-push bullet; sdlc/cli.py lines 189-192
- why: The current loop does continue unless local_ref starts with refs/heads/. git push origin <sha>:refs/heads/fix-wheels gives a local ref that is not under refs/heads/, so the line is skipped before the remote name is judged. The spec says both names are judged and only tags and deletions are skipped, but not what happens here, how a name is taken from a remote ref outside refs/heads/ (refs/for/main, refs/tags/x), or for a local refs/heads/11-x pushed to such a ref.
- recommendation: State how the remote name is derived (strip refs/heads/; what to do with other prefixes). State that a refs/heads/ destination is judged even when the source is not a branch ref. Add a pre-push test for a sha-to-branch push.
- stance: fix
- resolution: Each ref under refs/heads/ is judged by its own name, a sha source is covered, other refs and deletions are skipped; R10 and Testing updated.
- applied: yes

### G26 Is a non-string entry in exempt_branches a ConfigError, or a crash?
- status: resolved
- severity: major
- reviewer: critic
- round: 2
- targets: spec.md Settings paragraph, R1, Failure handling first bullet
- why: R1 and the Settings paragraph validate only that require_ticket is a boolean. config.load only checks that a list key is a list. exempt_branches: [2024] parses as an int through yamlish, and paths._compile then fails on pattern.startswith with AttributeError, not ConfigError, inside lacks_ticket after locate has returned. The gate and session catch only ConfigError and FolderError, so the fail-open guarantee does not hold, and pre-push would crash with a traceback.
- recommendation: Require every exempt_branches entry to be a string and raise ConfigError naming the key if not. Add it to R1 and to the config tests. Alternatively say lacks_ticket coerces entries to str.
- stance: fix
- resolution: A non-string exempt_branches entry is a ConfigError naming the key; R1, Settings and the config tests say so.
- applied: yes

### G27 Does the sdlc start not-OPEN check handle a pull request number or an unexpected state value?
- status: resolved
- severity: major
- reviewer: critic
- round: 2
- targets: spec.md sdlc start paragraph, R11
- why: gh issue view N also resolves numbers that belong to PRs. The check is state != OPEN, so a PR number would pass and a project could start a ticket on a PR number. A KeyError or JSON error from raw["state"] in the tracker is not a TrackerError either, so it would escape the one-refusal handling.
- recommendation: Say whether PR numbers are accepted. State that any tracker failure to read the state is the same refusal. Add a test for a malformed tracker response.
- stance: fix
- resolution: get_issue turns an unreadable response into a TrackerError; PR numbers are stated as out of scope for start and left to #14; Testing adds the malformed-response case.
- applied: yes

### G28 Git failures that return None in a real repository fail open silently
- status: resolved
- severity: nit
- reviewer: critic
- round: 2
- targets: spec.md R9, Testing edge states
- why: lookup._git returns None on a timeout or OSError, and when git rev-parse fails in a repo with no commits. R9 covers outside a repository, but a git timeout inside one is also treated as no branch and fails open silently, so the refusal vanishes with no warning.
- recommendation: Say that a failed branch lookup in a repository is also treated as unknown and allowed, and test it, or accept it as a stated risk.
- resolution: R9 covers an unfindable branch; Risks accepts the silent fail-open and names the pre-push hook as the backstop.
- applied: yes

### G29 The sdlc start issue check and the spec wording assume GitHub numbers
- status: resolved
- severity: major
- reviewer: author
- round: 2
- targets: spec.md sdlc start paragraph, R11, wording of #N and issue number
- why: ticket_pattern allows Jira-style ids such as PROJ-123, but tracker.get only builds github. With require_ticket on, sdlc start would stop on tracker not built for a non-GitHub project, and the spec says issue number and #N throughout.
- recommendation: Run the issue check in sdlc start only when the tracker is built; otherwise skip it with a one-line note. Say ticket id instead of issue number.
- stance: fix
- resolution: sdlc start skips the issue check, with a note, when the tracker isn't built; R11 and Testing say so; wording uses ticket id.
- applied: yes

### G30 Is the pre-push judge-both-names logic worth its weight?
- status: resolved
- severity: major
- reviewer: zoom-out
- round: 3
- targets: spec.md Approach item 2 (pre-push), R10, the pre-push test bullet
- why: G13 and G25 grew a two-name check, a refs/heads/ prefix rule, and sha, HEAD~1 and refs/for/ cases. The name that matters for a push is the remote one, because that is what lands on the server. The local name adds a second judgement and a local-is-a-sha branch for little gain.
- recommendation: Judge only the remote ref, and only when it is under refs/heads/. That covers fix-wheels:11-foo, sha pushes and refs/for/ with one rule and about half the tests. Keep the local-name check only if a concrete bypass of the remote-only rule is named.
- stance: fix
- resolution: Pre-push judges only the remote ref, when under refs/heads/; R10 and the pre-push test rewritten.
- applied: yes

### G31 Is the new R15 bypass path on ticketless branches a new mechanism where a message change would do?
- status: resolved
- severity: major
- reviewer: zoom-out
- round: 3
- targets: spec.md Bypass on a branch with no ticket, R15, bypass tests
- why: It changes cmd_bypass and bypass.py to add a second mode, marker only with no status.yaml, only to make the .claude/sdlc.yaml and refusal-message route work. The author can already turn the setting off by editing the file directly, outside Claude gate.
- recommendation: Either accept R15 as the one change that makes the R3 message true, or drop it and cut the /sdlc:bypass promise from the R3 message and R14. Pick one, not both a bypass mode and a hand-edit route.
- stance: fix
- resolution: Bypass is the one route past a refusal: Risks drops the hand-edit mention and the bypass paragraph says so; R15 stays.
- applied: yes

### G32 The Existing pieces section is long and repeats the Approach
- status: resolved
- severity: major
- reviewer: zoom-out
- round: 3
- targets: spec.md Existing pieces this relies on (G2, G3, G5, G20, G21 additions)
- why: About 12 lines restate code behaviour: tier definitions, pre-push stdin format, the accept flow, what lookup returns. Several points repeat in Approach, R9, R12 and Failure handling. The spec carries a copy of the code behaviour that will drift.
- recommendation: Cut each bullet to the one sentence this change depends on, and link to docs/design.md and the source files for the rest. Drop the tier definition and the accept-flow narrative.
- stance: fix
- resolution: Existing pieces trimmed to one tight bullet per piece, with links to design.md; the tracker, bypass session id, stale hooks and sdlc accept are each one clause.
- applied: yes

### G33 Summary carries the intent restatement and the #14 note already in intent.md and Out of scope
- status: rejected
- severity: nit
- reviewer: zoom-out
- round: 3
- targets: spec.md Summary last two sentences (G6)
- why: The sentences duplicate intent.md and the Out of scope section.
- recommendation: Keep only a link to intent.md and a pointer to #14 in Out of scope.
- stance: decline
- resolution: nit: declined with the others

### G34 Are the extra test bullets for gate edge states and bad config duplicated?
- status: resolved
- severity: nit
- reviewer: zoom-out
- round: 3
- targets: spec.md Testing, Edge states, Failure tests, Config and template tests
- why: The bad require_ticket value is tested in the Failure tests bullet and again in the Config bullet. The no-commits and worktree cases test existing lookup behaviour this change does not alter.
- recommendation: Merge the bad-config checks into one bullet. Keep the no-commits case, because R9 names it. Drop the worktree test unless this change touches root handling.
- resolution: The bad-settings tests are merged into one bullet; the no-commits and worktree cases stay.
- applied: yes

### G35 Which ticket is meant: a name-prefix id, an issue, or a feature folder?
- status: resolved
- severity: major
- reviewer: naive-reader
- round: 3
- targets: spec.md Summary; Existing pieces edit gate bullet; Failure handling (99-foo)
- why: Ticket means a name-prefix id in the predicate, but elsewhere it means the issue, the feature folder, or the whole unit of work. On a branch like 99-foo with no issue the spec says the branch has a ticket for the gate. A newcomer cannot tell which meaning a test should check.
- recommendation: Define ticket once and say which sense applies where. Say that has a ticket in the predicate means only that the name begins with an id, and use issue and feature folder for the other two.
- stance: fix
- resolution: Existing pieces defines ticket, issue and feature folder, and says has a ticket means the name test only.
- applied: yes

### G36 What does pre-push do for ref lines whose local ref is not under refs/heads/?
- status: resolved
- severity: major
- reviewer: naive-reader
- round: 3
- targets: spec.md Approach item 2 and R10
- why: The rule is spread over several sentences. The text never says how the existing commit-message checks treat a sha local ref, or whether a deletion is skipped on the local sha alone. A newcomer cannot tell what the existing hook does for these inputs.
- recommendation: Add a short table of ref-line cases (local ref, remote ref, result). Say which of the existing checks still run when the local ref is a sha.
- stance: fix
- resolution: Approach item 2 has a table of ref-line cases and says which checks run when the local ref is a sha.
- applied: yes

### G37 What is a tracker, and what does built mean for one?
- status: resolved
- severity: nit
- reviewer: naive-reader
- round: 3
- targets: spec.md sdlc start paragraph; R11
- why: tracker is a settings key and tracker.get a call, but neither is described in Existing pieces. Built is used in an unusual sense.
- recommendation: Add an Existing pieces bullet for the tracker setting. Replace built with has an implementation.
- resolution: built is replaced with has an implementation, and Existing pieces says what the tracker setting is.
- applied: yes

### G38 Where does the bypass session id come from, and how do the CLI and the gate share it?
- status: resolved
- severity: nit
- reviewer: naive-reader
- round: 3
- targets: spec.md Existing pieces Bypass bullet; Approach bypass paragraph
- why: The text says the marker is for the current session id but not where the id comes from, or how sdlc bypass run from the CLI learns the id of Claude session. The new ticketless route depends on it.
- recommendation: Add one sentence on where the session id comes from and how the CLI and the gate share it.
- resolution: The bypass paragraph says where the session id comes from and adds skills/bypass/SKILL.md to the files that change.
- applied: yes

### G39 What are stale git hooks, and what does sdlc accept do?
- status: resolved
- severity: nit
- reviewer: naive-reader
- round: 3
- targets: spec.md Existing pieces session-start bullet and edit gate bullet
- why: Stale is never defined. sdlc accept is used as a known command, and its relation to the grill and to the accepted-document lines is not explained.
- recommendation: Give stale a short gloss. Add a line on sdlc accept and the accepted-document-changed check.
- resolution: The Existing pieces trim (G32) glosses stale hooks and sdlc accept; no further change.
- applied: yes

### G40 Is 11_foo or 2024cleanup ticketed? The spec description of starts with an id does not match ticket_from_branch
- status: resolved
- severity: major
- reviewer: critic
- round: 3
- targets: spec.md Approach predicate paragraph, Summary, Testing bullet 1; sdlc/lookup.py ticket_from_branch
- why: The real function is re.match("(pattern)(?:-/$)", branch), so the id must be followed by - or the end of the name. 11_fix, 11.x, 2024cleanup and 11foo have no ticket and would be refused on the gate and the push. The spec says any name that begins with a match has one, so a tester following it will expect 11_fix to pass.
- recommendation: State the delimiter rule (id, then - or end of name). Add 11_fix and 2024cleanup to the unit-test list as ticketless, and say the refusal for 11_fix is intended.
- stance: fix
- resolution: The delimiter rule is stated, 11_fix is stated as intentionally refused, and the predicate tests add 2024cleanup and 11_fix.
- applied: yes

### G41 Gate on a ticketless branch: what about a path outside the repository root?
- status: resolved
- severity: nit
- reviewer: critic
- round: 3
- targets: spec.md R3, Approach item 1; sdlc/gate.py decide
- why: The existing code allows any path not under the repo root (relative_to raises ValueError and decide returns Decision()). R3 says the gate blocks a path that matches none of open_paths, so an edit to ~/.claude/... matches none and two people would test it differently.
- recommendation: Say that paths outside the repository root stay allowed, and add one gate test for it.
- resolution: Testing adds a gate test for a path outside the repository root.
- applied: yes

### G42 Bypass on a ticketless branch leaves no committed record of the reason
- status: resolved
- severity: nit
- reviewer: critic
- round: 3
- targets: spec.md Bypass on a branch with no ticket, R15; sdlc/bypass.py grant
- why: Today bypass records the reason and date in the committed status.yaml. In the new case the reason goes only into the gitignored .sdlc/bypass marker. That case can edit .claude/sdlc.yaml and turn the setting off, and it leaves no trace in git. The spec gives no reason for dropping the audit record.
- recommendation: Say this is accepted and why: there is no ticket folder to hold the record, and the settings change itself shows in the commit.
- stance: fix
- resolution: Risks states the missing committed record as accepted, with the reason.
- applied: yes

### G43 Does /sdlc:init need a refresh path for existing settings files?
- status: resolved
- severity: nit
- reviewer: zoom-out
- round: 4
- targets: plan.md batch 8 step 3, Decisions 'Refreshing an existing project'
- why: R14 and the intent only ask that init asks about the two settings and writes the answers. Step 3 adds a second flow that detects a file with neither key, asks and patches it. No requirement asks for it.
- recommendation: Cut step 3 and the matching Decision. Steps 1 and 2 cover a project that runs init. Authors of existing files can add the keys by hand.
- resolution: Batch 8: the refresh path and its Decision are cut; the author adds the keys by hand
- applied: yes

### G44 Do the gate tests repeat the predicate tests from batch 2?
- status: rejected
- severity: nit
- reviewer: zoom-out
- round: 4
- targets: plan.md batch 3 tests (12 gate tests), against batch 2's lacks_ticket tests
- why: Batch 2 already covers main, an exempt branch, a numbered branch, HEAD and None against lacks_ticket. Batch 3 re-runs most of these through decide, which only adds the open-path check, the bypass check and the message.
- recommendation: Keep the gate-only tests: block message, open path, bypass, settings file, linked worktree, bad-config warning, hook exit code. Merge or drop those that only restate the predicate's branch shapes. Same for batches 5 and 6.
- stance: decline
- resolution: nit: declined with the others

### G45 Is tracker.has_implementation a new public helper with one caller?
- status: resolved
- severity: nit
- reviewer: zoom-out
- round: 4
- targets: plan.md batch 7 step 3
- why: tracker.get already raises TrackerError for any tracker other than github. A separate has_implementation(cfg) puts the 'github' check in two places and adds a note-and-skip branch to cmd_start.
- recommendation: Keep the skip, since the spec requires it, but make it one inline check in cmd_start, or a private _implemented used by get. Not a new public API.
- resolution: Batch 7: no public has_implementation; cmd_start checks cfg tracker inline
- applied: yes

### G46 Batch 4's marker refactor moves the session-id check after status.save
- status: resolved
- severity: major
- reviewer: readiness
- round: 4
- targets: plan.md batch 4 step 2; sdlc/bypass.py grant, _marker; tests/test_gate.py::test_a_bypass_refuses_a_session_id_that_is_not_a_plain_name
- why: Today grant calls _marker(root, session_id) first, which validates the session id before status.load and status.save. The plan has _write_marker hold the lines from marker = _marker(...) on, called after status.save. A bad session id would then raise after status.yaml already has the bypass entry. The existing test still passes, but 'refused leaves nothing' is lost.
- recommendation: Say that _write_marker takes the already-validated marker path. grant keeps marker = _marker(...) as its first line. grant_without_ticket calls _marker itself after the reason check.
- stance: fix
- resolution: Batch 4: _write_marker takes the validated marker path, grant keeps _marker first, grant_without_ticket calls _marker; added test_a_bad_session_id_changes_nothing
- applied: yes

### G47 Batch 8: init writes require_ticket: true before files the new gate and push check refuse on sdlc-init
- status: resolved
- severity: major
- reviewer: readiness
- round: 4
- targets: plan.md batch 8 steps 1-3; skills/init/SKILL.md steps 1, 4, 5, 6
- why: init makes the branch sdlc-init on the default branch, a name with no ticket. Step 4 writes .claude/sdlc.yaml. Steps 5 and 6 then write .github/..., REVIEW.md, .gitignore, AGENTS.md and CLAUDE.md, none in open_paths. With the setting on, the gate refuses them, and pre-push refuses the PR push unless sdlc-init is exempt. A refresh (step 1 skip to step 5) has the same trap. The plan doesn't say how to sequence it.
- recommendation: Decide it in the plan: init writes the two keys as the last settings edit, or tells the author to run /sdlc:bypass or add sdlc-init to exempt_branches first. State it in batch 8.
- stance: fix
- resolution: Batch 8: init writes the template with the rule off, turns it on as the last edit after step 6, and recommends sdlc-init for the exempt list
- applied: yes

### G48 Batch 8 step 3 (refresh path) doesn't say how it fits step 1's skip to step 5
- status: resolved
- severity: nit
- reviewer: readiness
- round: 4
- targets: plan.md batch 8 step 3; skills/init/SKILL.md step 1
- why: The existing text says a refresh skips to step 5 and never overwrites a file that exists. The plan adds a clause to ask questions 5 and 6 and edit the existing file, without saying where the questions are asked or that it is an exception. Step 1 names no replacement for 'Don't ask about anything else', and R14's 'says where they are written' has no explicit instruction.
- recommendation: Give the exact sentence to add or change in steps 1 and 3, and say the answers are written to .claude/sdlc.yaml.
- resolution: Mooted by cutting the refresh path (G43)
- applied: yes

### G49 Batch 7 says test_tracker.py is the only home of the fake gh, but test_build.py has its own
- status: rejected
- severity: nit
- reviewer: readiness
- round: 4
- targets: plan.md 'What was found' and batch 7 Files; tests/test_build.py lines 16-39
- why: tests/test_build.py defines its own module-level FAKE_GH and gh fixture, which overrides the conftest one, so the move won't break it. The plan's drift argument is already true, and it doesn't say to leave test_build.py alone.
- recommendation: Say test_build.py keeps its own fake. List the conftest.py imports the move needs (json, os, stat, pytest) and the test_tracker.py imports to keep.
- resolution: duplicate of G51

### G50 The get_issue unreadable-reply test does not isolate the no-state case
- status: resolved
- severity: major
- reviewer: critic
- round: 4
- targets: plan.md batch 7 tests (test_an_unreadable_issue_reply_is_a_tracker_error), step 3
- why: The spec says a reply with no state field must be a TrackerError. The plan tests only 'not json' and {}, and {} fails on raw['number'] first. A reply such as {"number":34,"title":"t"} is never exercised, nor is JSON null or a list (TypeError path). If the wrap were narrowed, state handling could break with all tests passing.
- recommendation: Add cases for a reply with every field but state, and for a JSON list or null. Say the expected message in each.
- stance: fix
- resolution: Batch 7: the unreadable-reply test is parametrised over five replies, including one with no state, null and a list
- applied: yes

### G51 Batch 7 moves a fake gh that exists in two files and ignores the second
- status: resolved
- severity: major
- reviewer: critic
- round: 4
- targets: plan.md 'What was found' (test helpers) and batch 7 files and step 1
- why: tests/test_build.py defines its own FAKE_GH and gh fixture, different from the one in tests/test_tracker.py (no issue view branch, no FAKE_GH_FAIL). The plan says the fake lives in test_tracker.py. A conftest gh fixture is silently shadowed in test_build.py, so the two diverge, the drift the Decisions section says the move avoids. The fake also hard-codes issue 34, so start --ticket with another number would be confirmed against the wrong number unnoticed.
- recommendation: State that test_build.py keeps its own fake (or is consolidated), and have the shared fake echo the requested number, or say the tests use 34 on purpose.
- stance: fix
- resolution: Batch 7: test_build.py keeps its own fake, conftest imports listed, tests use issue 34 on purpose
- applied: yes

### G52 'Batches 2 to 7 can each be reverted alone' is false for batch 2
- status: resolved
- severity: nit
- reviewer: critic
- round: 4
- targets: plan.md How to revert
- why: Batches 3, 4, 5 and 6 all call lookup.lacks_ticket, so reverting batch 2 alone leaves them failing. Batch 3 also leaves batch 4's cmd_bypass branch reachable only when the gate it opens is gone.
- recommendation: Say only that reverse order is safe, or list the dependencies (3 to 6 depend on 2, and all depend on 1).
- resolution: How to revert lists the dependencies between batches
- applied: yes

### G53 Spec edge cases with no named test
- status: resolved
- severity: nit
- reviewer: critic
- round: 4
- targets: plan.md batches 3, 5 and 6 (R9, R10, R12)
- why: R9 names a git call that times out or fails, but only None and HEAD are tested. R10 says the local ref can be HEAD~1, but only a sha is tested. R12 asks for the session line with git hooks installed and missing, but only missing is planned.
- recommendation: Add a HEAD:refs/heads/fix-wheels pre-push line and a session-start run with hooks installed. Note that R9's failure case is covered by the None unit test, or add a gate test that stubs current_branch.
- resolution: Batches 5 and 6 test HEAD~1 and HEAD as local refs and session start with hooks installed; Decisions notes R9's failed-git case
- applied: yes

### G54 Does the revert section need a full dependency list?
- status: resolved
- severity: nit
- reviewer: zoom-out
- round: 5
- targets: plan.md How to revert, Revert the change
- why: The grill rewrote one sentence into a batch-by-batch dependency map. It is only a rationale, the action stays revert 8 to 1, and the claim that batches 8 and 7 revert alone must be kept true as the plan changes.
- recommendation: Cut it to 'Revert the eight commits in reverse order, 8 to 1.' Keep the After a revert paragraph.
- resolution: How to revert is cut to revert 8 to 1
- applied: yes

### G55 Is the 'A git call that fails' decision entry worth keeping?
- status: resolved
- severity: nit
- reviewer: zoom-out
- round: 5
- targets: plan.md Decisions, A git call that fails
- why: It records a non-decision, no separate stub test, and restates what batch 2 and batch 3 already test.
- recommendation: Drop the entry. If it must stay, move it to one line in the batch 2 tests.
- resolution: The git-call Decision entry is dropped
- applied: yes

### G56 Is the HEAD~1 and HEAD repetition in the pre-push sha test needed?
- status: resolved
- severity: nit
- reviewer: zoom-out
- round: 5
- targets: plan.md batch 5, test_pre_push_judges_a_sha_pushed_to_a_branch
- why: The remote name alone decides the result (R10), so repeating the assertions for each spelling of the local ref mostly retests one rule.
- recommendation: Keep the HEAD case, the real git push origin HEAD:x form. Drop HEAD~1.
- resolution: HEAD~1 is dropped from the pre-push sha test, HEAD stays
- applied: yes

### G57 Batch 7 says json, os and stat are still used in test_tracker.py after the move, but they won't be
- status: resolved
- severity: nit
- reviewer: readiness
- round: 5
- targets: plan.md batch 7, tests/test_tracker.py line about json, os and stat
- why: In tests/test_tracker.py, json is used only in FAKE_GH and the gh fixture's calls(). os is used only there and in the fake. stat is used only in the fixture. After the fixture moves all three are unused and ruff will flag them. pytest and Path stay in use.
- recommendation: Say the three imports are removed with the fixture (pytest, Path, config and tracker stay), instead of 'check'.
- resolution: Batch 7 says the three imports go with the fixture
- applied: yes

### G58 Batch 8 adds a step after step 6 of init but doesn't say the report step is renumbered
- status: resolved
- severity: nit
- reviewer: readiness
- round: 5
- targets: plan.md batch 8 step 2; skills/init/SKILL.md steps 1 to 7
- why: 'Add a new step after step 6' collides with the existing step 7, Report. 'Step 7 then says the rule is on' could mean either.
- recommendation: Say the new step is 7, Report becomes 8, and the line about the rule being on and the first push of sdlc-init goes in the Report step.
- resolution: Batch 8: the new init step is 7 and Report is 8
- applied: yes

### G59 R14's 'says where they are written' isn't in batch 8's wording for init
- status: resolved
- severity: nit
- reviewer: readiness
- round: 5
- targets: plan.md batch 8 step 1, against spec.md R14
- why: The question text covers the glob rule, main, the settings-file gate and the plugin update. It never says the answers are written to .claude/sdlc.yaml.
- recommendation: Add to question 5 or to the report step: the answers are written to .claude/sdlc.yaml.
- resolution: Batch 8: the Report step says the answers are written to .claude/sdlc.yaml
- applied: yes

### G60 The jira start test in batch 7 doesn't give --tier or --slug
- status: resolved
- severity: nit
- reviewer: readiness
- round: 5
- targets: plan.md batch 7 tests, test_start_skips_the_check_for_a_tracker_with_no_implementation
- why: cmd_start requires a slug and a tier. The plan gives only --ticket PROJ-12, and the branch name and whether a folder is made depend on them.
- recommendation: Give them, for example --slug x --tier 0, matching the other start tests.
- resolution: Batch 7: the jira start test gives --slug x --tier 0
- applied: yes

### G61 Pre-push test for 11-foo pushed to fix-wheels would pass even if the remote name were never judged
- status: resolved
- severity: major
- reviewer: critic
- round: 5
- targets: plan.md batch 5, test_pre_push_judges_the_remote_name (and the refs/heads/11-foo local-ref cases)
- why: The fixture commit is 'feat: a thing' with no Refs footer. commits.check (commits.py lines 64-72) reports 'no ticket: add the footer' for a local branch 11-foo, which has ticket 11, so refs/heads/11-foo to refs/heads/fix-wheels exits 1 for the commit-message reason. The test cannot tell a working remote-name check from a missing one, which is the case the spec calls out (11-foo:fix-wheels is refused).
- recommendation: Give the commit on 11-foo a Refs: #11 footer, or assert that stderr names fix-wheels and /sdlc:triage. Do the same wherever a test expects exit 1 and the local branch is numbered.
- stance: fix
- resolution: Batch 5: numbered local branches get a Refs footer on the commit, and every exit-1 case asserts the stderr names the remote branch and /sdlc:triage
- applied: yes

### G62 A state that is JSON null or not text gets past get_issue and crashes cmd_start with a traceback
- status: resolved
- severity: nit
- reviewer: critic
- round: 5
- targets: plan.md batch 7 steps 3 and 4, and test_an_unreadable_issue_reply_is_a_tracker_error
- why: With reply {"number":34,"title":"t","state":null,"labels":[]}, raw['state'] is read without error, so no TrackerError is raised. In cmd_start None != 'OPEN' is true, so issue.state.lower() raises AttributeError, which cli.ERRORS doesn't catch. No branch or folder is made, so it is only noisy.
- recommendation: In get_issue require raw['state'] to be a str and raise the same TrackerError otherwise. Add a state:null case to the parametrised test.
- resolution: Batch 7: get_issue requires state to be text; the unreadable-reply test has a state:null case
- applied: yes
