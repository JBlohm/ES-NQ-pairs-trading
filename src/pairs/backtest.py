"""Runs one strategy over the bars by the locked test rules (issue #6).

- A strategy is asked once per candle, when the candle has ended, and sees nothing later. Both Legs then
  fill at the opening price of the next 5-minute bar. A candle that ends with its Session triggers no order.
- There are no stops. The engine itself closes a Position only for the Maximum Holding Time, before the
  Roll and at the end of the period, always `FORCED_CLOSE` before the Session's close.
- One Position at a time, never changed while it is open.
- Half of a round trip's fees and slippage is charged at the entry and half at the exit.
- Dates of the Final Test are refused unless they are unlocked on purpose."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Protocol

from pairs.bars import BAR_LENGTH, Bar
from pairs.calendar import Session, roll_day
from pairs.costs import CostLevel, Leg
from pairs.front_month import Candle, FrontBar, session_candles

FINAL_TEST_START = date(2026, 7, 1)
FORCED_CLOSE = timedelta(minutes=15)


@dataclass(frozen=True)
class Market:
    """Everything a backtest may use. `indicators` are other 5-minute series by name, such as VIX."""

    sessions: Sequence[Session]
    es: Sequence[FrontBar]
    nq: Sequence[FrontBar]
    indicators: Mapping[str, Sequence[Bar]] = field(default_factory=dict)


@dataclass(frozen=True)
class Plan:
    """The days to trade, first and last included, and the rules that the engine applies itself.

    Sessions before `first` are shown to the strategy as a warm-up, without trading. The Session of the
    entry is the first of `max_sessions`."""

    first: date
    last: date
    candle: timedelta
    max_sessions: int
    unlock_final_test: bool = False

    def __post_init__(self) -> None:
        if self.max_sessions < 1:
            raise ValueError("the Maximum Holding Time is at least one Session")
        if self.last >= FINAL_TEST_START and not self.unlock_final_test:
            raise ValueError(f"{self.last} belongs to the Final Test, which runs only once and is still locked")
        if self.first < FINAL_TEST_START <= self.last:
            raise ValueError("a run can't cover both periods: the Final Test starts without a Position")


@dataclass(frozen=True)
class Moment:
    """What is known when a candle ends. An indicator is the last price of a bar that has ended by then."""

    end: datetime
    es: Candle
    nq: Candle
    indicators: Mapping[str, float]


@dataclass(frozen=True)
class Entry:
    """Open this Pair. The contracts fix the Ratio until it is closed."""

    es: Leg
    nq: Leg

    def __post_init__(self) -> None:
        if (self.es.future.index, self.nq.future.index) != ("ES", "NQ") or self.es.contracts * self.nq.contracts >= 0:
            raise ValueError(f"a Pair is ES or MES against NQ or MNQ in opposite directions, not {self}")


@dataclass(frozen=True)
class Exit:
    """Close the Position."""


type Action = Entry | Exit


@dataclass(frozen=True)
class Position:
    entry: Entry
    opened: datetime
    es_entry: float
    nq_entry: float

    def profit_at(self, es: float, nq: float) -> float:
        """Before costs."""
        return self.entry.es.profit(self.es_entry, es) + self.entry.nq.profit(self.nq_entry, nq)


@dataclass(frozen=True)
class ClosedPosition(Position):
    closed: datetime
    es_exit: float
    nq_exit: float
    reason: str
    costs: float

    @property
    def profit(self) -> float:
        """After costs."""
        return self.profit_at(self.es_exit, self.nq_exit) - self.costs


class Strategy(Protocol):
    def decide(self, moment: Moment, position: Position | None) -> Action | None:
        """Called once for every candle, in order of time. An entry while a Position is open, or an exit
        without one, does nothing; the next call's `position` says what came of an answer."""


@dataclass(frozen=True)
class Value:
    """Profit or loss since the start, after costs, with an open Position at the closing prices of the bar
    that ends at `end`."""

    end: datetime
    profit: float


@dataclass(frozen=True)
class Result:
    costs: CostLevel
    sessions: Sequence[Session]
    positions: list[ClosedPosition]
    values: list[Value]  # one per bar, overnight included


class _Book:
    """The open Position, when it must close, and what has been earned so far."""

    def __init__(self, sessions: Sequence[Session], max_sessions: int, costs: CostLevel) -> None:
        self.sessions = sessions
        self.max_sessions = max_sessions
        self.costs = costs
        self.position: Position | None = None
        self.deadline = (sessions[0].open, "")
        self.closed: list[ClosedPosition] = []
        self.earned = 0.0

    def _deadline(self, now: datetime, last_trade: date) -> tuple[datetime, str]:
        """When a Position opened now must close, and why: whichever comes first."""
        entry = next(i for i, s in enumerate(self.sessions) if now < s.close)
        before_roll = sum(s.day < roll_day(last_trade) for s in self.sessions) - 1
        if before_roll < entry:
            raise ValueError(f"{now}: the contract expiring {last_trade} is still used after its Roll")
        last, reason = min(
            (entry + self.max_sessions - 1, "holding time"),
            (before_roll, "roll"),
            (len(self.sessions) - 1, "end of period"),
            key=lambda limit: limit[0],
        )
        if before_roll == len(self.sessions) - 1 == last:
            reason = "end of period"  # no Roll follows within the period
        return self.sessions[last].close - FORCED_CLOSE, reason

    def open(self, entry: Entry, now: datetime, es: FrontBar, nq: FrontBar) -> None:
        if es.last_trade != nq.last_trade:
            raise ValueError(f"{now}: ES and NQ are not in the same quarter")
        deadline = self._deadline(now, es.last_trade)
        if now < deadline[0]:
            self.position = Position(entry, now, es.bar.open, nq.bar.open)
            self.deadline = deadline

    def close(self, now: datetime, es: FrontBar, nq: FrontBar, reason: str) -> None:
        p = self.position
        assert p is not None
        costs = p.entry.es.round_trip(self.costs) + p.entry.nq.round_trip(self.costs)
        closed = ClosedPosition(p.entry, p.opened, p.es_entry, p.nq_entry, now, es.bar.open, nq.bar.open, reason, costs)
        self.closed.append(closed)
        self.earned += closed.profit
        self.position = None

    def value(self, es: float, nq: float) -> float:
        p = self.position
        if p is None:
            return self.earned
        entry_costs = (p.entry.es.round_trip(self.costs) + p.entry.nq.round_trip(self.costs)) / 2
        return self.earned + p.profit_at(es, nq) - entry_costs


def _moments(market: Market, sessions: Sequence[Session], candle: timedelta) -> dict[datetime, Moment]:
    """What the strategy will see, by the time at which it becomes known."""
    es, nq = ({c.end: c for c in session_candles(bars, sessions, candle)} for bars in (market.es, market.nq))
    latest = {name: iter(bars) for name, bars in market.indicators.items()}
    upcoming = {name: next(bars, None) for name, bars in latest.items()}
    known: dict[str, float] = {}
    moments = {}
    for end in sorted(es.keys() & nq.keys()):
        for name, bars in latest.items():
            while (bar := upcoming[name]) and bar.start + BAR_LENGTH <= end:
                known[name] = bar.close
                upcoming[name] = next(bars, None)
        moments[end] = Moment(end, es[end], nq[end], dict(known))
    return moments


def _both(now: datetime, es: FrontBar | None, nq: FrontBar | None) -> tuple[FrontBar, FrontBar]:
    if es is None or nq is None:
        raise ValueError(f"{now}: a Position should fill, but there is no bar for both Legs")
    return es, nq


def run(market: Market, strategy: Strategy, plan: Plan, costs: CostLevel) -> Result:
    shown = [s for s in market.sessions if s.day <= plan.last]  # nothing later ever reaches the strategy
    traded = [s for s in shown if s.day >= plan.first]
    if not traded:
        raise ValueError(f"no Session from {plan.first} to {plan.last}")
    start, end = traded[0].open, traded[-1].close
    moments = _moments(market, shown, plan.candle)
    es_bars, nq_bars = ({b.bar.start: b for b in bars if start <= b.bar.start < end} for bars in (market.es, market.nq))
    closes = {s.close for s in traded}
    book = _Book(traded, plan.max_sessions, costs)
    values = []
    es_price = nq_price = 0.0
    for now in sorted(es_bars.keys() | nq_bars.keys() | moments.keys() | {s.close - FORCED_CLOSE for s in traded}):
        es, nq = es_bars.get(now), nq_bars.get(now)
        may_open = book.position is None
        if book.position and now >= book.deadline[0]:
            book.close(now, *_both(now, es, nq), book.deadline[1])
        action = strategy.decide(moments[now], book.position) if now in moments else None
        if action and now > start and now not in closes:
            if isinstance(action, Exit) and book.position:
                book.close(now, *_both(now, es, nq), "signal")
            elif isinstance(action, Entry) and may_open:
                book.open(action, now, *_both(now, es, nq))
        if es or nq:
            es_price = es.bar.close if es else es_price
            nq_price = nq.bar.close if nq else nq_price
            values.append(Value(now + BAR_LENGTH, book.value(es_price, nq_price)))
    return Result(costs, traded, book.closed, values)
