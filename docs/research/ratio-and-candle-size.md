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
