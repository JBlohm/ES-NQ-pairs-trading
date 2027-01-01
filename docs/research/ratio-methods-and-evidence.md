# Ratio methods and ES/NQ mean-reversion evidence

Research for issue #4, as of 2027-01-01. Literature only: no backtests were run. Terms follow `GLOSSARY.md`; papers call the Ratio "hedge ratio" or "spread ratio".

How each source was read is marked: **[full]** full text, relevant sections read; **[abstract]** abstract only; **[excerpt]** seen only as a search-engine excerpt, not opened. Sentences starting with "Inference:" are ours, not the source's.

## Summary

1. **Direct evidence on ES against NQ is thin.** We found no peer-reviewed or working paper that tests mean-reversion trading of the two after costs. That is the result of a limited search, not proof that none exists.
2. **The closest academic support is old and is not a trading test.** One study found the S&P 500, Nasdaq-100 and DJIA cointegrated after the 2000–2001 crash [1]. Published in 2007, it says nothing about recent years or profit.
3. **The little recent evidence is negative, but weak.** An unreviewed GitHub project found QQQ/SPY not cointegrated in 2022–2023 and a negative Sharpe ratio in 2024 [2].
4. **Wider evidence argues for caution.** Pairs trading in US stocks became much less profitable over time and after costs [3][4][5]. The one index-futures study we could read in full (FTSE 100 against FTSE Mid 250) turned from profit to loss after costs once only whole contracts at a fixed ratio were allowed [6].
5. **Market neutrality and a stationary Spread are different goals.** The first calls for a Ratio from *returns*, the second for one from *price levels*. Theory says short holding periods should lean on return correlation, and only long ones on cointegration [7].
6. **Shortlist:** rolling regression on returns (main candidate), volatility-weighted, equal notional (baseline), and a Kalman filter on returns (challenger). Use cointegration as a diagnostic, not to set the Ratio.

## 1. Two goals, two kinds of Ratio

| | Market-neutral (the map's choice) | Stationary Spread |
|---|---|---|
| Question | Which Ratio makes profit insensitive to the overall market? | Which Ratio makes a combination of prices return to a stable mean? |
| Estimated from | Returns | Price levels (usually logs) |
| Natural methods | Return regression, volatility weighting | Cointegration, Kalman filter on levels |
| Does not guarantee | That the Spread reverts | That the Position is market-neutral |

Gatarek and Johansen derive the minimum-variance hedge for cointegrated assets. It depends strongly on the holding period: correlation dominates for short holdings, and the hedge only reaches the cointegrating vector at an infinite horizon [7, full paper available, abstract and introduction read].

Inference: Positions here last hours to days, so a returns-based Ratio fits both the map's goal and this result. It also means that a Ratio chosen for neutrality can leave a Spread that trends. Whether the Spread reverts must be tested separately.

## 2. Ratio methods

Notation: `P` is the futures price, `V` the dollar value of a Leg, `σ` the volatility of returns, `ρ` their correlation. One ES point is worth $50 and one NQ point $20 [8, full]. Once the dollar values are chosen:

`NQ contracts per ES contract = (V_NQ / V_ES) × (50 × P_ES) / (20 × P_NQ)`

### 2.1 Equal notional

- **Rule:** `V_NQ = V_ES`.
- **Documented use:** CME's white paper defines the spread ratio as one contract's notional value divided by the other's, about 10 S&P to 13 Nasdaq contracts in its dated example [9, excerpt]. Gatev et al. also put one dollar into each side [34, full].
- **Assumption:** both sides react equally to the market.
- **Failure mode:** that assumption looks wrong here. Nasdaq reports annualized volatility of 22.9% for the Nasdaq-100 and 20.1% for the S&P 500 since the end of 2007 [10, excerpt]. An IBKR strategist describes the Nasdaq-100 as moving roughly in tandem with the S&P 500 but with a higher beta [11, full; practitioner article]. Inference: an equal-notional Pair is dollar-neutral, not Market-neutral; short NQ leaves it net short the market, long NQ net long.
- **Also:** equality drifts after entry as prices move [11].

### 2.2 Volatility-weighted

- **Rule:** `V_NQ / V_ES = σ_ES / σ_NQ`, both over the same past window.
- **Documented use:** we found no original paper proposing exactly this for an index pair. Its components are standard: Frazzini and Pedersen estimate beta as `ρ × σ_asset / σ_market`, with volatility over one year and correlation over five, because correlation appears to move more slowly [12, full].
- **Assumption:** correlation is close to 1, or at least stable enough to ignore.
- **Failure modes:** it ignores correlation, so it equalizes risk, not market exposure. It also reacts late to volatility jumps.
- **Warning if correlation is added with a different window:** Novy-Marx and Velikov show that mixing the one- and five-year windows gives betas that are predictably biased by market volatility. The market's own beta should be 1, but varied with a standard deviation of 0.09, and the resulting portfolio was not market-neutral [13, full].

### 2.3 Rolling regression on returns

- **Rule:** regress NQ returns on ES returns over a past window; then `V_NQ / V_ES = 1 / β`, with `β = ρ × σ_NQ / σ_ES`.
- **Documented use:** Avellaneda and Lee model one asset's return as beta times another's plus a mean-reverting residual, go long one dollar against beta dollars, and use a 60-day window [14, full].
- **Assumptions:** a linear relationship that stays stable over the window, and a suitable stand-in for "the market" (here ES).
- **Evidence for keeping it simple:** across ten spot/futures markets, including stock index futures, daily re-estimated OLS beat a constant-correlation GARCH model out of sample; the authors suggest the GARCH forecasts were too variable [15, abstract]. OLS also beat eight GARCH variants for Korean index futures [16, abstract]. Against this, a study on S&P 500 and Nasdaq-100 futures reports better hedging from GARCH in the short term and Markov switching in the long term [17, excerpt]. All three hedge an index with its own futures, not ES with NQ.
- **Failure modes:**
  - *Window length:* short windows are noisy, long ones stale. In one textbook example a two-year rolling regression (on price levels) swung between 0.6 and 1.2 [18, full].
  - *Direction:* regressing ES on NQ instead gives `V_NQ / V_ES = ρ × σ_ES / σ_NQ`. Inference (algebra): the two answers differ by the factor `ρ²`, and volatility weighting lies exactly between them. At `ρ = 0.95` the two regressions differ by about 10%.
  - *Very short bars:* measured correlation falls as the sampling interval shrinks (the Epps effect), partly because prices do not update at the same moment [19, abstract and introduction]. Inference: this matters little for hourly or daily ES/NQ bars, more for one-minute bars.

### 2.4 Cointegration

- **Rule:** regress log price on log price and test whether the residual is stationary (Engle–Granger [20, abstract]), or use the Johansen procedure. The coefficient becomes the Ratio.
- **Goal:** a stationary Spread, **not** market neutrality.
- **Assumption:** a stable long-run equilibrium between the two price levels.
- **Failure modes:**
  - *Regime shifts:* the power of the standard test "falls sharply" when the relationship breaks; Gregory and Hansen propose tests that allow one break at an unknown date [21, abstract].
  - *Passing proves little.* In Pandini's study (trained 2007–2017, tested 2018–2025), Netherlands/France ETFs passed the test and then trended apart: Sharpe ratio 0.40 before costs, about zero after [22, full; not peer-reviewed].
  - *The theory is implausible for stocks:* true cointegration would imply very high Sharpe ratios, and there is little evidence for it among stock pairs [23, abstract].
- **Specific reason for doubt here:** the two indices follow different rules. The Nasdaq-100 holds only non-financial Nasdaq companies, and its weights are capped: if companies above 4.5% together reach 48%, they are cut to 40% at a rebalance [24, full]. A special rebalance took effect on 2023-07-24 [25, full]. Inference: neither index is anchored to the other, unlike two funds on the same index.

### 2.5 Kalman filter

Two different models share this name:

- **Filtering the Spread.** Elliott et al. model the Spread itself as a hidden mean-reverting process observed with noise [26, abstract]. This does not set a Ratio. Triantafyllopoulos and Montana let the parameters vary with time and monitor whether mean reversion currently holds; for gold against gold-miner ETFs it held only in part of the sample [27, full].
- **Tracking the Ratio.** The Ratio and mean are hidden states that follow random walks; the regression is the observation [18].

Applied to price levels, the second version targets a stationary Spread. Applied to returns, it gives a time-varying beta and targets market neutrality.

- **Assumptions:** Gaussian noise, random-walk coefficients, and a well-chosen speed of adaptation.
- **Failure modes:**
  - *Adaptation speed decides the result.* Faster tracking shrinks the Spread's variance, and profit can disappear after costs. The textbook example set the speed by trial and error and ignored costs; most of its advantage came from early 2020, and the filter traded far more [18].
  - *It can adapt the signal away.* Inference: a moving mean and Ratio absorb a real divergence, so a loss can look like reversion.
  - *It does not rescue a broken pair.* For PepsiCo/Coca-Cola from 2023, the Kalman filter lost about $33,000 and rolling regression about $27,000, the latter similar to the fixed ratio. There were only five and one trades [28, full; arXiv preprint].

## 3. Evidence on mean reversion

### 3.1 S&P 500 against Nasdaq-100

**For**

- Hseu, Chung and Sun (2007) find the S&P 500, Nasdaq-100 and DJIA cointegrated after the March 2000–March 2001 crash. When the equilibrium is disturbed, the Nasdaq-100 is the one that adjusts [1, abstract]. Limits: three indices, an old sample, no trading rule or costs in the abstract.
- The returns are closely related. CME reports a weekly correlation of about 0.92 for 2007 to April 2014 [9, excerpt]; IBKR's strategist found an R² of 0.90 or more in almost all variants he tried [11]. **High correlation is not evidence of mean reversion.**

**Against**

- **QQQ/SPY test, 2022–2024** [2, full; unreviewed GitHub project]: cointegration p-value 0.29 on 2022–2023, estimated half-life 29 days, Sharpe ratio −0.42 in 2024. The fit covers two years, the test one, costs are unclear, and the backtest code was later corrected. Treat it as a hint only.
- **ETF replication, 2000–2024** [29, readme only; unreviewed]: a project applying Chen and Alexiou's method, with QQQ and SPY in its universe, reports "no demonstrable edge" on liquid US index ETFs. Correcting lookahead moved its Sharpe ratio from +0.43 to −0.72. Its rules included a stop exit, which this project does not use, and it reports no separate QQQ/SPY result.
- **Persistent drift.** Nasdaq reports total returns from the end of 2007 to the end of 2025 of 1342% for the Nasdaq-100 and 560% for the S&P 500 [10, excerpt]. Inference: that is a relative drift of about 4% a year, which does not look like a price ratio with a fixed mean. It does not rule out reversion over hours or days around a moving mean. These are index returns, not futures returns.
- **Dow against S&P 500**, a comparable index pair, clearly failed the test for 2007–2017 (p = 0.99) [22].

### 3.2 Other index pairs and ETFs

- **FTSE 100 against FTSE Mid 250 futures, 1994–1996** [6, full, chapter 6; published version 30, abstract]. This is the closest study in design. Its signal was deviation from *theoretical fair value*, not a statistical mean, which limits the comparison.
  - With fractional contracts and exactly equal notional: 166 trades, average holding 11.8 days, £81,052 profit before costs and £25,016 after.
  - With whole contracts at a fixed 5:2 ratio: £108,025 before costs, **a loss of £15,983 after**.
  - The author blames the drifting ratio and the difficulty of closing early; two contract periods held over a month on average lost more than £80,000 together.
- **S&P 500 against NYSE Composite futures, 1982–1986:** mispricing exceeded costs in only one week [31, as summarized in 6].
- **30 ETF pairs, 2000–2024:** short trading windows in which cointegration holds "limit long-term profitability", and success depends on its stability [32, abstract]. We could not confirm whether QQQ/SPY is among the pairs.
- **Country ETFs, 2018–2025:** a 10 basis point cost cut the Australia/Canada Sharpe ratio from 0.51 to 0.13; other spreads stayed positive [22].

### 3.3 US stocks: profit, costs and decay

| Study | Period | Finding |
|---|---|---|
| Gatev et al. [3, abstract] | 1962–2002 | Up to 11% a year, typically above conservative cost estimates |
| Do and Faff 2010 [4, abstract] | 1962–2009 | Top 20 pairs, per month: 0.86% (1962–88), 0.37% (1989–2002), 0.24% (2003–09); strong in long turbulent periods |
| Do and Faff 2012 [33, abstract] | 1963–2009 | About 0.30% a month after costs for well-matched pairs, but largely unprofitable after 2002 |
| Rad et al. [5, full] | 1962–2014 | Cointegration method: 0.85% a month before costs, 0.33% after; fewer opportunities from 2009; better in volatile periods |
| Avellaneda and Lee [14, abstract] | 1997–2007 | ETF-based Sharpe ratio 1.1 after costs, weaker since 2002 |

- **Timing matters.** In an earlier draft of Gatev et al., waiting one day before trading cut the top five pairs' average excess return from 5.98% to 3.99% [34]. Part of the apparent profit was the bid-ask bounce.
- **Limited transfer.** These studies diversify over many pairs chosen from thousands of stocks. This project has one fixed Pair. On the other hand, ES and NQ are far cheaper to trade than the stocks studied.

### 3.4 What this means for the Go or No-go

The literature supports neither a Go nor a No-go by itself. It justifies a modest prior: short-term reversion is possible, but nothing we found shows that it survives costs for this Pair, and nothing we found suggests that the map's required Sharpe ratio of 1.0 is a likely outcome. The project's own test has to carry the decision.

## 4. Lookahead pitfalls for every method

- **Use completed bars only.** A Ratio for an entry during the Session may use daily returns up to the previous close, not today's.
- **Separate decision and fill.** A signal from a bar's close cannot be filled at that same close without a stated assumption.
- **Fix the Ratio at entry.** Recalculating it during a Position changes the profit being measured. Thresholds and the Spread's mean must also come from data before entry.
- **Use actual contract prices for notional value.** Inference: back-adjusted continuous prices shift past levels using later Rolls. They distort percentage returns and price ratios. Calculate returns within one contract and leave out the jump at a Roll.
- **Align the two series.** Use the same timestamps for ES and NQ; never pair a fresh price with a stale one.
- **Choose windows and parameters before the Final Test.** Picking the best of many windows is lookahead too. In the PepsiCo/Coca-Cola study, 901 policies were tried, and the best result was then not convincing [28].

## 5. Shortlist

The parameter values are our suggestions, to be fixed before testing. None is a documented optimum for ES/NQ. About four years of data makes windows longer than a year costly.

| | A. Rolling return regression | B. Volatility-weighted | C. Equal notional | D. Kalman filter on returns |
|---|---|---|---|---|
| **Role** | Main candidate | Simple alternative | Baseline | Challenger |
| **Targets** | Market neutrality | Equal risk per Leg; near market neutrality if correlation is high | Neither; dollar neutrality only | Market neutrality |
| **Inputs** | Past ES and NQ returns; prices at entry | Past ES and NQ volatility; prices at entry | Prices at entry | Past ES and NQ returns; prices at entry |
| **Parameters** | Window (60, 120, 250 days); return interval (daily first) | Window (20, 60, 120 days) | None | Adaptation speed; starting values |
| **Specific pitfalls** | Including the entry day; choosing the regression direction by profit | Including the entry-day move; different windows for the two Legs | Notional from back-adjusted prices | Using the *smoothed* estimate (it sees the future) instead of the one-step-ahead forecast; fitting noise settings on the whole sample |

**Not on the shortlist: cointegration and a Kalman filter on price levels.** Both target a stationary Spread, not the market neutrality the map chose, and [7] gives them little weight at short holding periods. They remain useful as a diagnostic: test on past data whether the Spread built with A, B or C reverts, and how fast.

**How to choose between them**

1. Compare *neutrality*, not profit: for each method, measure how much the Pair's return over the intended holding period still depends on ES's return, including in volatile months. This matches the map's rule against choosing the Ratio by backtest result.
2. Prefer the simplest method if the differences are small.
3. Round to tradable contracts before comparing. MES and MNQ allow finer Ratios, and the FTSE study shows that crude whole-contract ratios can decide the outcome [6].

## 6. Open points

- **What counts as "the market"?** We assume ES. Another reference, such as an equal mix of ES and NQ, would change the Ratio.
- **Not read in full:** [1], [17] and [32] are the most relevant papers of which we saw only an abstract or excerpt. [32] might contain a QQQ/SPY result.
- **CME material not opened.** CME's website refused automated access, so [9] rests on search excerpts. Check it by hand before relying on its numbers.
- **Nasdaq performance figures** [10] also come from an excerpt and from the index provider itself.

## Sources

1. Hseu, Chung, Sun (2007), *Price Discovery across the Stock Index Futures and the ETF Markets*, Review of Pacific Basin Financial Markets and Policies 10(2). <https://ideas.repec.org/a/wsi/rpbfmp/v10y2007i02ns0219091507001045.html>
2. AutoTrader-AgentEdge, GitHub issue 546 (2026), unreviewed. <https://github.com/iAmGiG/AutoTrader-AgentEdge/issues/546>
3. Gatev, Goetzmann, Rouwenhorst (2006), *Pairs Trading: Performance of a Relative-Value Arbitrage Rule*, Review of Financial Studies 19(3). <https://ideas.repec.org/a/oup/rfinst/v19y2006i3p797-827.html>
4. Do, Faff (2010), *Does Simple Pairs Trading Still Work?*, Financial Analysts Journal 66(4). <https://ideas.repec.org/a/taf/ufajxx/v66y2010i4p83-95.html>
5. Rad, Low, Faff (2016), *The profitability of pairs trading strategies: distance, cointegration and copula methods*, Quantitative Finance 16(10). <https://randlow.github.io/2016_QF_PairsTrading.pdf>
6. Butterworth, *Issues in stock index futures trading: evidence for the FTSE-100 and FTSE-mid 250 contracts*, doctoral thesis, Durham University (1998), chapter 6. <https://etheses.durham.ac.uk/id/eprint/5027>
7. Gatarek, Johansen (2014), *Optimal hedging with the cointegrated vector autoregressive model*, CREATES Research Paper 2014-40. <https://repec.econ.au.dk/repec/creates/rp/14/rp14_40.pdf>
8. TradeStation, *Equity Index Futures Spread Trading* (broker article; used for contract multipliers). <https://www.tradestation.com/learn/futures-education-center/equity-index-futures-spread-trading/>
9. CME Group, *Stock Index Spread Opportunities*. <https://www.cmegroup.com/education/whitepapers/stock-index-spread-opportunities.html>
10. Nasdaq, *When Performance Matters: Nasdaq-100 vs. S&P 500, Q4 2025*. <https://www.nasdaq.com/articles/when-performance-matters-nasdaq-100-vs-s-and-p-500-q4-2025>
11. Sosnick, Interactive Brokers (2022-08-22), *The Most Basic Pairs Trade*. <https://www.interactivebrokers.com/campus/traders-insight/securities/stocks/the-most-basic-pairs-trade/>
12. Frazzini, Pedersen (2014), *Betting Against Beta*, Journal of Financial Economics 111(1), section 3.1. <https://research-api.cbs.dk/ws/portalfiles/portal/60082899/lasse_heje_pedersen_et_al_betting_against_beta_publishersversion.pdf>
13. Novy-Marx, Velikov (2018 draft), *Betting Against Betting Against Beta*. <https://mysimon.rochester.edu/novy-marx/research/BABAB.pdf>
14. Avellaneda, Lee (2008 draft; published 2010), *Statistical Arbitrage in the U.S. Equities Market*. <https://math.nyu.edu/~avellane/AvellanedaLeeStatArb071008.pdf>; abstract: <https://ideas.repec.org/a/taf/quantf/v10y2010i7p761-782.html>
15. Lien, Tse, Tsui (2002), *Evaluating the hedging performance of the constant-correlation GARCH model*, Applied Financial Economics 12(11). <https://ideas.repec.org/a/taf/apfiec/v12y2002i11p791-798.html>
16. Hasan, Choudhry, Zhang (2020), *An Econometric Investigation of Hedging Performance of Stock Index Futures in Korea*. <https://kar.kent.ac.uk/69240/>
17. Chiu, Wu, Chen, Cheng (2005), *Hedging with Floor-Traded and E-mini Stock Index Futures*, Quarterly Journal of Business and Economics 44(3–4). <https://www.econbiz.de/Record/hedging-with-floor-traded-and-e-mini-stock-index-futures/10006235271>
18. Palomar, *Portfolio Optimization* (textbook), section 15.6. <https://bookdown.org/palomar/portfoliooptimizationbook/15.6-kalman-pairs-trading.html>
19. Chang, Pienaar, Gebbie, *Detecting discrete processes with the Epps effect*. <https://arxiv.org/abs/2005.10568>
20. Engle, Granger (1987), *Co-integration and Error Correction*, Econometrica 55(2). <https://econpapers.repec.org/RePEc:ecm:emetrp:v:55:y:1987:i:2:p:251-76>
21. Gregory, Hansen (1992 working paper; published 1996), *Residual-based Tests for Cointegration in Models with Regime Shifts*. <https://econpapers.repec.org/RePEc:qed:wpaper:862>
22. Pandini (2026), *Stationary, But Not Profitable?* <https://mma.prnewswire.com/media/2965868/2026_00G__StationaryButNotProfitable_ACriticalLookatPairsTrading_DavidePandini.pdf?p=pdf>
23. Farago, Hjalmarsson (2019), *Stock Price Co-Movement and the Foundations of Pairs Trading*, Journal of Financial and Quantitative Analysis 54(2). <https://ideas.repec.org/a/cup/jfinqa/v54y2019i02p629-665_00.html>
24. Nasdaq, *Nasdaq-100 Index Methodology* (file dated 2026-04-30). <https://indexes.nasdaqomx.com/docs/methodology_NDX.pdf>
25. Nasdaq (2023-07-07), *The Nasdaq-100 Index Special Rebalance*. <https://indexes.nasdaqomx.com/docs/NDX_SpecialRebalance_2023.pdf>
26. Elliott, van der Hoek, Malcolm (2005), *Pairs trading*, Quantitative Finance 5(3). <https://ideas.repec.org/a/taf/quantf/v5y2005i3p271-276.html>
27. Triantafyllopoulos, Montana (2009), *Dynamic modeling of mean-reverting spreads for statistical arbitrage*. <https://arxiv.org/abs/0808.1710>
28. Graziano (2026), *From Cointegration to Out-of-Sample Failure: A Pairs-Trading Case Study on PEP/KO*. <https://arxiv.org/abs/2609.35359>
29. DevMindset21, *Cointegration-Based ETF Pairs Trading*, GitHub, unreviewed. <https://github.com/DevMindset21/Cointegration-Pairs-Trading>
30. Butterworth, Holmes (2002), *Inter-market spread trading: evidence from UK index futures markets*, Applied Financial Economics 12(11). <https://ideas.repec.org/a/taf/apfiec/v12y2002i11p783-790.html>
31. Billingsley, Chance (1988), *The pricing and performance of stock index futures spreads*, Journal of Futures Markets 8(3). <https://econpapers.repec.org/RePEc:wly:jfutmk:v:8:y:1988:i:3:p:303-318>
32. Chen, Alexiou (2025), *Cointegration-based pairs trading: identifying and exploiting similar exchange-traded funds*, Journal of Asset Management 26(5). <https://ideas.repec.org/a/pal/assmgt/v26y2025i5d10.1057_s41260-025-00416-0.html>
33. Do, Faff (2012), *Are pairs trading profits robust to trading costs?*, Journal of Financial Research. <https://strathprints.strath.ac.uk/41722/>
34. Gatev, Goetzmann, Rouwenhorst (1999), NBER Working Paper 7032. <https://www.nber.org/papers/w7032>
