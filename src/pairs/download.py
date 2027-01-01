"""Download the dataset from TWS into data/: `uv run python -m pairs.download [SYMBOL...]`.

Read-only: historical bars, no orders, no live data. Requests run one after the other, because TWS lets
parallel ones time out. Finished months are never requested again, so an interrupted run just continues.
IBKR deletes futures data two years after expiry: keep data/, it can't be downloaded again in full."""

import logging
import sys
import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from functools import partial as partial_request
from itertools import pairwise
from pathlib import Path
from zoneinfo import ZoneInfo

from ib_async import IB, BarData, BarSize, Future, Index, Stock
from ib_async import Contract as TwsContract

from pairs.bars import Bar, write_bars, write_sessions
from pairs.calendar import CT, SESSION_CLOSE, Session, roll_day

DATA = Path("data")
HOST, PAPER_PORT, CLIENT_ID = "127.0.0.1", 7497, 960
FIRST_DAY = date(2025, 1, 1)  # decided by the maintainer: at most two years back from 2027-01-01
FUTURES = ("ES", "NQ")
INDICES = ("VIX", "VIX1D")
# The next contract is needed from before the Roll, to measure the jump between the two.
OVERLAP = timedelta(days=7)
ATTEMPTS = 6
TIMEOUT_SECONDS = 90.0

_log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Month:
    first: date

    @property
    def next(self) -> Month:
        return Month((self.first + timedelta(days=32)).replace(day=1))

    @property
    def start(self) -> datetime:
        return datetime(self.first.year, self.first.month, 1, tzinfo=UTC)


@dataclass(frozen=True)
class Series:
    """What to request and where it goes. `last` is the last day with data, if it has one."""

    contract: TwsContract
    folder: Path
    first: date
    last: date | None = None


def months(first: date, last: date) -> Iterator[Month]:
    month = Month(first.replace(day=1))
    while month.first <= last:
        yield month
        month = month.next


def front_periods(expiries: list[date], today: date) -> Iterator[tuple[date, date]]:
    """Expiry and first day needed of each contract that was or is the front month since FIRST_DAY.

    `expiries` are in order and reach back to a contract that was the front month on FIRST_DAY."""
    yield expiries[0], FIRST_DAY
    for old, new in pairwise(expiries):
        first = roll_day(old) - OVERLAP
        if first > today:
            return
        yield new, first


def to_bar(bar: BarData) -> Bar:
    if not isinstance(bar.date, datetime):
        raise TypeError(f"expected a time with a time zone, TWS sent {bar.date!r}")
    if bar.open is None or bar.high is None or bar.low is None or bar.close is None:
        raise ValueError(f"TWS sent a bar without all its prices: {bar}")
    volume = float(bar.volume or 0)  # indices have none
    return Bar(bar.date.astimezone(UTC), float(bar.open), float(bar.high), float(bar.low), float(bar.close), volume)


def to_session(start: str, end: str, time_zone: str) -> Session:
    """A Session from the times TWS reports. SPY's own hours can end later than the stock market's."""
    zone = ZoneInfo(time_zone)
    opening, close = (datetime.strptime(t, "%Y%m%d-%H:%M:%S").replace(tzinfo=zone) for t in (start, end))
    latest = datetime.combine(opening.astimezone(CT).date(), SESSION_CLOSE, CT)
    return Session(opening.astimezone(UTC), min(close, latest).astimezone(UTC))


def _request(ib: IB, contract: TwsContract, end: datetime, duration: str) -> list[Bar]:
    """The 5-minute bars of `duration` before `end`; a request that times out is repeated."""
    for attempt in range(1, ATTEMPTS + 1):
        began = time.monotonic()
        found = ib.reqHistoricalData(
            contract,
            endDateTime=end,
            durationStr=duration,
            barSizeSetting=BarSize("5 mins"),
            whatToShow="TRADES",
            useRTH=False,
            formatDate=2,
            timeout=TIMEOUT_SECONDS,
        )
        if found:
            return [to_bar(bar) for bar in found]
        _log.warning("no bars after %.0f s, attempt %d of %d", time.monotonic() - began, attempt, ATTEMPTS)
    return []


def collect(request: Callable[[datetime, str], list[Bar]], start: datetime, end: datetime) -> list[Bar]:
    """All bars from `start` to `end`, at most a month apart. TWS's "1 M" can begin days after `start`:
    then the rest is requested as well, until a bar before `start` proves that nothing is missing."""
    bars = request(end, "1 M")
    while bars and bars[0].start > start:
        earlier = [b for b in request(bars[0].start, "1 W") if b.start < bars[0].start]
        if not earlier:
            raise RuntimeError(f"TWS sent nothing before {bars[0].start}; run the download again")
        bars = earlier + bars
    return [b for b in bars if start <= b.start < end]


def _download_series(ib: IB, series: Series) -> None:
    now = datetime.now(UTC)
    for month in months(series.first, series.last or now.date()):
        if month.start >= now:
            return
        finished = series.folder / f"{month.first:%Y-%m}.csv"
        partial = finished.with_suffix(".partial.csv")
        if finished.exists():
            continue
        ends = [month.next.start, now]
        if series.last:
            ends.append(datetime(series.last.year, series.last.month, series.last.day, tzinfo=UTC) + timedelta(days=1))
        end = min(ends)
        running = end == now
        bars = collect(partial_request(_request, ib, series.contract), month.start, end)
        if bars:
            write_bars(partial if running else finished, bars)
        elif not running:
            raise RuntimeError(f"TWS sent nothing for {series.folder} {month.first:%Y-%m}; run the download again")
        if not running:
            partial.unlink(missing_ok=True)
        _log.info("%s %s: %d bars", series.folder, f"{month.first:%Y-%m}", len(bars))


def _futures(ib: IB, symbol: str, today: date) -> Iterator[Series]:
    details = ib.reqContractDetails(Future(symbol, exchange="CME", currency="USD", includeExpired=True))
    listed = {}
    for contract in (d.contract for d in details if d.contract):
        contract.includeExpired = True
        listed[datetime.strptime(contract.lastTradeDateOrContractMonth, "%Y%m%d").date()] = contract
    # TWS drops expired contracts after two years. The first one still listed must not hide that.
    expiries = sorted(day for day in listed if roll_day(day) > FIRST_DAY)
    if not expiries or expiries[0] > FIRST_DAY + timedelta(days=92):
        _log.warning("%s: TWS no longer lists the contract of %s; older files in data/ are kept", symbol, FIRST_DAY)
    for expiry, first in front_periods(expiries, today):
        yield Series(listed[expiry], DATA / "bars" / symbol / expiry.isoformat(), first, expiry)


def _schedule(ib: IB, end: datetime) -> list[Session]:
    """The year of Sessions up to `end`. SPY stands for the stock market: its prices are never used."""
    spy = Stock("SPY", "SMART", "USD", primaryExchange="ARCA")
    for attempt in range(1, ATTEMPTS + 1):
        schedule = ib.reqHistoricalSchedule(spy, 365, end, True)
        if schedule.sessions:
            return [to_session(s.startDateTime, s.endDateTime, schedule.timeZone) for s in schedule.sessions]
        _log.warning("no Sessions, attempt %d of %d", attempt, ATTEMPTS)
    raise RuntimeError("TWS sent no Sessions; run the download again")


def _download_sessions(ib: IB) -> None:
    found: dict[date, Session] = {}
    end = datetime.now(UTC)
    while not found or min(found) > FIRST_DAY:
        earlier = {s.day: s for s in _schedule(ib, end)}
        if found and min(earlier) >= min(found):
            raise RuntimeError(f"TWS sent no Sessions before {min(found)}")
        found |= earlier
        end = found[min(found)].open
    wanted = [found[day] for day in sorted(found) if day >= FIRST_DAY]
    write_sessions(DATA / "sessions.csv", wanted)
    _log.info("%d Sessions, %s to %s", len(wanted), wanted[0].day, wanted[-1].day)


def main(symbols: list[str]) -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    logging.getLogger("ib_async").setLevel(logging.WARNING)  # it logs the account's positions otherwise
    unknown = set(symbols) - {*FUTURES, *INDICES}
    if unknown:
        raise SystemExit(f"unknown symbols: {', '.join(sorted(unknown))}")
    today = datetime.now(UTC).date()
    ib = IB()
    ib.connect(HOST, PAPER_PORT, clientId=CLIENT_ID, timeout=15, readonly=True)
    try:
        _download_sessions(ib)
        for symbol in symbols or [*FUTURES, *INDICES]:
            if symbol in FUTURES:
                for series in _futures(ib, symbol, today):
                    _download_series(ib, series)
            else:
                index = Index(symbol, "CBOE", "USD")
                _download_series(ib, Series(index, DATA / "bars" / symbol, FIRST_DAY))
    finally:
        ib.disconnect()


if __name__ == "__main__":
    main(sys.argv[1:])
