"""Small made-up markets for the backtest tests: prices change only at the moments a test names."""

from collections.abc import Callable, Mapping
from datetime import UTC, date, datetime, timedelta

from pairs.backtest import Action, Market, Moment, Position
from pairs.bars import Bar
from pairs.calendar import CT, Session
from pairs.front_month import FrontBar

STEP = timedelta(minutes=5)
JUNE = date(2025, 6, 20)
FAR = date(2026, 12, 18)  # no Roll in any of the tests that don't ask for one

type Price = Callable[[datetime], float]


def ct(text: str) -> datetime:
    return datetime.fromisoformat(text).replace(tzinfo=CT).astimezone(UTC)


def session(day: str, close: str = "15:00") -> Session:
    return Session(ct(f"{day} 08:30"), ct(f"{day} {close}"))


def steps(start: float, changes: Mapping[str, float] | None = None) -> Price:
    """A price that is `start` until the first change; each change holds until the next one."""
    moments = [(ct(when), price) for when, price in (changes or {}).items()]
    return lambda at: next((price for when, price in reversed(moments) if when <= at), start)


def _is_open(at: datetime) -> bool:
    """The futures trade from Sunday 17:00 to Friday 16:00 CT, with a break from 16:00 to 17:00."""
    local = at.astimezone(CT)
    if local.weekday() == 5 or local.hour == 16:
        return False
    return not (local.weekday() == 4 and local.hour > 16 or local.weekday() == 6 and local.hour < 17)


def bars(price: Price, sessions: list[Session]) -> list[Bar]:
    """All 5-minute bars, overnight included, from the first Session's open to an hour after the last one."""
    result = []
    start = sessions[0].open
    while start < sessions[-1].close + timedelta(hours=1):
        if _is_open(start):
            first, last = price(start), price(start + STEP - timedelta(seconds=1))
            result.append(Bar(start, first, max(first, last), min(first, last), last, 10))
        start += STEP
    return result


def front(price: Price, sessions: list[Session], last_trade: date = FAR) -> list[FrontBar]:
    return [FrontBar(b, last_trade, 1.0) for b in bars(price, sessions)]


def market(sessions: list[Session], es: Price | None = None, nq: Price | None = None) -> Market:
    return Market(sessions, front(es or steps(6000), sessions), front(nq or steps(21000), sessions))


class Scripted:
    """A strategy that acts at fixed moments and remembers everything it was shown."""

    def __init__(self, actions: Mapping[str, Action]) -> None:
        self.actions = {ct(when): action for when, action in actions.items()}
        self.seen: list[tuple[Moment, Position | None]] = []

    def decide(self, moment: Moment, position: Position | None) -> Action | None:
        self.seen.append((moment, position))
        return self.actions.get(moment.end)
