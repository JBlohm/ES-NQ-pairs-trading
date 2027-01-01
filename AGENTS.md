# AGENTS.md

## Agent skills

### Issue tracker

Issues are tracked in this repo's GitHub Issues via the `gh` CLI. See `docs/agents/issue-tracker.md`.

### Triage labels

The five default labels: `needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, `wontfix`. See `docs/agents/triage-labels.md`.

### Domain docs

Single-context: one `GLOSSARY.md` and `docs/adr/` at the repo root. See `docs/agents/domain.md`.

### Coding standards

`CODING_STANDARDS.md` holds the rules that need judgement. Rules a tool can check are checks instead, see below.

## Checks

- Set up a clone once: `uv sync`, then `tools/install_hooks.sh` to enable the git hooks. They check exactly what is committed or pushed.
- Run `tools/check.sh full` before handoff; it must exit 0. Run it as the last command and without a pipe, which would hide its exit code. `tools/check.sh help` says what it covers.
- Never use `--no-verify` and never change `core.hooksPath`. Fix what the check found.
- Never raise a limit, suppress a complexity finding or extend an allow-list in `tools/check_source_rules.py` without the maintainer's approval. Split or fix the code instead.
- If the format check fails, run `uv run ruff format .`. If the installed packages don't match `uv.lock`, run `uv sync`; after changing dependencies, `uv lock` first.
- Mark every test that needs TWS with `@pytest.mark.online`. No check ever runs these, because they may place orders: ask the maintainer before running one. Connect to TWS only inside such a test, never when its file is imported: every check imports it. A green check therefore proves nothing about broker behaviour.
- Tests never read `data/`: it isn't in git, so the hooks don't see it. Use small fixtures in `tests/`.
- A Dependabot PR is checked out, synced with `uv sync` and passes `tools/check.sh full` locally before it is merged.

Why it works this way: `docs/adr/0001-checks-run-locally-in-git-hooks.md`.

## Working on tickets

- Ask the maintainer before deviating from a ticket's acceptance criteria.

## Live market data: streams only, never snapshots

Never request a market-data snapshot from TWS, in application code, tools or tests: no `reqTickers`, no `reqTickersAsync`, no `reqMktData` with `snapshot=True` or `regulatorySnapshot=True`. Call `reqMktData` directly and leave the flags out or write them as a literal `False`. `tools/check_source_rules.py` fails on these calls. Historical bars (`reqHistoricalData`) are fine.

For a one-off quote, open a stream, wait for the data with a timeout, and always cancel the stream (`try`/`finally`). If data is missing, request the stream again; never fall back to a snapshot.

Why: ES and NQ trade on CME, and IBKR announced that it would permanently deactivate its CME and CBOT snapshot services after market close on 2026-12-31.
