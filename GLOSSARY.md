# ES/NQ Pairs Trading

Research into, and later a personal automated bot for, mean-reversion trading of the S&P 500 and Nasdaq-100 futures against each other.

## Language

### Market

**Pair**:
ES and NQ held in opposite directions as one bet on their relative price. The micros MES and MNQ may stand in for either side.

**Spread**:
The price relationship between the two sides of the Pair at a given Ratio; the quantity expected to revert.
_Avoid_: difference, bid-ask spread (say so in full)

**Ratio**:
How much NQ is held against ES. Chosen from data available before entry to make the Pair market-neutral, then fixed until the Position is closed.
_Avoid_: hedge ratio, beta, weighting

**Market-neutral**:
As insensitive as possible to moves of the overall market, so that only ES moving relative to NQ matters.
_Avoid_: dollar-neutral (equal contract values; not the same thing)

### Calendar

**Session**:
The stock market's regular hours of one trading day: 08:30–15:00 CT, shorter on early-close days. Positions are opened and closed only within it.
_Avoid_: trading day (when hours matter), RTH (in prose)

**Roll**:
The quarterly change from the expiring futures contract to the next one. A Position is closed before it, never carried through it.
_Avoid_: rollover, expiration

### Trading

**Position**:
The one Pair currently held. At most one is open at any time, and it is never added to.
_Avoid_: trade, lot

**Leg**:
The ES side or the NQ side of a Position.

**Maximum Holding Time**:
How long a Position may stay open before it is closed whatever its profit or loss. Counted in Sessions; the Session of the entry is the first.
_Avoid_: stop, time stop

**Risk Limit**:
The $25,000 that the largest peak-to-trough loss must stay below when sizing and judging the strategy. It is a planning limit: reaching it in trading triggers nothing.
_Avoid_: stop, kill switch

### Research

**Go**:
The verdict that the strategy passed every pre-agreed criterion and may be specified. Its opposite, a **No-go**, is an equally valid result.

**Development Period**:
The earlier part of the history, on which the strategy is built, varied and chosen. It never overlaps the Final Test.
_Avoid_: in-sample, training data

**Attempt**:
One set of strategy rules whose profit or loss was calculated on the Development Period, whether it succeeded or not. Attempts are limited and all are logged, because the best of many can look good by luck.
_Avoid_: trial, run, variant

**Final Test**:
The single evaluation on the most recent data, which was kept aside and not looked at before.
_Avoid_: out-of-sample (ambiguous), validation
