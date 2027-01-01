# Which Ratio method and candle size keep the Pair most Market-neutral?

Research for issue #8. Terms follow `GLOSSARY.md`.

## Method, fixed before any result was seen

**Data.** Development Period only (2025-01-02 to 2026-06-30). Later bars are dropped while loading. No strategy
profit is calculated and no average Pair return is shown, so none of this is an Attempt.

**What is estimated.** `b`: how many percent NQ moves when ES moves 1%. The Ratio follows from it: the dollar value
of the NQ Leg is the value of the ES Leg divided by `b`.

| Method | `b` | Settings |
|---|---|---|
| C. Equal notional | 1 | none |
| B. Volatility-weighted | volatility of NQ / volatility of ES | window 20, 40 or 60 Sessions |
| A. Rolling regression | slope of NQ returns on ES returns | window 20, 40 or 60 Sessions |
| D. Kalman filter on returns | slope that follows a random walk, one-step-ahead forecast | typical drift per Session 0.005, 0.01 or 0.02 |

- A, B and D use returns of 1-hour, 30-minute or 15-minute candles, plus the overnight move as one return. Daily
  returns (close to close) are a reference only.
- `b` is calculated once per Session, from Sessions that ended before it.
- Windows of 120 Sessions are a side check, because they would remove April 2025, the most volatile month. 250
  Sessions are left out: they would use up most of the Development Period.

**Test Positions.** One at every full hour from 09:30 CT until 75 minutes before the Session close, in every
Session from the 61st on. Entry at the opening price of the 5-minute bar that starts then; exit 15 minutes before the
close of the 1st, 3rd or 5th Session. Positions that would reach a Roll or the Final Test are left out.

**Score.** For each test Position, the leftover is `NQ return - b x ES return`. The part of it that has nothing to do
with ES is the same for every method, so the method with the smallest typical leftover (root mean square) has the
least market exposure. It is divided by the leftover of the best constant `b` chosen with hindsight, and averaged over
the three holding times. 1.00 is as good as that constant.

**Exposure.** The slope of `ES return - NQ return / b` on the ES return: 0 is neutral, and 0.05 means that the Pair
gains or loses 0.05% of the ES Leg when ES moves 1%.

**Decision rule.**

1. A combination is acceptable if its score is at most 0.01 above the best one and its exposure is within 0.05 of zero
   at all three holding times. An error of about 0.05 in `b` costs roughly 0.01 of score.
2. Of the acceptable ones, the simplest method wins: C, then B, then A, then D.
3. Within it, the candle stays at 1 hour and the window at 60 Sessions unless these are not acceptable. Then the
   acceptable combination with the best score is taken.

Uncertainty of differences: bootstrap over blocks of 10 Sessions.

**Rounding.** With the chosen `b`, for Positions of different sizes: the exposure that comes only from rounding to
whole contracts, and the costs.

## Result

**Rolling regression of NQ returns on ES returns, 1-hour candles, window of 20 Sessions.** It follows from the
decision rule. Script: `src/pairs/ratio_and_candle_size.py`, which prints all 37 combinations.

1,556, 1,496 and 1,436 test Positions for 1, 3 and 5 Sessions, entered from 2025-04-01 on. They overlap, so they are
far fewer independent observations.

| Combination | Score | Exposure, 1 Session | 3 Sessions | 5 Sessions | Acceptable |
|---|---|---|---|---|---|
| Equal notional | 1.223 | -0.169 | -0.208 | -0.244 | no |
| Volatility-weighted, 1h, 20 (its best 1h window) | 1.029 | +0.056 | +0.056 | +0.025 | no |
| **Regression, 1h, 20** | **0.994** | **+0.029** | **+0.023** | **-0.009** | **yes** |
| Regression, 30m, 20 | 0.998 | +0.032 | +0.026 | -0.006 | yes |
| Regression, 15m, 20 | 0.995 | +0.019 | +0.017 | -0.016 | yes |
| Regression, 1h, 40 | 1.010 | +0.041 | +0.027 | -0.005 | no |
| Regression, 1h, 60 | 1.035 | +0.052 | +0.035 | +0.003 | no |
| Kalman, 1h, 0.02 | 0.993 | +0.001 | +0.012 | -0.012 | yes |
| Kalman, 15m, 0.02 (best score) | 0.988 | -0.021 | +0.002 | -0.024 | yes |

- **Method:** equal notional is clearly not Market-neutral. Volatility weighting was not acceptable with any candle or
  window: it ignores that the correlation is below 1 and makes the NQ Leg too small.
- **Candle size hardly matters.** The three sizes differ by less than 0.004. Neutrality gives no reason to leave 1 hour.
- **The Kalman filter is not clearly better.** Its best score is 0.006 lower; the 90% interval of that difference
  reaches from -0.012 to +0.022.
- **The window matters more than the candle.** 20 Sessions was the shortest one tested; shorter ones were not tried.

### Stability

`b` was between 1.11 and 1.66. It typically changed by 0.012 from one Session to the next, and by at most 0.17 within
5 Sessions. Exposure by quarter, 3 Sessions:

| Quarter | NQ move per 1% ES | Regression, 1h, 20 | Regression, 1h, 60 | Kalman, 1h, 0.02 |
|---|---|---|---|---|
| 2025 Q2 | 1.12 | +0.062 | +0.093 | +0.053 |
| 2025 Q3 | 1.17 | +0.026 | +0.033 | +0.017 |
| 2025 Q4 | 1.25 | +0.046 | +0.036 | +0.031 |
| 2026 Q1 | 1.26 | -0.006 | +0.035 | -0.025 |
| 2026 Q2 | 1.49 | -0.105 | -0.184 | -0.113 |

**The small average exposure hides errors that partly cancel.** NQ's sensitivity rose, and in the last quarter every
method lagged behind: a Pair long ES and short NQ lost about 0.1% of the ES Leg per 1% rise in ES.

### Rounding to whole contracts

Exposure from rounding alone, if `b` were exactly right. Average ES price of the period, costs per round trip.

| ES side | NQ side | ES value | NQ contracts | Typical | 95% below | Largest | Base costs | Stress costs |
|---|---|---|---|---|---|---|---|---|
| 1 ES | NQ | $332,000 | 1 | 0.906 | 1.477 | 1.652 | $36 | $64 |
| 2 ES | NQ | $663,000 | 1 | 0.097 | 0.239 | 0.326 | $53 | $93 |
| 2 MES | MNQ | $66,000 | 1 | 0.097 | 0.239 | 0.326 | $7 | $11 |
| 5 MES | MNQ | $166,000 | 2-3 | 0.105 | 0.195 | 0.200 | $19 | $28 |
| 10 MES | MNQ | $332,000 | 4-6 | 0.038 | 0.082 | 0.093 | $36 | $53 |
| **1 ES** | **MNQ** | $332,000 | 4-6 | 0.038 | 0.082 | 0.093 | **$28** | **$46** |
| 20 MES | MNQ | $663,000 | 8-13 | 0.023 | 0.047 | 0.061 | $74 | $110 |
| 2 ES | MNQ | $663,000 | 8-13 | 0.023 | 0.047 | 0.061 | $58 | $94 |

- **1 ES against 1 NQ is not a usable Pair:** the NQ Leg is almost twice as large as it should be.
- **NQ contracts are too coarse at these sizes.** With MNQ, rounding costs about as much neutrality as the estimate of
  `b` itself, from about $330,000 per Leg upwards.
- ES against MNQ is as neutral as MES against MNQ and cheaper. The size itself is not decided here.

### Checks

- Recalculated from the raw contract files with separate pandas code: same number of test Positions, same score
  (0.9944), `b` within 0.0025. The small difference comes from the gaps between neighbouring candles, which only the
  separate calculation counted.
- All ES and NQ prices from Session 201 on replaced by random ones: no `b` up to that Session changed, for any of the
  37 combinations.

### Limits

- **The choice passes narrowly if April 2025 is left out:** 1.003 against a best of 0.993, where 0.010 is allowed.
  The method does not change, but the lead over a 60-Session window shrinks from 0.041 to 0.021.
- The windows, the Kalman speeds and the limits of the decision rule were set by judgement.
- 15 months, one rising trend in `b`: how the method does when `b` falls quickly is barely tested.
- Neutral does not mean profitable. Nothing here says whether the Spread reverts.
