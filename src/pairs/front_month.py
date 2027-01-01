"""One series per future from its quarterly contracts, and candles that line up with the Session."""

from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from itertools import pairwise

from pairs.bars import BAR_LENGTH, Bar, Contract
from pairs.calendar import Session, roll_day, trade_date


@dataclass(frozen=True)
class FrontBar:
    """A bar of the front-month contract with its real prices.

    Use the real prices for profit and loss. Multiply them by `factor` only to compare prices across a
    Roll: that removes the jump between the contracts and keeps percentage moves right."""

    bar: Bar
    last_trade: date
    factor: float


@dataclass(frozen=True)
class Candle:
    """Several bars of one Session. `end` is when it is known; `bars` of `expected` were there."""

    end: datetime
    bar: Bar
    last_trade: date
    factor: float
    bars: int
    expected: int


def _jump(old: Contract, new: Contract) -> float:
    """Old price divided by new price at the last moment before the Roll at which both have a bar."""
    first_day = roll_day(old.last_trade)
    old_closes = {b.start: b.close for b in old.bars if trade_date(b.start) < first_day}
    for bar in reversed(new.bars):
        if bar.start in old_closes:
            return old_closes[bar.start] / bar.close
    raise ValueError(f"the contracts expiring {old.last_trade} and {new.last_trade} share no bar before the Roll")


def front_month(contracts: list[Contract]) -> list[FrontBar]:
    """The front-month bars of contracts that follow each other, in order of expiry.

    The first contract has the factor 1 and each Roll multiplies it. So a factor depends only on the
    past, and new data never changes an old one."""
    factors = [1.0]
    for old, new in pairwise(contracts):
        factors.append(factors[-1] * _jump(old, new))
    result: list[FrontBar] = []
    first_day = date.min
    for contract, factor in zip(contracts, factors, strict=True):
        next_day = roll_day(contract.last_trade)
        result += [
            FrontBar(bar, contract.last_trade, factor)
            for bar in contract.bars
            if first_day <= trade_date(bar.start) < next_day
        ]
        first_day = next_day
    return result


def _merge(bars: list[FrontBar], end: datetime, expected: int) -> Candle:
    inside = [b.bar for b in bars]
    merged = Bar(
        start=inside[0].start,
        open=inside[0].open,
        high=max(b.high for b in inside),
        low=min(b.low for b in inside),
        close=inside[-1].close,
        volume=sum(b.volume for b in inside),
    )
    return Candle(end, merged, bars[0].last_trade, bars[0].factor, len(bars), expected)


def session_candles(bars: Iterable[FrontBar], sessions: Iterable[Session], length: timedelta) -> Iterator[Candle]:
    """Candles counted from each Session's open, such as 08:30-09:30 CT for one hour.

    The last one ends with the Session and can be shorter. Missing bars are never filled in: a candle
    is made of the bars that exist, and there is none if all are missing."""
    if length < BAR_LENGTH or length % BAR_LENGTH:
        raise ValueError(f"a candle must be a multiple of {BAR_LENGTH}, not {length}")
    by_start = {b.bar.start: b for b in bars}
    for session in sessions:
        start = session.open
        while start < session.close:
            end = min(start + length, session.close)
            slots = [start + BAR_LENGTH * i for i in range((end - start) // BAR_LENGTH)]
            if found := [by_start[slot] for slot in slots if slot in by_start]:
                yield _merge(found, end, len(slots))
            start = end
