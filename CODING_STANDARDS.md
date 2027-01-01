# Coding standards

Only rules that need judgement. What a tool can check is a check: see `tools/check.sh help` and [ADR-0001](docs/adr/0001-checks-run-locally-in-git-hooks.md).

1. **No look-ahead.** A backtest decision uses only data that was available at that moment.
2. **Costs are explicit.** Every reported backtest result states the fees and slippage it assumes.
3. **Documents match the change.** A sentence in an ADR, the glossary or an issue that a change made untrue is a finding in that change, not work for later.
