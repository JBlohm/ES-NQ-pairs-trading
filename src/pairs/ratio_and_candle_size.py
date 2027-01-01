"""Compares Ratio methods by how Market-neutral they keep the Pair (issue #8). The rules are in
docs/research/ratio-and-candle-size.md. Uses the Development Period only and shows no profit.

Run with `uv run python -m pairs.ratio_and_candle_size`."""

import math
import random
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from itertools import pairwise
from pathlib import Path

from pairs.backtest import FINAL_TEST_START, FORCED_CLOSE
from pairs.bars import read_contracts, read_sessions
from pairs.calendar import Session, trade_date
from pairs.costs import ES, MES, MNQ, NQ, CostLevel, Future, Leg
from pairs.front_month import FrontBar, front_month, session_candles

DATA = Path("data")
HOUR = timedelta(hours=1)
CANDLES = {"1h": HOUR, "30m": timedelta(minutes=30), "15m": timedelta(minutes=15)}
WINDOWS = (20, 40, 60)
DRIFTS = (0.005, 0.01, 0.02)
HOLDING = (1, 3, 5)
WARM_UP = 60
LAST_ENTRY = timedelta(minutes=75)  # before the close
BLOCK = 10

type Return = tuple[float, float]  # ES, NQ
type Ratios = list[float]  # `b` per Session, known before the Session opens; NaN during the warm-up


@dataclass(frozen=True)
class Data:
    sessions: list[Session]
    es: list[FrontBar]
    nq: list[FrontBar]


@dataclass(frozen=True)
class Test:
    """One test Position: the Session of its entry, its real entry prices and the returns until its exit."""

    session: int
    es_price: float
    nq_price: float
    es: float
    nq: float


def load() -> Data:
    sessions = [s for s in read_sessions(DATA / "sessions.csv") if s.day < FINAL_TEST_START]
    es, nq = (
        [b for b in front_month(read_contracts(DATA / "bars" / name)) if trade_date(b.bar.start) < FINAL_TEST_START]
        for name in ("ES", "NQ")
    )
    return Data(sessions, es, nq)


def candle_returns(data: Data, length: timedelta) -> list[list[Return]]:
    """Per Session: the move since the last close first (none in the first Session), then one return per candle."""
    days: dict[date, list[Return]] = {s.day: [] for s in data.sessions}
    last: Return | None = None
    candles = zip(
        session_candles(data.es, data.sessions, length), session_candles(data.nq, data.sessions, length), strict=True
    )
    for es, nq in candles:
        assert es.end == nq.end
        day = days[trade_date(es.end)]
        opens = es.bar.open * es.factor, nq.bar.open * nq.factor
        closes = es.bar.close * es.factor, nq.bar.close * nq.factor
        if last and not day:
            day.append((opens[0] / last[0] - 1, opens[1] / last[1] - 1))
        day.append((closes[0] / opens[0] - 1, closes[1] / opens[1] - 1))
        last = closes
    return list(days.values())


def daily_returns(data: Data) -> list[list[Return]]:
    def total(day: list[Return]) -> Return:
        return math.prod(1 + r[0] for r in day) - 1, math.prod(1 + r[1] for r in day) - 1

    return [[total(day)] for day in candle_returns(data, HOUR)]


def slope(x: Sequence[float], y: Sequence[float]) -> float:
    mx, my = sum(x) / len(x), sum(y) / len(y)
    return sum((a - mx) * (b - my) for a, b in zip(x, y, strict=True)) / sum((a - mx) ** 2 for a in x)


def volatility_ratio(x: Sequence[float], y: Sequence[float]) -> float:
    return math.sqrt(slope(x, y) / slope(y, x))  # the covariance cancels out


def rolling(days: list[list[Return]], window: int, estimate: Callable[[list[float], list[float]], float]) -> Ratios:
    result = [math.nan] * min(window, len(days))
    for i in range(window, len(days)):
        past = [r for day in days[i - window : i] for r in day]
        result.append(estimate([r[0] for r in past], [r[1] for r in past]))
    return result


def kalman(days: list[list[Return]], drift: float) -> Ratios:
    """The noise of the overnight move and of candles is tracked separately, with a half-life of 20 Sessions."""
    b, variance, result = 1.0, 0.25, []
    first = [r for day in days[:5] for r in day]
    noise = [sum((y - x) ** 2 for x, y in first) / len(first)] * 2
    for day in days:
        result.append(b)
        for i, (x, y) in enumerate(day):
            kind = 0 if i == 0 else 1
            keep = 0.5 ** (1 / 20 if kind == 0 else 1 / (20 * (len(day) - 1)))
            variance += drift**2 / len(day)
            error = y - b * x
            gain = variance * x / (variance * x * x + noise[kind])
            b += gain * error
            variance *= 1 - gain * x
            noise[kind] = keep * noise[kind] + (1 - keep) * error**2
    return result


def test_positions(data: Data, holding: int, first: int = WARM_UP) -> list[Test]:
    es, nq = ({b.bar.start: b for b in bars} for bars in (data.es, data.nq))
    tests = []
    for i in range(first, len(data.sessions) - holding + 1):
        end = data.sessions[i + holding - 1].close - FORCED_CLOSE
        start = data.sessions[i].open + HOUR
        while start <= data.sessions[i].close - LAST_ENTRY:
            a, b, c, d = es[start], nq[start], es[end], nq[end]
            if a.last_trade == c.last_trade:  # otherwise a Roll lies between
                move = c.bar.open / a.bar.open - 1, d.bar.open / b.bar.open - 1
                tests.append(Test(i, a.bar.open, b.bar.open, *move))
            start += HOUR
    return tests


def leftover(tests: Iterable[Test], b: Ratios) -> float:
    squares = [(t.nq - b[t.session] * t.es) ** 2 for t in tests]
    return math.sqrt(sum(squares) / len(squares))


def best_constant(tests: Sequence[Test]) -> float:
    return sum(t.es * t.nq for t in tests) / sum(t.es**2 for t in tests)


def score(tests: dict[int, list[Test]], b: Ratios) -> float:
    parts = [leftover(ts, b) / leftover(ts, [best_constant(ts)] * len(b)) for ts in tests.values()]
    return sum(parts) / len(parts)


def exposure(tests: Sequence[Test], b: Ratios) -> float:
    return slope([t.es for t in tests], [t.es - t.nq / b[t.session] for t in tests])


def bootstrap(tests: dict[int, list[Test]], one: Ratios, other: Ratios, rounds: int = 2000) -> tuple[float, float]:
    """90% interval of score(one) - score(other). Blocks are drawn with replacement."""
    random.seed(8)
    blocks = range(len(one) // BLOCK + 1)
    sums = {h: {k: [0.0, 0.0, 0.0, 0.0, 0.0] for k in blocks} for h in tests}
    for h, ts in tests.items():
        for t in ts:
            s = sums[h][t.session // BLOCK]
            parts = (t.nq - one[t.session] * t.es) ** 2, (t.nq - other[t.session] * t.es) ** 2
            for i, value in enumerate((*parts, t.es**2, t.es * t.nq, t.nq**2)):
                s[i] += value
    used = [k for k in blocks if any(sums[h][k][2] for h in tests)]
    found = []
    for _ in range(rounds):
        drawn = random.choices(used, k=len(used))  # noqa: S311  # statistics, not security
        difference = 0.0
        for h in tests:
            a, b, xx, xy, yy = (sum(sums[h][k][i] for k in drawn) for i in range(5))
            difference += (math.sqrt(a) - math.sqrt(b)) / math.sqrt(yy - xy * xy / xx) / len(tests)
        found.append(difference)
    found.sort()
    return found[rounds // 20], found[-rounds // 20]


def combinations(data: Data) -> dict[str, Ratios]:
    n = len(data.sessions)
    returns = {name: candle_returns(data, length) for name, length in CANDLES.items()} | {"daily": daily_returns(data)}
    result = {"C equal notional": [1.0] * n}
    for name, days in returns.items():
        for w in WINDOWS:
            result[f"B volatility {name} {w}"] = rolling(days, w, volatility_ratio)
        for w in WINDOWS:
            result[f"A regression {name} {w}"] = rolling(days, w, slope)
        for q in DRIFTS:
            result[f"D Kalman {name} {q}"] = kalman(days, q)
    return result


def show_comparison(tests: dict[int, list[Test]], all_b: dict[str, Ratios]) -> None:
    best = min((name for name in all_b if "daily" not in name), key=lambda name: score(tests, all_b[name]))
    print(f"best: {best}\n")
    print("| Combination | Score | Difference to the best, 90% interval | Exposure 1 | 3 | 5 Sessions | Acceptable |")
    print("|---|---|---|---|---|---|---|")
    for name, b in all_b.items():
        low, high = bootstrap(tests, b, all_b[best])
        exposures = [exposure(ts, b) for ts in tests.values()]
        good = score(tests, b) <= score(tests, all_b[best]) + 0.01 and max(map(abs, exposures)) <= 0.05
        cells = " | ".join(f"{e:+.3f}" for e in exposures)
        verdict = "yes" if good else "no"
        print(f"| {name} | {score(tests, b):.4f} | {low:+.4f} to {high:+.4f} | {cells} | {verdict} |")


def show_stability(data: Data, tests: dict[int, list[Test]], all_b: dict[str, Ratios], names: list[str]) -> None:
    print("\nbest constant b with hindsight:", {h: round(best_constant(ts), 3) for h, ts in tests.items()})
    print("\n| Combination | Lowest b | Highest b | Typical change per Session | Largest change in 5 Sessions |")
    print("|---|---|---|---|---|")
    for name in names:
        b = all_b[name][WARM_UP:]
        steps = [abs(y - x) for x, y in pairwise(b)]
        five = max(abs(y - x) for x, y in zip(b, b[5:], strict=False))
        print(f"| {name} | {min(b):.3f} | {max(b):.3f} | {sum(steps) / len(steps):.4f} | {five:.3f} |")
    quarters = sorted({quarter(data.sessions[t.session].day) for t in tests[3]})
    print("\n| Quarter | NQ move per 1% ES, 3 Sessions | " + " | ".join(f"exposure {n}" for n in names) + " |")
    print("|---" * (len(names) + 2) + "|")
    for q in quarters:
        ts = [t for t in tests[3] if quarter(data.sessions[t.session].day) == q]
        cells = " | ".join(f"{exposure(ts, all_b[n]):+.3f}" for n in names)
        print(f"| {q} | {slope([t.es for t in ts], [t.nq for t in ts]):.3f} | {cells} |")


def quarter(day: date) -> str:
    return f"{day.year} Q{(day.month + 2) // 3}"


def show_rounding(tests: list[Test], b: Ratios) -> None:
    """Exposure only from rounding the NQ side, if `b` were exactly right."""
    print("\n| ES side | NQ side | ES value | NQ contracts | Typical exposure | 95% below | Largest | Base | Stress |")
    print("|---|---|---|---|---|---|---|---|---|")
    sizes: list[tuple[Future, int, Future]] = [(ES, 1, NQ), (ES, 2, NQ), (ES, 3, NQ), (ES, 4, NQ)]
    sizes += [(MES, n, MNQ) for n in (1, 2, 3, 4, 5, 10, 20)] + [(ES, 1, MNQ), (ES, 2, MNQ)]
    for es, n, nq in sizes:
        errors, counts = [], []
        for t in tests:
            ideal = n * es.multiplier * t.es_price / b[t.session] / (nq.multiplier * t.nq_price)
            counts.append(max(1, round(ideal)))
            errors.append(abs(1 - counts[-1] / ideal))
        errors.sort()
        typical = round(sum(counts) / len(counts))
        value = sum(n * es.multiplier * t.es_price for t in tests) / len(tests)
        costs = " | ".join(f"${Leg(es, n).round_trip(c) + Leg(nq, typical).round_trip(c):.0f}" for c in CostLevel)
        cells = f"{sum(errors) / len(errors):.3f} | {errors[int(len(errors) * 0.95)]:.3f} | {errors[-1]:.3f}"
        print(f"| {n} {es.symbol} | {nq.symbol} | ${value:,.0f} | {min(counts)}-{max(counts)} | {cells} | {costs} |")


def show_side_check(data: Data) -> None:
    tests = {h: test_positions(data, h, first=120) for h in HOLDING}
    days = candle_returns(data, HOUR)
    print("\nside check, 1h candles, from Session 121 on:")
    print("| Window | B volatility | A regression |\n|---|---|---|")
    for w in (*WINDOWS, 120):
        print(
            f"| {w} | {score(tests, rolling(days, w, volatility_ratio)):.4f} | {score(tests, rolling(days, w, slope)):.4f} |"
        )


def show_without_april(data: Data, tests: dict[int, list[Test]], all_b: dict[str, Ratios]) -> None:
    calm = {h: [t for t in ts if data.sessions[t.session].day >= date(2025, 5, 1)] for h, ts in tests.items()}
    print("\nscores without entries in April 2025:")
    for name, b in all_b.items():
        print(f"- {name}: {score(calm, b):.4f}")


def main() -> None:
    data = load()
    tests = {h: test_positions(data, h) for h in HOLDING}
    print("last Session:", data.sessions[-1].day, "| first tested:", data.sessions[WARM_UP].day)
    print("test Positions:", {h: len(ts) for h, ts in tests.items()})
    all_b = combinations(data)
    show_comparison(tests, all_b)
    names = ["C equal notional", "B volatility 1h 20", "A regression 1h 20", "A regression 1h 60", "D Kalman 1h 0.02"]
    show_stability(data, tests, all_b, names)
    print("\nrounding with", names[2])
    show_rounding(tests[1], all_b[names[2]])
    show_without_april(data, tests, all_b)
    show_side_check(data)


if __name__ == "__main__":
    main()
