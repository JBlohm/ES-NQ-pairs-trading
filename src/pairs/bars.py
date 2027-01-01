"""5-minute bars as TWS delivers them, and the files they are stored in."""

import csv
import os
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path

from pairs.calendar import Session

BAR_LENGTH = timedelta(minutes=5)
BAR_FIELDS = ["start", "open", "high", "low", "close", "volume"]
SESSION_FIELDS = ["open", "close"]


@dataclass(frozen=True)
class Bar:
    """Prices of one interval. They are known only when it ends, not at its `start`."""

    start: datetime
    open: float
    high: float
    low: float
    close: float
    volume: float


def _write(path: Path, header: list[str], rows: Iterable[list[object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    unfinished = path.with_suffix(".tmp")
    with unfinished.open("w", newline="") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)
    os.replace(unfinished, path)  # an interrupted download never leaves half a file


def write_bars(path: Path, bars: Iterable[Bar]) -> None:
    _write(path, BAR_FIELDS, ([b.start.isoformat(), b.open, b.high, b.low, b.close, b.volume] for b in bars))


def read_bars(path: Path) -> list[Bar]:
    with path.open(newline="") as file:
        return [
            Bar(datetime.fromisoformat(row["start"]), *(float(row[name]) for name in BAR_FIELDS[1:]))
            for row in csv.DictReader(file)
        ]


def write_sessions(path: Path, sessions: Iterable[Session]) -> None:
    _write(path, SESSION_FIELDS, ([s.open.isoformat(), s.close.isoformat()] for s in sessions))


def read_sessions(path: Path) -> list[Session]:
    with path.open(newline="") as file:
        return [
            Session(datetime.fromisoformat(row["open"]), datetime.fromisoformat(row["close"]))
            for row in csv.DictReader(file)
        ]


@dataclass(frozen=True)
class Contract:
    """One quarterly futures contract and its bars, in order of time and with their real prices."""

    last_trade: date
    bars: list[Bar]


def read_series(folder: Path) -> list[Bar]:
    """The bars of all files of one series, such as `data/bars/VIX`, in order of time."""
    return [bar for path in sorted(folder.glob("*.csv")) for bar in read_bars(path)]


def read_contracts(folder: Path) -> list[Contract]:
    """The contracts of one future, such as `data/bars/ES`, in order of expiry. Each subfolder is an expiry date."""
    return [Contract(date.fromisoformat(path.name), read_series(path)) for path in sorted(folder.iterdir())]
