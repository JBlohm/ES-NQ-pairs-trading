"""Measures whether the Spread reverts (issue #9). The rules are in docs/research/spread-reversion.md.
Uses the Development Period only, without entry or exit rules and without strategy profit.

Run with `uv run python -m pairs.spread_reversion`."""

import math
import random
from bisect import bisect_right
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime

from pairs.backtest import FORCED_CLOSE
from pairs.bars import BAR_LENGTH
from pairs.costs import ES, MNQ, CostLevel, Leg
from pairs.front_month import FrontBar
from pairs.ratio_and_candle_size import HOUR, LAST_ENTRY, Data, Ratios, candle_returns, load, rolling, slope

WINDOW = 20
LOOKBACKS = (0, 1, 5, 20)  # Sessions; 0 is the last hour
HOLDING = (1, 3, 5)
SECOND_PERIOD = date(2026, 1, 1)
NEEDED = 1.3
ROUNDS = 2000

type Cell = tuple[int, int]  # lookback, holding


@dataclass(frozen=True)
class Sample:
    """One moment: the deviation in volatilities per Session, and what the Pair returned afterwards."""

    session: int
    late: bool  # in the second part of the Development Period
    deviation: float
    after: float


@dataclass(frozen=True)
class Figures:
    slopes: tuple[float, float]  # before and from SECOND_PERIOD
    strength: float
    dollars: float  # reversion after a deviation of twice its typical size

    def passes(self, costs: float) -> bool:
        return max(self.slopes) < 0 and self.dollars > costs and self.strength >= NEEDED


class Prices:
    """The last price known at a moment, comparable across a Roll."""

    def __init__(self, bars: list[FrontBar]) -> None:
        self.starts = [b.bar.start for b in bars]
        self.closes = [b.bar.close * b.factor for b in bars]

    def at(self, moment: datetime) -> float:
        return self.closes[bisect_right(self.starts, moment - BAR_LENGTH) - 1]


def moments(data: Data, i: int) -> list[datetime]:
    session = data.sessions[i]
    count = (session.close - LAST_ENTRY - session.open) // HOUR
    return [session.open + HOUR * k for k in range(1, count + 1)]


def volatilities(data: Data, b: Ratios) -> list[float]:
    """Of the Pair per Session, from the 20 Sessions before."""
    days = candle_returns(data, HOUR)
    result = [math.nan] * WINDOW
    for i in range(WINDOW, len(days)):
        squares = [(x - y / b[i]) ** 2 for day in days[i - WINDOW : i] for x, y in day]
        result.append(math.sqrt(sum(squares) / WINDOW))
    return result


def lookback_start(data: Data, i: int, moment: datetime, lookback: int) -> datetime:
    if lookback == 0:
        return moment - HOUR
    return data.sessions[i - lookback].open + (moment - data.sessions[i].open)


def samples(data: Data, b: Ratios, volatility: list[float], cell: Cell) -> list[Sample]:
    lookback, holding = cell
    es, nq = Prices(data.es), Prices(data.nq)
    es_bars, nq_bars = ({x.bar.start: x for x in bars} for bars in (data.es, data.nq))
    result = []
    for i in range(WINDOW, len(data.sessions) - holding + 1):
        end = data.sessions[i + holding - 1].close - FORCED_CLOSE
        for moment in moments(data, i):
            entry, exit_ = es_bars[moment], es_bars[end]
            if entry.last_trade != exit_.last_trade:  # a Roll lies between
                continue
            past = lookback_start(data, i, moment, lookback)
            before = es.at(moment) / es.at(past) - 1 - (nq.at(moment) / nq.at(past) - 1) / b[i]
            nq_after = nq_bars[end].bar.open / nq_bars[moment].bar.open - 1
            after = exit_.bar.open / entry.bar.open - 1 - nq_after / b[i]
            late = data.sessions[i].day >= SECOND_PERIOD
            result.append(Sample(i, late, before / volatility[i], after))
    return result


def figures(xs: Sequence[float], ys: Sequence[float], split: int, holding: int, value: float) -> Figures:
    """`split` is the number of samples before SECOND_PERIOD; `value` is the dollar value of the ES Leg."""
    whole = slope(xs, ys)
    mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
    ratio = sum((x - mx) ** 2 for x in xs) / sum((y - my) ** 2 for y in ys)
    typical = math.sqrt(sum(x * x for x in xs) / len(xs))
    return Figures(
        slopes=(slope(xs[:split], ys[:split]), slope(xs[split:], ys[split:])),
        strength=-whole * math.sqrt(ratio) * math.sqrt(252 / holding),
        dollars=-whole * 2 * typical * value,
    )


@dataclass(frozen=True)
class Steps:
    """The Pair's moves between neighbouring moments, and where each sample of a cell starts and ends in them."""

    moves: list[float]
    places: dict[Cell, list[tuple[int, int, int, float]]]  # lookback start, moment, exit, volatility
    splits: dict[Cell, int]


def steps(data: Data, b: Ratios, volatility: list[float]) -> Steps:
    es, nq = Prices(data.es), Prices(data.nq)
    points: list[datetime] = []
    ratios: list[float] = []
    for i, session in enumerate(data.sessions):
        inside = [session.open, *moments(data, i), session.close - FORCED_CLOSE]
        points += inside
        ratios += [b[max(i, WINDOW)]] * len(inside)
    moves = [0.0]
    for k in range(1, len(points)):
        x, y = (p.at(points[k]) / p.at(points[k - 1]) - 1 for p in (es, nq))
        moves.append(x - y / ratios[k])
    contract = {x.bar.start: x.last_trade for x in data.es}
    places: dict[Cell, list[tuple[int, int, int, float]]] = {}
    splits = {}
    for lookback in LOOKBACKS:
        for holding in HOLDING:
            found = []
            split = 0
            for i in range(WINDOW, len(data.sessions) - holding + 1):
                end = data.sessions[i + holding - 1].close - FORCED_CLOSE
                for moment in moments(data, i):
                    if contract[moment] == contract[end]:
                        past = lookback_start(data, i, moment, lookback)
                        where = [bisect_right(points, t) - 1 for t in (past, moment, end)]
                        found.append((where[0], where[1], where[2], volatility[i]))
                        split += data.sessions[i].day < SECOND_PERIOD
            places[lookback, holding] = found
            splits[lookback, holding] = split
    return Steps(moves, places, splits)


def from_steps(s: Steps, signs: Sequence[int], value: float) -> dict[Cell, Figures]:
    path = [0.0]
    for move, sign in zip(s.moves[1:], signs, strict=True):
        path.append(path[-1] + move * sign)
    result = {}
    for cell, places in s.places.items():
        xs = [(path[m] - path[p]) / v for p, m, _, v in places]
        ys = [path[e] - path[m] for _, m, e, _ in places]
        result[cell] = figures(xs, ys, s.splits[cell], cell[1], value)
    return result


def show_luck(s: Steps, real: float, value: float, costs: float) -> None:
    plain = from_steps(s, [1] * (len(s.moves) - 1), value)
    print("\ncheck, real moves added up step by step, strength:", {c: round(f.strength, 2) for c, f in plain.items()})
    random.seed(9)
    passed = higher = 0
    for _ in range(ROUNDS):
        signs = random.choices((-1, 1), k=len(s.moves) - 1)  # noqa: S311  # statistics, not security
        found = from_steps(s, signs, value).values()
        passed += any(f.passes(costs) for f in found)
        higher += max(f.strength for f in found) >= real
    print(f"no reversion: {passed / ROUNDS:.1%} pass, {higher / ROUNDS:.1%} reach the real best strength {real:.2f}")


def fixed_contracts(data: Data) -> Ratios:
    """The `b` that 1 ES against 5 MNQ amounts to, at the prices of each Session's first moment."""
    es, nq = ({x.bar.start: x.bar.open for x in bars} for bars in (data.es, data.nq))
    firsts = [s.open + HOUR for s in data.sessions]
    return [ES.multiplier * es[t] / (5 * MNQ.multiplier * nq[t]) for t in firsts]


def report(data: Data, b: Ratios) -> None:
    volatility = volatilities(data, b)
    prices = {x.bar.start: x.bar.open for x in data.es}
    entries = [prices[m] for i in range(WINDOW, len(data.sessions)) for m in moments(data, i)]
    value = ES.multiplier * sum(entries) / len(entries)
    costs = Leg(ES, 1).round_trip(CostLevel.STRESS) + Leg(MNQ, 5).round_trip(CostLevel.STRESS)
    print("Sessions:", data.sessions[WINDOW].day, "to", data.sessions[-1].day, f"| ES Leg ${value:,.0f}")
    print(f"Pair volatility per Session: ${value * sum(volatility[WINDOW:]) / len(volatility[WINDOW:]):,.0f}")
    print(f"stress costs ${costs:.2f}\n")
    print("| Deviation over | Held | Moments | Share undone 2025 | H1 2026 | Reversion in $ | Strength | Passes |")
    print("|---|---|---|---|---|---|---|---|")
    best = -math.inf
    for lookback in LOOKBACKS:
        for holding in HOLDING:
            found = samples(data, b, volatility, (lookback, holding))
            xs, ys = [s.deviation for s in found], [s.after for s in found]
            f = figures(xs, ys, sum(not s.late for s in found), holding, value)
            best = max(best, f.strength)
            typical = sum(volatility[s.session] for s in found) / len(found)
            shares = " | ".join(f"{-part / typical:+.1%}" for part in f.slopes)
            name = f"{lookback} Sessions" if lookback else "1 hour"
            verdict = "yes" if f.passes(costs) else "no"
            print(
                f"| {name} | {holding} | {len(found)} | {shares} | {f.dollars:+,.0f} | {f.strength:+.2f} | {verdict} |"
            )
    show_luck(steps(data, b, volatility), best, value, costs)


def main() -> None:
    data = load()
    print("# Ratio from the rolling regression\n")
    report(data, rolling(candle_returns(data, HOUR), WINDOW, slope))
    print("\n# Fixed 1 ES / 5 MNQ\n")
    report(data, fixed_contracts(data))


if __name__ == "__main__":
    main()
