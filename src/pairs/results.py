"""The figures of a backtest by which Go is decided, calculated as the locked test rules say (issue #6)."""

import math
from datetime import date
from statistics import mean, stdev

from pairs.backtest import FINAL_TEST_START, Result
from pairs.costs import FUTURES, CostLevel

SESSIONS_PER_YEAR = 252
RISK_LIMIT = 25_000


def daily_profits(result: Result) -> dict[date, float]:
    """Profit or loss of each day after costs, from one Session's close to the next."""
    profits = {}
    values = iter(result.values)
    upcoming = next(values, None)
    now = before = 0.0
    for session in result.sessions:
        while upcoming and upcoming.end <= session.close:
            now = upcoming.profit
            upcoming = next(values, None)
        profits[session.day] = now - before
        before = now
    return profits


def sharpe_ratio(result: Result) -> float:
    """Per year, without deducting interest. NaN, which meets no criterion, if the profit never varies."""
    days = list(daily_profits(result).values())
    deviation = stdev(days) if len(days) > 1 else 0.0
    return mean(days) / deviation * math.sqrt(SESSIONS_PER_YEAR) if deviation else math.nan


def max_drawdown(result: Result) -> float:
    """The largest loss from a peak, valued at the close of every 5-minute bar, overnight included."""
    peak = largest = 0.0
    for value in result.values:
        peak = max(peak, value.profit)
        largest = max(largest, peak - value.profit)
    return largest


def profit_between(result: Result, first: date, last: date) -> float:
    return sum(profit for day, profit in daily_profits(result).items() if first <= day <= last)


def profit_without_best(result: Result) -> float:
    """Without the best 5% of Positions, rounded up and at least 3."""
    removed = max(3, math.ceil(len(result.positions) / 20))
    return sum(sorted((p.profit for p in result.positions), reverse=True)[removed:])


def _total(result: Result) -> float:
    return sum(daily_profits(result).values())


def missed_criteria(base: Result, stress: Result) -> list[str]:
    """The Go criteria that one strategy misses in the period it was run on; empty if it meets them all.

    `base` and `stress` are the same run at the two cost levels. Small parameter changes are not covered:
    they need runs of their own."""
    if (base.costs, stress.costs) != (CostLevel.BASE, CostLevel.STRESS):
        raise ValueError("needs one result with base and one with stress costs")
    final_test = base.sessions[0].day >= FINAL_TEST_START
    min_sharpe, min_positions = (1.0, 20) if final_test else (1.3, 60)
    sharpe, drawdown, count = sharpe_ratio(base), max_drawdown(base), len(base.positions)
    checks = [
        (_total(base) > 0, "profit after base costs is not above 0"),
        (_total(stress) > 0, "profit after stress costs is not above 0"),
        (sharpe >= min_sharpe, f"Sharpe ratio {sharpe:.2f}, not at least {min_sharpe}"),
        (drawdown < RISK_LIMIT, f"maximum drawdown ${drawdown:,.0f}, not below ${RISK_LIMIT:,}"),
        (count >= min_positions, f"{count} Positions, not at least {min_positions} Positions"),
    ]
    if not final_test:
        for year in (2025, 2026):
            profit = profit_between(base, date(year, 1, 1), date(year, 12, 31))
            checks.append((profit > 0, f"profit in {year} is not above 0"))
        checks.append((profit_without_best(base) > 0, "profit without the best Positions is not above 0"))
    return [message for met, message in checks if not met]


def describe(result: Result) -> str:
    """The figures as text, with the costs they assume."""
    days = result.sessions
    costs = "; ".join(
        f"{f.symbol}: fees ${f.fees:.2f}, slippage {f.slippage_ticks(result.costs)} ticks" for f in FUTURES
    )
    return "\n".join(
        [
            f"{days[0].day} to {days[-1].day}, {len(days)} Sessions, {len(result.positions)} Positions",
            f"Profit after {result.costs} costs: ${_total(result):,.0f}",
            f"Sharpe ratio: {sharpe_ratio(result):.2f}",
            f"Maximum drawdown: ${max_drawdown(result):,.0f}",
            f"Costs per contract and round trip: {costs}",
        ]
    )
