# Grill: pre-push-rebase

Grills plan.md and spec.md together.

## Rounds

| Round | Stage | Reviewer | Status | Note |
| --- | --- | --- | --- | --- |
| 1 | grill-plan | critic | ran | |
| 1 | grill-plan | readiness | ran | |
| 2 | grill-plan | critic | ran | |
| 2 | grill-plan | readiness | ran | |
| 3 | grill-plan | critic | ran | |
| 3 | grill-plan | readiness | ran | |

## Branches

### P1 The FETCH_HINT literal as written makes a 126-character line, which fails `uv run ruff check`
- status: resolved
- severity: nit
- reviewer: readiness
- round: 1
- targets: plan.md batch 1, Files, `sdlc/cli.py` new constant `FETCH_HINT`; pyproject.toml `[tool.ruff]`
- why: pyproject.toml sets `line-length = 120` and `select = ["E", ...]`, so E501 applies. `FETCH_HINT = " Commits that name another ticket may come from a branch that isn't fetched. Run `git fetch`, then push again."` on one line is 126 characters. `ruff format` doesn't split string literals, so the gate fails until the builder wraps the string by hand.
- recommendation: Write the constant as two implicitly joined string literals inside parentheses, so the builder doesn't hit a failing gate. The text stays the same.
- resolution: FETCH_HINT is now written in the plan as two string literals in parentheses, so no line passes 120 characters; the text is the same. The WRONG_TICKET constant's code span uses double backticks so its inner backticks render.
- applied: yes

### P2 No test shows that local `main` alone is a known ref for a branch already on the remote
- status: resolved
- severity: major
- reviewer: critic
- round: 1
- targets: plan.md batch 1, tests `test_pre_push_after_a_rebase_onto_main_passes` and `test_pre_push_after_merging_main_passes`; spec.md R1
- why: In both tests `m` is reachable from local `main` and also from `origin/main`, because each runs `remote(repo, "main", m)`. If `cmd_pre_push` dropped `*commits.base_refs(...)` from `known` for an already-pushed branch, every new test would still pass. The `origin/12-y` test only covers the remote-tracking part, and the old-tip part is covered by `test_pre_push_checks_only_what_the_remote_lacks`. So R1's "local `main` or `master`" clause has no test that would fail if it broke.
- recommendation: Add a test, or a variant of the rebase test, where `m` is on local `main` and no `origin/main` ref exists. The push from `old` to the rebased `HEAD` must return 0.
- stance: fix
- resolution: Added test_pre_push_after_a_rebase_onto_an_unfetched_local_main_passes to the plan: the rebase with no origin/main ref, so only local main knows main's commit. It joins the red tests. The spec's Testing section names the R1 tests.
- applied: yes

### P3 R4 is tested only after a rebase with a badly formed commit, not after a merge and not for an own commit naming the wrong ticket
- status: resolved
- severity: major
- reviewer: critic
- round: 1
- targets: plan.md batch 1, `test_pre_push_after_a_rebase_still_refuses_an_own_bad_commit`; spec.md R4, Testing "R4"
- why: R4 covers both R2 (rebase) and R3 (merge), and both kinds of own commit: badly formed, and wrong ticket. The plan has one test: a rebase plus a non-conventional commit. If the merge path skipped own commits after `main` was merged in, or if a wrong-ticket own commit got through once `main`'s other-ticket commits are left out, no test would fail. That second case is exactly the one the spec's "Set aside: skipping commits whose footer names another ticket" rejects. I rated this major rather than nit: the code path is shared today, but this test is the only guard against a later shortcut that filters by ticket.
- recommendation: After the merge, add an own commit with `Refs: #12` (or another wrong ticket). Assert a refusal that names that commit and doesn't contain `m[:7]`. Optionally also assert that the fetch hint appears.
- stance: fix
- resolution: Added test_pre_push_after_a_merge_still_refuses_an_own_wrong_ticket_commit to the plan: after a merge of main, an own commit with Refs: #12 is refused and named, main's commit isn't named, and the fetch hint ends the report. It joins the red tests. The spec's Testing line for R4 names both cases.
- applied: yes

### P4 Adding `--remotes` to every push lets one broken remote-tracking ref skip the whole check
- status: resolved
- severity: nit
- reviewer: critic
- round: 1
- targets: spec.md "Failure handling", bullet "`git rev-list` fails for another reason"; plan.md batch 1, the `cmd_pre_push` change
- why: Today a branch already on the remote runs `rev-list <old>..<new>`, which doesn't read any remote-tracking ref. After the change, every push passes `--remotes`. If any `refs/remotes/*` points at a missing object (for example after a gc in a partial clone, or a corrupt ref), `rev-list` fails, `commits._git` returns `""`, `commits_in` returns `[]`, and the hook passes having checked nothing. That is the same silent pass R5 removes for an unknown old tip. The spec calls this case "unchanged", but it now affects every push, not only first pushes.
- recommendation: Either state that this wider exposure is accepted, or have `cmd_pre_push` treat a failed `rev-list` as a refusal (or a warning) instead of an empty list.
- resolution: The spec's Failure handling now says that a broken remote-tracking ref makes rev-list fail and the hook check nothing, that this now reaches every push, and that it is accepted. No code change. Also a blank line after the plan's FETCH_HINT code block.
- applied: yes

### P5 Nothing tests that local `main` stays out of the known refs when `main` itself is pushed, and after this change that rule decides every ordinary push of `main`
- status: resolved
- severity: major
- reviewer: critic
- round: 2
- targets: spec.md R1 ("unless that is the ref being pushed") and Testing; plan.md batch 1 Tests (the R8 bullet); sdlc/commits.py `base_refs`
- why: Today a push of `refs/heads/main` with a known old tip uses `<old>..<new>`, so `base_refs` doesn't matter there. After the change, `known = ["--remotes", *base_refs(root, local_ref)]` applies to that push too. If `base_refs` stopped leaving out the pushed ref, for example through a refactor, or for `refs/heads/master` pushed while local `main` also holds its commits, `rev-list <new> --not refs/heads/main` would be empty. The hook would then pass every bad commit pushed to `main` while the whole suite stays green. No current test covers this. The two `main` tests (`test_pre_push_passes_an_exempt_branch`, `test_pre_push_judges_main_like_any_branch`) use ZERO as the old tip. The second one is also refused only by the branch-name check, not by a commit check.
- recommendation: Add a test. On `main`, with `remote(repo, "main", old)` set, add a commit `not conventional`, then push `refs/heads/main` from `old` to `HEAD`. Assert it returns 1 and stderr contains `not conventional`. The test passes before the change, so mark it as a guard, the way the R7 test is marked.
- stance: fix
- resolution: Added guard test test_pre_push_of_main_still_judges_its_new_commits to the plan: a push of main from a known old tip, with a non-conventional new commit, is refused. It passes before the change and is committed with the red tests but not run as red. The spec's Testing section names it under R1.
- applied: yes

### P6 The spec's stale-main failure handling says the hint follows, but a stale `main` commit with no `Refs:` footer gets no hint
- status: resolved
- severity: nit
- reviewer: critic
- round: 3
- targets: spec.md "Failure handling", the "Stale local `main`" bullet; plan.md batch 1, `cmd_pre_push`'s last line (the hint shows only when a problem contains `commits.WRONG_TICKET`)
- why: The bullet says `main`'s unfetched commits are "refused for their footers. R6 adds the fetch hint." That holds only when the footer names another ticket. A commit on `main` with no `Refs:` footer, for example one made on `main` itself, is refused with "no ticket: add the footer `Refs: #34`" (`commits.check`, sdlc/commits.py line 68). No hint follows, and the author is told to add their own ticket to a commit that isn't theirs. The intent only asks for the hint when the footer names a different ticket, so the behaviour is in scope as planned. The spec's sentence is what is wrong.
- recommendation: Narrow the bullet to say the hint follows only when a stale commit's footer names another ticket. Also say that a stale commit with no footer is refused as "no ticket" without the hint, and that this is accepted.
- resolution: The spec's 'Stale local main' bullet now says the fetch hint follows only when a refused commit's footer names another ticket, and that a stale commit with no footer is refused as 'no ticket' without the hint, which is accepted.
- applied: yes
