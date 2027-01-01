# ES/NQ pairs trading

Can you make money betting that the S&P 500 and Nasdaq-100 futures (ES and NQ) return to their usual relationship after
drifting apart? This repo tests that idea with rules fixed before looking at results.

**Result, 2027-01-01: No-go.** The Spread between ES and NQ did not revert reliably, so no strategy was built.

**Full results: [docs/research/spread-reversion.md](docs/research/spread-reversion.md)**

## Summary

The test measured whether the Spread comes back after it has moved: over the last hour, 1, 5 or 20 Sessions, and held
until the 1st, 3rd or 5th Session. That gives 12 combinations, on 5-minute prices from February 2025 to June 2026.

| | Ratio recalculated every Session | Fixed 1 ES / 5 MNQ |
|---|---|---|
| Combinations that pass | 0 of 12 | 0 of 12 |
| Best strength, roughly a Sharpe ratio before costs (needs 1.3) | 0.52 | 0.80 |
| Simulated Spreads without any reversion that do at least as well | 77% | 64% |

- **The direction changed.** Held for 5 Sessions, deviations partly reverted in 2025, but mostly grew in the first half
  of 2026.
- **Costs were not the obstacle.** Several combinations exceeded them on average. Reliability was missing.
- **The Ratio was not the reason.** A fixed 1 ES / 5 MNQ fails too. It was checked after the first result was known.
- **The method can find reversion.** When clear reversion was planted in simulated Spreads, it was found in 96-100% of
  cases.

**Limits:** 17 months are too short to rule out weak or slow reversion. Reversion only after extreme deviations, or only
in calm markets, was not tested. No strategy profit was calculated, and the second half of 2026, reserved for a final
test, was never used.

## What is in here

| Where | What |
|---|---|
| [docs/research/spread-reversion.md](docs/research/spread-reversion.md) | The results: method, all figures, checks and limits |
| [docs/research/ratio-and-candle-size.md](docs/research/ratio-and-candle-size.md) | How much NQ to hold against ES to be market-neutral |
| [GLOSSARY.md](GLOSSARY.md) | What Spread, Ratio, Session and the other terms mean here |
| [Issue #1](https://github.com/JBlohm/ES-NQ-pairs-trading/issues/1) | The whole path to the verdict, with every decision |
| `src/pairs/` | Data download, backtest engine, cost model and both analyses |
| `research/*` branches | Earlier research on trading costs, the literature and how far back the data goes |

## Running it

Needs Python 3.14 and [uv](https://docs.astral.sh/uv/).

```sh
uv sync
tools/install_hooks.sh
tools/check.sh full
```

The market data is not included. To download it, you need Interactive Brokers' TWS running in paper mode on port 7497,
with access to this data. The download places no orders. IBKR deletes futures data two years after a contract expires,
so the full history can't be downloaded after about 2027-03-21.

```sh
uv run python -m pairs.download
uv run python -m pairs.quality
uv run python -m pairs.ratio_and_candle_size
uv run python -m pairs.spread_reversion
```

This is personal research, not investment advice.

## License

[MIT](LICENSE)
