"""Sessions, trade dates and the Roll. All times are stored in UTC; the rules are in Chicago time (CT)."""

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

CT = ZoneInfo("America/Chicago")
SESSION_CLOSE = time(15)
# CME's trading day starts at 17:00 CT of the evening before.
EVENING = timedelta(hours=7)


@dataclass(frozen=True)
class Session:
    """The stock market's regular hours of one day; `close` is earlier on early-close days."""

    open: datetime
    close: datetime

    def __post_init__(self) -> None:
        if self.open.tzinfo is None or self.close.tzinfo is None:
            raise ValueError("a Session needs times with a time zone")
        if self.open >= self.close:
            raise ValueError(f"the Session opens at {self.open} but closes at {self.close}")

    @property
    def day(self) -> date:
        return self.open.astimezone(CT).date()

    @property
    def closes_early(self) -> bool:
        return self.close.astimezone(CT).time() < SESSION_CLOSE


def trade_date(moment: datetime) -> date:
    """The CME trading day a moment belongs to: Sunday 17:00 CT already counts as Monday."""
    return (moment.astimezone(CT).replace(tzinfo=None) + EVENING).date()


def roll_day(last_trade: date) -> date:
    """The first trade date of the next contract: the Monday of the week in which the old one expires.

    In all eight quarters from March 2025 to December 2026 the volume of both ES and NQ moved on that day.
    It is known in advance, and both Legs change on the same day."""
    return last_trade - timedelta(days=last_trade.weekday())
