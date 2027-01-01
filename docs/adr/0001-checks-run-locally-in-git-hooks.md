# Checks run locally, in git hooks, from one script

`tools/check.sh` is the only list of checks, and git hooks run it on every commit, merge and push. There is no cloud CI: when this was decided, the repo was private and its GitHub plan had no branch protection for it, so CI could report a failure but not block it. Decided 2027-01-01, before any application code, so everything is strict and blocking from the start. Modelled on the maintainer's 0dte-condor repo.

- **Exact content.** The hooks check what is staged or pushed, in a temporary checkout, not the working tree. An unstaged fix can't rescue a broken commit, and unfinished work can't block a good one.
- **Strict typing everywhere, and locked.** mypy checks every tracked Python file strictly, tests and tools included. Any mypy setting or override that isn't known to be harmless fails until it is allowed on purpose in `tools/check_source_rules.py`. A library without type information gets a stubs package or, if there is none, its own allowed override.
- **Ruff is the only lint tool and the formatter.** Its agreed rules and settings are locked in the same way.
- **Two forms of suppression**, `type: ignore[code]` and `noqa: CODE`, each for one line and with a written reason, as in `# noqa: S603  # fixed arguments`. One that is no longer needed fails. The only rule ignored everywhere is S101, because tests are made of asserts and `src` states what it knows with them.
- **Tests can't be switched off in the settings.** The pytest settings are locked in the same way.
- **Limits without exemptions.** A Python file in `src` has at most 1,000 lines, and ruff's default complexity limits can't be suppressed anywhere. Changing that needs the maintainer's approval.
- **Python and the packages must be those in `uv.lock`, and it must fit `pyproject.toml`**, or the other results would mean nothing.
- **Online tests are linted and type-checked but never run by a check**, because they need TWS and may place orders. A green check proves nothing about broker behaviour.
- **No notebooks, no market data, no backtest output and no file over 1 MB in git.** Research lives in typed modules and scripts; `data/` and notebooks are local.
- **Mechanical rules are checks; judgement calls are in `CODING_STANDARDS.md`.**

## The editable install points every checkout at the main worktree

`pairs` is installed in editable mode, so any checkout that uses the main worktree's `.venv` would import the main worktree's code: a broken commit could pass and a good one fail. `PYTHONPATH=src` of the checked tree fixes this for the tests, but not for mypy, which looks for a package in every folder that holds it. `tools/run_mypy.py` therefore also hides the editable install's folder from mypy. By hand, in a linked worktree, use `tools/check.sh` rather than `mypy` or `pytest` directly.

## Considered Options

- **Cloud CI.** Rejected: it couldn't block anything on that plan. Reconsider once branch protection is available, or with more contributors; it should call the same script.
- **The `pre-commit` framework.** Rejected: one more tool with its own environments and versions, for what two one-line hooks do.
- **Counted complexity exemptions**, as in 0dte-condor. Rejected: there is no old code to exempt.
- **Notebooks in git.** Rejected: they escape typing and review.
- **A boundary between research and live code.** Postponed: there are no modules to separate yet. It gets its own ADR when live trading is designed.
- **Parallel checks and remembering what already passed.** Rejected: everything takes seconds.

## Consequences

- A hook can be skipped with `--no-verify`, and a clone without hooks checks nothing. Both are forbidden by `AGENTS.md`, not prevented.
- Hooks are found relative to the worktree, so a branch without `.githooks` is not checked.
- A test, or a test file's import, that hangs is stopped and named. Processes that tests leave running are stopped, except those that moved to a process group of their own.
- The checks stop accidents and shortcuts, not someone determined to get around them: `getattr(ib, "reqTickers")`, for example, is not found.
