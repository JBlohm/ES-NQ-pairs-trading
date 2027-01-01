# Does the Spread revert strongly enough to beat costs?

Research for issue #9. Terms follow `GLOSSARY.md`.

## Method, fixed before any result was seen

The pass rule and its consequence were agreed with the maintainer on 2027-01-01, before anything was measured.

**Data.** Development Period only (2025-01-02 to 2026-06-30). Later bars are dropped while loading. No entry or exit
rules and no strategy profit, so this is not an Attempt.

**Ratio.** As decided in issue #8: `b` is the slope of NQ returns on ES returns, 1-hour candles, the 20 Sessions
before. For each moment, the `b` of its Session is used for everything before and after it.

**Pair return.** `ES return - NQ return / b`: the result of a Pair long ES and short NQ, as a share of the ES Leg.

**Moments.** Every full hour from 09:30 CT until 75 minutes before the Session close, from the 21st Session on.

- **Deviation:** the Pair return over the last hour, 1, 5 or 20 Sessions (same time of day; the last price known then).
  It ends with the last 5-minute close before the moment. Across a Roll, prices are made comparable with the factor.
  It is divided by the Pair's volatility per Session over the 20 Sessions before, so quiet and wild months count alike.
- **Reversion:** the Pair return from the opening price at the moment until 15 minutes before the close of the 1st, 3rd
  or 5th Session, real prices. Left out if a Roll or the Final Test would be reached.

That gives 12 combinations. For each, the reversion is regressed on the deviation.

**Pass rule.** At least one combination must meet all of these:

1. **Both periods:** the slope is negative (the Spread reverts) in 2025 and in the first half of 2026 separately.
2. **Costs:** after a deviation of twice its typical size (root mean square), the slope implies a reversion worth more
   than the stress costs of 1 ES / 5 MNQ, $46, at the average ES price.
3. **Strength:** minus the correlation of deviation and reversion, times √(252 / Sessions held), is at least 1.3. This
   is about the Sharpe ratio before costs of a Position always held in proportion to the deviation. It needs a
   correlation of -0.082, -0.142 or -0.183 for 1, 3 or 5 Sessions.

If none passes, the verdict is No-go and the map is finished. Passing only means continue.

**Luck.** The same rule is applied to 2,000 made-up Spreads without any reversion: the real moves between moments, each
with a random sign. This keeps calm and wild phases and the overlap of the moments. Reported: how often at least one
combination passes, and how often the best strength is at least as high as the real one. This informs the reader; it
does not change the verdict.

## Result

**No-go.** None of the 12 combinations passes, and none even reverts in both periods. Script:
`src/pairs/spread_reversion.py`. Moments from 2025-02-03 to 2026-06-30, average ES Leg $327,000, average volatility of
the Pair $878 per Session.

"Share undone" is the part of a deviation that is reversed on average by the exit; negative means that it grew.
"Reversion" is what the slope implies after a deviation of twice its typical size, before costs.

| Deviation over | Held, Sessions | Moments | Share undone, 2025 | H1 2026 | Reversion | Strength (needs 1.3) |
|---|---|---|---|---|---|---|
| 1 hour | 1 | 1,756 | -0.2% | +5.5% | +$12 | +0.26 |
| 1 hour | 3 | 1,686 | -3.6% | +18.0% | +$28 | +0.10 |
| 1 hour | 5 | 1,616 | +27.6% | -11.9% | +$85 | +0.17 |
| 1 Session | 1 | 1,756 | -0.7% | -1.3% | -$21 | -0.45 |
| 1 Session | 3 | 1,686 | -5.4% | +9.5% | -$13 | -0.05 |
| 1 Session | 5 | 1,616 | +19.4% | -16.7% | +$66 | +0.13 |
| 5 Sessions | 1 | 1,756 | +0.3% | -0.0% | -$3 | -0.05 |
| 5 Sessions | 3 | 1,686 | +9.9% | -7.3% | +$62 | +0.22 |
| **5 Sessions (best)** | **5** | 1,616 | +24.1% | -14.2% | +$269 | **+0.52** |
| 20 Sessions | 1 | 1,756 | +1.1% | -0.9% | -$19 | -0.41 |
| 20 Sessions | 3 | 1,686 | +6.8% | -2.2% | +$37 | +0.13 |
| 20 Sessions | 5 | 1,616 | +11.5% | -2.1% | +$145 | +0.28 |

- **Does it revert?** Not reliably. With 5 Sessions held, deviations partly reverted in 2025 and grew in the first half
  of 2026, whatever the lookback.
- **How fast?** No stable speed can be given, because the direction itself changes.
- **More than costs?** Costs are not the obstacle: 5 of 12 combinations exceed $46 on average over the whole period.
  The missing reliability is.
- **Luck:** of 2,000 made-up Spreads without reversion, 77% had a best strength at least as high as the real 0.52. The
  real Spread can't be told apart from one without reversion. 20% of the made-up Spreads passed the rule, so the rule
  was lenient.

### Checks

- Recalculated from the raw contract files with separate pandas code: the same number of moments, slopes and strength
  in all 12 combinations.
- **Would reversion have been found?** Planted in made-up Spreads, 400 per row. Share is the part of every move that
  decays; the rest is permanent. 20% would pass by luck alone.

| Half-life, Sessions | Share | Passes |
|---|---|---|
| 1, 3, 5 | 100% | 100% |
| 10 | 100% | 96% |
| 3 | 50% | 100% |
| 10 | 50% | 78% |
| 1 | 30% | 100% |
| 3 | 30% | 88% |

### Side check: fixed 1 ES / 5 MNQ

Requested by the maintainer after the result above was known, to rule out that the Ratio calculation caused the No-go.
Same moments and pass rule; only `b` is replaced by what 1 ES against 5 MNQ amounts to (1.23 to 1.46; the calculated
`b` was 1.11 to 1.66). The same script prints both.

**Still no combination passes.** The best strength rises from 0.52 to 0.80, where 1.3 is needed.

| Deviation over | Held, Sessions | Share undone, 2025 | H1 2026 | Reversion | Strength |
|---|---|---|---|---|---|
| 1 hour | 1 | -9.0% | +1.7% | -$37 | -0.60 |
| 1 hour | 3 | -10.6% | +29.9% | +$28 | +0.08 |
| 1 hour | 5 | +33.8% | -7.3% | +$131 | +0.23 |
| 1 Session | 1 | +3.1% | -5.5% | -$2 | -0.03 |
| 1 Session | 3 | -4.0% | +19.3% | +$68 | +0.20 |
| 1 Session | 5 | +22.5% | -12.9% | +$176 | +0.31 |
| 5 Sessions | 1 | +1.7% | -0.0% | +$30 | +0.49 |
| 5 Sessions | 3 | +11.5% | -0.7% | +$223 | +0.67 |
| **5 Sessions (best)** | **5** | +23.2% | -4.2% | +$452 | **+0.80** |
| 20 Sessions | 1 | +1.4% | -1.0% | -$26 | -0.42 |
| 20 Sessions | 3 | +8.7% | -1.0% | +$101 | +0.30 |
| 20 Sessions | 5 | +14.7% | +0.4% | +$294 | +0.52 |

- One combination reverts in both periods (20 Sessions, held 5), but hardly in 2026, and its strength is too low.
- **Luck:** 64% of 2,000 made-up Spreads without reversion had a best strength at least as high as 0.80; 27% passed.
- **Less Market-neutral:** the exposure after 1, 3 and 5 Sessions is +0.160, +0.118 and +0.098, against +0.028, +0.012
  and -0.010 with the calculated Ratio over the same months. Part of the higher strength may be the overall market
  reverting; this was not separated.
- A separate pandas calculation from the raw files, with the contract values at each moment, gives the same strengths
  within 0.01.

### Limits

- 17 months are too short to rule out weak or slow reversion. They show that none is visible that could plausibly
  meet the Go criteria.
- Only a proportional link was tested. Reversion only after extreme deviations, or only in calm markets (the filters
  allowed in issue #6), was not. The maintainer decided beforehand not to search further after a failure.
- The Ratio lagged behind in the second quarter of 2026 (issue #8), so part of the deviations there may be market
  exposure.
- The verdict covers this Pair, these holding times and this history, not pairs trading in general.
