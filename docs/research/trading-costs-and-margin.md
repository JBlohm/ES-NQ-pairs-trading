# What ES, NQ, MES and MNQ cost to trade and hold

Research for issue #3. All sources were read on 2027-01-01. IBKR's pages carry no "as of" date, so their figures are dated by that reading. Amounts are in USD for a private, non-member IBKR customer trading at most 1,000 contracts a month.

## Short answer

- **Fees per contract and side:** 2.24 for ES and NQ, 0.61 for MES and MNQ.
- **Round trip of a Pair, fees plus base slippage:** about 36 for 1 ES / 1 NQ and about 47 for the same size in micros (10 MES / 10 MNQ).
- **Base slippage per Leg and round trip:** ES 1 tick, NQ 3 ticks, MES 1 tick, MNQ 2 ticks. Stress case: double that. This is a judgement built on one secondary source.
- **Overnight initial margin for 1 ES / 1 NQ:** at most about 88,600 without any offset. An offset for ES against NQ exists in principle, but its size could not be verified.

## Contracts

| | ES | NQ | MES | MNQ |
|---|---|---|---|---|
| Multiplier (per index point) | 50 | 20 | 5 | 2 |
| Tick (index points) | 0.25 | 0.25 | 0.25 | 0.25 |
| Tick value | 12.50 | 5.00 | 1.25 | 0.50 |

Sources: CME's [Micro E-mini FAQ][cme-micro-faq] (multipliers) and [E-nano FAQ][cme-nano-faq] (E-mini tick), and its contract specs for [MES][cme-mes-specs] and [MNQ][cme-mnq-specs]. These were read through search excerpts, see [Not verified](#not-verified). The ES and NQ tick values are tick times multiplier.

## Fees per contract and side

| | ES, NQ | MES, MNQ | Source |
|---|---|---|---|
| IBKR commission, up to 1,000 contracts a month | 0.85 | 0.25 | [IBKR commissions][ib-comm] |
| Exchange fee, non-member | 1.38 | 0.35 | [IBKR's CME fee table][ib-cme] |
| Regulatory fee (NFA) | 0.01 | 0.01 | [IBKR's CME fee table][ib-cme], [NFA][nfa] |
| **Total** | **2.24** | **0.61** | IBKR's own ES example also totals 2.24 |

- **Known change:** the NFA fee rises to 0.02 per side on 2027-07-01 ([NFA][nfa]). That adds 0.02 per contract and round trip.
- **Fixed or Tiered:** both cost the same up to 1,000 contracts a month. Only Tiered lists an Overnight Position Fee, so Fixed is the simpler assumption ([IBKR commissions][ib-comm]).
- **Exchange spread orders:** IBKR lists 1.30 (ES, NQ) and 0.35 (MES, MNQ) for non-member "spread orders" ([IBKR's CME fee table][ib-cme]). The tables below don't use these rates, because a Pair is assumed to be two separate orders.
- IBKR says its exchange fees may be higher or lower than what the exchange charges. What matters for this project is what IBKR bills.

## Bid-ask spread and slippage

### Evidence

No primary source with measured spreads for all four contracts was found. CME only says that ES "consistently trades at, or near, a 1-tick increment" ([CME, 2025][cme-options], search excerpt).

The best measurement found is from Waypoint Quant, a **secondary source** that sells trading signals. It uses the quote recorded beside each trade, computed 2026-12-23 ([comparison][wp-micro], [by year][wp-year]). Its day session, 09:30–16:00 ET, is our Session.

| Share of contracts traded at | 1 tick | 2 ticks | 3 ticks | 4 or more | Average, % of price |
|---|---|---|---|---|---|
| ES | 97.5% | 2.3% | 0.1% | 0.1% | 0.0042% |
| MES | 96.0% | 3.5% | 0.3% | 0.2% | 0.0043% |
| NQ | 17.7% | 36.6% | 28.0% | 17.7% | 0.0022% |
| MNQ | 43.5% | 43.8% | 8.9% | 3.8% | 0.0015% |

Periods: ES and MES 250 days from 2024-10-08 to 2026-10-06; NQ and MNQ 244 days from 2025-12-15 to 2026-12-15.

- From these shares, the average is at least 2.5 ticks in NQ and 1.7 ticks in MNQ (own calculation, counting "4 or more" as 4).
- **Time of day:** NQ is widest after the open. One tick covers 9.7% of contracts from 08:30 to 09:00 CT and 26.3% from 14:30 to 15:00 CT ([NQ by half hour][wp-nq]).
- **Order size:** orders for 10 contracts filled at a single price in 94.5% of cases in ES, 97.4% in MES, 17.6% in MNQ and 8.9% in NQ. For 2 NQ contracts it was 66.9% ([order size][wp-size]).

NQ's spread in ticks has changed a lot, so a fixed number of ticks does not fit every year of a four-year backtest. Average spread in % of price, day session ([by year][wp-year], about 25 sampled days a year):

| | 2022 | 2023 | 2024 | 2025 | 2026 |
|---|---|---|---|---|---|
| ES | 0.0063 | 0.0058 | 0.0045 | 0.0040 | 0.0035 |
| NQ | 0.0036 | 0.0025 | 0.0021 | 0.0022 | 0.0024 |
| MES | 0.0064 | 0.0060 | 0.0046 | 0.0044 | no data |
| MNQ | 0.0032 | 0.0022 | 0.0018 | 0.0019 | 0.0015 |

### Suggested assumption

A market order in and a market order out together cross the full bid-ask spread once, half on each fill.

| Ticks per Leg and round trip | ES | NQ | MES | MNQ |
|---|---|---|---|---|
| Base | 1 | 3 | 1 | 2 |
| Stress | 2 | 6 | 2 | 4 |

Base covers the quoted spread for 82% of NQ and 87% of MNQ contracts traded, and for at least 96% in ES and MES. It does not include price moves between the two Legs' fills. Stress leaves room for that, for larger micro orders and for fast markets. Real fills should replace these numbers once there are any.

## Round-trip cost of a Pair

Assumptions: Fixed pricing; fees as of 2027-01-01; market orders in the Session; each Leg opened once and closed once; no tax; no Overnight Position Fee. The size ratios are examples, not a recommended Ratio.

| Pair | Fees | Base slippage | **Base total** | Stress slippage | **Stress total** |
|---|---|---|---|---|---|
| 1 ES / 1 NQ | 8.96 | 27.50 | **36.46** | 55.00 | **63.96** |
| 3 ES / 2 NQ | 22.40 | 67.50 | **89.90** | 135.00 | **157.40** |
| 1 MES / 1 MNQ | 2.44 | 2.25 | **4.69** | 4.50 | **6.94** |
| 10 MES / 10 MNQ | 24.40 | 22.50 | **46.90** | 45.00 | **69.40** |
| 15 MES / 10 MNQ | 30.50 | 28.75 | **59.25** | 57.50 | **88.00** |

For any size, with `a` contracts of ES or MES and `b` of NQ or MNQ:

- Full-size, base: `a × 16.98 + b × 19.48`
- Micros, base: `a × 2.47 + b × 2.22`

For the same exposure, micros cost 2.7 times as much in fees (6.10 instead of 2.24 per side). MNQ's tighter spread recovers part of that. At 10 / 10, micros cost about 10 more per round trip in the base case. In return they allow a finer Ratio.

## Margin

### Per contract at IBKR

| | ES | NQ | MES | MNQ |
|---|---|---|---|---|
| Intraday initial | 23,044 | 42,340 | 2,304 | 4,234 |
| Intraday maintenance | 17,884 | 30,010 | 1,788 | 3,001 |
| Overnight initial, long | 32,920 | 60,486 | 3,292 | 6,049 |
| Overnight initial, short | 28,104 | 54,985 | 2,810 | 5,499 |
| Overnight maintenance, long and short | 25,549 | 42,872 | 2,555 | 4,287 |

Source: [IBKR futures margin][ib-margin], rounded to whole dollars. The figures are from the page for US residents; the page for Canada shows the same ones. They "can change frequently".

- **Intraday hours:** IBKR lists 08:30 to 15:15 for all four ([data behind IBKR's table][ib-intraday]) and says that intraday margin ends 15 minutes before the listed end. Read together, that is 15:00 CT, the end of the Session.
- **A Position held overnight needs the overnight margin.** IBKR says it will "generally liquidate positions prior to the close rather than issue a margin call" ([IBKR margin FAQ][ib-faq-margin]).
- **Intraday margin may not apply to a Pair.** IBKR's page says margin is "always applied at 100% for spread transactions". Whether it treats ES against NQ as such a transaction is not stated. Plan with the overnight figures.
- **Cross-check:** CME's maintenance margin for NQ 12/2026 was 42,114 long and 39,719 short on 2026-12-13 ([CME][cme-nq-margin], search excerpt), slightly below IBKR's figure.

### For a Pair, without any offset

| | Initial, long ES / short NQ | Initial, short ES / long NQ | Maintenance |
|---|---|---|---|
| 1 ES / 1 NQ, or 10 MES / 10 MNQ | 87,905 | 88,590 | 68,421 |
| 3 ES / 2 NQ | 208,730 | 205,284 | 162,390 |
| 1 MES / 1 MNQ | 8,791 | 8,859 | 6,842 |

These are sums of the overnight figures above, so an upper bound at today's rates.

### Offset for holding ES against NQ

- **The mechanism is confirmed.** IBKR calculates futures margin with SPAN, which deducts an "Inter-Commodity Spread Credit" for offsetting positions in correlated products ([IBKR on SPAN][ib-span]). IBKR may also require more than the exchange does ([IBKR FAQ][ib-faq-house]).
- **The rate is not confirmed.** No current CME or IBKR figure for ES against NQ was found. CME listed 75% for a related pair, E-mini S&P 500 **ESG** against NQ, in a [2019 FAQ][cme-esg]. That is not evidence for today's ES/NQ rate.
- **How to settle it:** the maintainer can build the Pair in TWS and use "Check Margin", which shows the margin before an order is sent. The inter-commodity tab of CME's [NQ margin page][cme-nq-margin] should list the exchange's rate.

## Other holding costs

- **Financing:** IBKR's pages list no financing charge for holding these futures. Cash tied up as margin may earn less than elsewhere; that was not quantified.
- **Overnight Position Fee, Tiered pricing only:** up to 0.10 per contract and night if equity only just meets the margin requirement, 0.05 at twice the requirement and nothing at three times ([IBKR][ib-overnight]). The page names lower rates for micro currency futures, but none for MES and MNQ.
- **Exposure Fee:** IBKR charges this daily to a small share of accounts that its stress tests rate as unusually risky ([IBKR margin page][ib-margin-main]). Whether a Pair could trigger it depends on the account.
- **Roll:** no roll cost, because a Position is closed before the Roll.

## Not verified

1. **ES/NQ margin offset:** size and required contract ratio, at CME and at IBKR.
2. **CME's own fee schedule.** CME's site refused automated access. A [schedule dated 2027-01-01][cme-fees] exists, but its equity rows could not be read. The exchange fees above are what IBKR publishes; if CME changed them on 2027-01-01, IBKR's page may lag.
3. **CME pages in general** were read only through search excerpts: contract specs, the NQ margin cross-check and the statement on ES spreads.
4. **Bid-ask spreads** rest on one secondary source with a commercial interest. It measures spreads only when a trade happens and doesn't show the size available at the best price.
5. **Intraday margin for a Pair:** whether IBKR grants it.
6. **Overnight Position Fee for MES and MNQ** under Tiered pricing.
7. **Margin for residents outside the US and Canada.** Requests for other regions returned the US page.

[ib-comm]: https://www.interactivebrokers.com/en/pricing/commissions-futures.php
[ib-cme]: https://www.interactivebrokers.com/en/accounts/fees/CME.php
[ib-margin]: https://www.interactivebrokers.com/en/trading/margin-futures-fops.php?hm=us&ex=us&rgt=0&rsk=1&pm=0&rst=101004100808080101
[ib-margin-main]: https://www.interactivebrokers.com/en/trading/margin-futures-fops.php
[ib-intraday]: https://www.interactivebrokers.com/webrest/margin/futures/intraday
[ib-span]: https://www.interactivebrokers.com/support/faq/content/overview-span-margining-system-1179663368
[ib-faq-house]: https://www.interactivebrokers.com/support/faq/content/margin-work-futures-trading-interactive-696234680
[ib-faq-margin]: https://www.interactivebrokers.com/support/faq/content/margin-considerations-ibllc-commodities-accounts-1163247024
[ib-overnight]: https://www.interactivebrokers.com/en/accounts/fees/overnight-position-fee-europe.php
[nfa]: https://www.nfa.futures.org/faqs/members/nfa-assessment-fees.html
[cme-fees]: https://www.cmegroup.com/company/files/cme-fee-schedule-2027-01-01.pdf
[cme-micro-faq]: https://www.cmegroup.com/articles/faqs/frequently-asked-questions-micro-e-mini-equity-index-futures.html
[cme-nano-faq]: https://www.cmegroup.com/articles/faqs/faq-e-nano-equity-index-futures.html
[cme-mes-specs]: https://www.cmegroup.com/markets/equities/sp/micro-e-mini-sandp-500/specs
[cme-mnq-specs]: https://www.cmegroup.com/markets/equities/nasdaq/micro-e-mini-nasdaq-100.contractSpecs.html
[cme-nq-margin]: https://www.cmegroup.com/markets/equities/nasdaq/e-mini-nasdaq-100.margins.html
[cme-esg]: https://www.cmegroup.com/trading/equity-index/us-index/e-mini-sp-500-esg-futures-frequently-asked-questions.html
[cme-options]: https://www.cmegroup.com/articles/2025/equity-index-options-state-of-play.html
[wp-micro]: https://waypointquant.com/research/statistics/bid-ask-spread/micro-vs-e-mini
[wp-year]: https://waypointquant.com/research/statistics/bid-ask-spread/by-year
[wp-nq]: https://waypointquant.com/research/statistics/bid-ask-spread/nq-futures
[wp-size]: https://waypointquant.com/research/statistics/order-size-and-price
