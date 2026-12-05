# Make the git helpers that cli.py borrows public

Issue #76, tier 2.

## Why and what

See #76. `sdlc/cli.py` is the only module in `sdlc/` that calls another module's private names. It calls `accept._head` 5 times, `accept._commit` twice, `build._git` 11 times and `commits._git` once. Two tests patch `accept._commit`, in `tests/test_autopilot.py` and `tests/test_build.py`, and one test patches `build._git`, in `tests/test_build.py`. This was found by walking the AST of every module in `sdlc/`.

The outcome: those helpers are public where they already live, `cli.py` calls only public names, and a test fails if any module in `sdlc/` names a private attribute of another.

Non-goals:

- The other private `_git` helpers in `accept`, `lookup`, `worktree` and `githooks`. Each is called only by its own module, and they differ in what they return and how they fail. Merging them into one is a separate change.
- `commits.py` doesn't change. `commits._git` stays private (D2).
- No command's behaviour or output changes. The existing tests of `ship`, `review`, `accept` and the pre-push hook pin that.
- Private names reached through `getattr` with a string are not looked for. No module does this today.

## Design

### Interfaces that change

```python
# sdlc/accept.py
def head(root: Path) -> str:
    """The current commit, or an empty string on a branch with none. It never raises for a git error."""


def commit(root: Path, folder: Path, names: list[str], message: str, ticket: str) -> None:
    """Stage and commit the named files of the folder that exist, with the ticket's footer."""


# sdlc/build.py
def git(root: Path, *args: str) -> subprocess.CompletedProcess[str]:
    """Run git in root. It never raises for a git error; output that isn't UTF-8 is replaced."""
```

These are the bodies of today's `accept._head`, `accept._commit` and `build._git`, renamed. The private names are removed, with no aliases left behind. Inside their own modules, the callers use the new names. `accept.accept` has a local named `head`, which would shadow the function, so the local becomes `before_head`: `before_head = head(root)`, and later `if head(root) not in ("", before_head)`. `accept.accept` calls `commit` and `head` as module globals, so a test that patches `accept.commit` still reaches the call in `accept.accept`. In the same way, a patch of `build.git` reaches every call in `cli.py`.

`cli.py` calls `accept.head`, `accept.commit` and `build.git`. Where `_push_lines` resolves the pushed branch, `commits._git(root, "rev-parse", "-q", "--verify", ...)` becomes `build.git(root, "rev-parse", "-q", "--verify", ...).stdout.strip()`. `rev-parse -q --verify` prints nothing on stdout when the ref doesn't resolve, so both forms give `""` there. The `doesn't resolve` error is raised as before.

The tests that patch `accept._commit` and `build._git` patch `accept.commit` and `build.git` instead.

### The layout test

A test in `tests/test_skeleton.py` parses each `sdlc/*.py` file with `ast` and reports each place where it names a private attribute of another module in the package. A private name starts with `_` and isn't a dunder (`__x__`), so `__x` is private. The package's modules are the stems of `sdlc/*.py`, and the package itself, `sdlc/__init__.py`, counts as one of them. Imports count wherever they appear, in a function as well as at the top of the file. These forms count:

- `<alias>._name`, where `<alias>` is bound in that file to a package module, by `from sdlc import x`, `from sdlc import x as y`, `from . import x`, `from sdlc.y import x`, or `import sdlc.x as y`;
- `sdlc.x._name`, after `import sdlc`, `import sdlc.x` or `import sdlc as s` (as `s.x._name`), and a module reached through another's attribute, such as `accept.commits._git`;
- `from sdlc.x import _name` and `from .x import _name`;
- the package's own private names: `from sdlc import _name` and `sdlc._name`.

A module's own private names, dunders such as `sdlc.__version__`, and attributes of names that aren't package modules (such as `subprocess`) don't count. On failure, the test names each place as `<file>:<line> <module>.<name>`, with the line of the name itself in a multi-line import. Names are bound per file, not per scope, and an imported name that shares a module's name is taken for that module, so a local or a function such as `accept.accept` can be reported in error. That fails loudly, never silently. A private attribute of a class imported from another module is not looked for.

The checker is a function in the test file. It takes a module's source, the module's own name and the set of package module names, and returns the places it found as `(line, "<module>.<name>")`. A second test runs it on small sources, so that a checker that finds nothing can't pass unnoticed.

### How it fails

There is no new runtime path. If the build misses a caller, the call raises `AttributeError` and the existing tests of that command fail. A file in `sdlc/` that doesn't parse makes the layout test fail, and so does the rest of the suite.

## Decisions

- **D1 (autopilot).** The helpers are made public where they live, not moved to a new shared git module. The issue allows either. A new module would also be called by protected modules (`accept`), so it would have to join `protected_paths`, as `markdown.py` did in #67 (D6). Merging the four other `_git` helpers that differ in how they fail is a separate change (Non-goals).
- **D2 (autopilot).** `cli.py`'s one call to `commits._git` becomes a call to `build.git`, and `commits._git` stays private. The alternative is a second public `git`, in `commits`, that returns a `str` and swallows errors, while `build.git` returns a `CompletedProcess`. Two public functions with the same name that act differently invite the wrong one. The call is a `rev-parse -q --verify`, for which both forms give the same result.
- **D3 (autopilot).** The checker reads the AST, not the text with a regular expression. A regular expression would match names in strings and comments, and can't tell a package module from another name.

## Behaviour

- **R1.** `accept.head` and `accept.commit` act as `_head` and `_commit` do today, and `accept` has no attribute `_head` or `_commit`, alias or otherwise. A patch of `accept.commit` reaches the call inside `accept.accept` and the calls in `cli.py`.
- **R2.** `build.git` acts as `_git` does today, and `build` has no attribute `_git`. A patch of `build.git` reaches the calls in `cli.py`.
- **R3.** `cli.py` names no private attribute of another module. `sdlc ship`, `sdlc review`, `sdlc accept` and the pre-push hook act as before. That includes a pushed ref named in `PRE_COMMIT_LOCAL_BRANCH` that doesn't resolve, which is still refused with the same message.
- **R4.** No module in `sdlc/` names another package module's private attribute, in either form of the layout test. If one does, the test fails and names each place.
- **R5.** The checker finds each counted form and nothing else:
  - `from sdlc import accept` then `accept._head(r)`: found, as `accept._head`.
  - `from sdlc import build as b` then `b._git(r)`: found, as `build._git`.
  - `import sdlc.build as b` then `b._git`: found, as `build._git`.
  - `from sdlc.accept import _commit`: found, as `accept._commit`.
  - `import sdlc.accept` then `sdlc.accept._head`: found, as `accept._head`. The same after `import sdlc`.
  - `from . import accept` then `accept._head`: found. `from .accept import _commit`: found.
  - Inside a function, `from sdlc import accept` then `accept._head(r)`: found.
  - In module `accept`, `from sdlc import accept` then `accept._git(r)`, and `from sdlc.accept import _git`: not found, as these are its own names.
  - `sdlc.__version__` and `accept.__doc__`: not found, as dunders.
  - `import subprocess` then `subprocess._args`: not found, as `subprocess` isn't a package module.
  - `from sdlc import accept` then `accept.commits._git(r)`, and `from sdlc.accept import commits` then `commits._git(r)`: found, as `commits._git`.
  - `import sdlc as s` then `s.accept._head(r)`: found, as `accept._head`.
  - `from sdlc import build` then `build.__run(r)`: found, as `build.__run`.
  - `from sdlc import _ROOT`, `import sdlc` then `sdlc._ROOT`, and `from sdlc import _util`: found, as `sdlc._ROOT` and `sdlc._util`. In `sdlc/__init__.py` itself, `sdlc._ROOT` is not found.

## Plan

### Batch 1: public helpers and the layout test

- **Mark:** red-first
- **Files:** `sdlc/accept.py`, `sdlc/build.py`, `sdlc/cli.py`, `tests/test_skeleton.py`, `tests/test_autopilot.py`, `tests/test_build.py`
- **Tests:**
  - `tests/test_skeleton.py::test_no_module_names_another_modules_private_names` (R4, and R3 for `cli.py`). It fails first, on today's calls.
  - `tests/test_skeleton.py::test_the_private_name_check_finds_each_form` (R5)
  - `tests/test_skeleton.py::test_the_borrowed_helpers_have_no_private_names` (R1, R2): `accept` has no `_head` or `_commit`, and `build` has no `_git`
  - `tests/test_autopilot.py::test_an_interrupt_after_the_commit_keeps_the_acceptance`, now patching `accept.commit` (R1)
  - `tests/test_build.py`'s `interrupted_ship` fixture, now patching `accept.commit`, and `test_ship_interrupted_in_its_undo_agrees_with_head`, now patching `build.git` (R1, R2)
  - `tests/test_commits.py::test_pre_push_from_the_environment_refuses_a_ref_that_does_not_resolve` and `tests/test_commits.py::test_pre_push_from_the_environment_without_to_ref`, unchanged (R3). They take the changed `rev-parse` call, the first for a ref that doesn't resolve and the second for one that does
  - The rest of the suite, unchanged (R3)

## Review

Reviewer: 8 findings (1 blocker, 2 majors, 5 nits), 2026-12-05

Changed after acceptance, at the code review: the layout test counts more forms (The layout test, R5).
