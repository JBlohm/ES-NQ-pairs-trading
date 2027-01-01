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
