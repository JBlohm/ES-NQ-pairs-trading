# How far back usable intraday data from TWS goes

Measured on 2027-01-01 against TWS on the paper port 7497 (server version 228) with `ib_async` 3.1.0. Read-only, historical bars only. Scripts: [`tools/tws_history_depth/`](../../tools/tws_history_depth/).

## Answer

- **ES and NQ: about two years of liquid data**, from mid-December 2024 to today. Build the dataset from the individual quarterly contracts, March 2025 (H5) to March 2027 (H7).
- **Do not use the continuous contract.** It looks longer, but before mid-December 2024 it only holds the thinly traded March 2025 contract.
- **Download soon.** IBKR drops futures data [two years after expiry](https://interactivebrokers.github.io/tws-api/historical_limitations.html), so H5 should disappear around 2027-03-21. The page is marked deprecated, but it matches what TWS lists. Keep the downloaded files; they cannot be fetched again later.
- **SPY and QQQ** returned data at all four candle sizes in every week sampled from 2005 to 2022. They are the only long history here for a cross-check.
- **VIX** works in the weeks sampled from 2008 on, **VIX1D** from 2023-04-26.

## Individual ES and NQ contracts

- TWS lists expired contracts back to H5 (expiry 2025-03-21). December 2024 and December 2022 return "No security definition".
- H5 became the front month in mid-December 2024, so liquid data starts there.
- End dates are allowed, so a download can run in small pieces.

| Candle size | What was checked | Result |
|---|---|---|
| 1 hour | Last 4 months of each of the 9 contracts, ES and NQ | Every Session day is there. Short days match holidays and early closes. |
| 30 and 15 minutes | 2 to 4 weeks of H5, ES and NQ | Complete |
| 5 minutes | Last week of each of the 9 contracts, ES and NQ | Complete |

Hourly bars start on the full hour, so no bar starts at 08:30 CT. 30-, 15- and 5-minute bars do line up with 08:30.

Four months of hourly bars took 6 to 54 seconds. Smaller requests were mostly faster, and every request that timed out worked when repeated.

## Continuous contract

- **Apparent start:** ES 2022-12-19, NQ 2023-11-20, MES and MNQ 2023-12-18 (daily bars).
- **Real start of front-month data:** mid-December 2024. ES volume in the hourly series is 30,893 contracts for all of November 2024 and 15.8 million for December. NQ shows the same jump. On 2024-09-23 its daily volume equals that of H5: 216 contracts.
- **Sparse before that:** the ES hourly series has 12 bars in all of February 2024, and NQ has none between 2024-01-02 and 2024-04-10.
- **Back-adjusted by a constant factor per contract.** Checked on all 16 expired contracts; the factor for H5 is 1.07128 (ES) and 1.08290 (NQ). Percentage returns are right, but price levels and dollar amounts are too high.
- **ES and NQ do not always switch on the same day.** In March 2025, ES used H5 up to 03-17 and NQ up to 03-18. Combining the two series would put a false jump into the Spread.
- **No end date allowed** (error 10339), so every request runs back from now.

## VIX, VIX1D, SPY and QQQ

Earliest timestamps reported by TWS: VIX 2005-10-03, VIX1D 2023-04-26, SPY 1993-01-29, QQQ 1999-03-10. Candles were only sampled:

| Symbol | Weeks sampled | Result |
|---|---|---|
| VIX | June 2010, 2016, 2022 | All four candle sizes. June 2008 was tested at 1 hour only and worked. |
| VIX1D | May 2023, June 2024 | All four candle sizes |
| SPY, QQQ | June 2005, 2010, 2016, 2022 | All four candle sizes |

## Not checked

- Completeness of SPY, QQQ, VIX and VIX1D between the sampled weeks.
- 30-, 15- and 5-minute bars of ES and NQ outside the weeks above.
- Dividends and splits in SPY and QQQ prices.

These belong to the data-quality checks when the dataset is built.
