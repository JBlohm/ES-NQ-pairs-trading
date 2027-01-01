"""Check the downloaded dataset: `uv run python -m pairs.quality`. Prints counts, date ranges and findings.

It reports, and never repairs: no bar is filled in, moved or removed."""

from collections.abc import Iterator, Sequence
from datetime import date
from itertools import pairwise
from pathlib import Path

from pairs.bars import BAR_LENGTH, Bar, read_contracts, read_series, read_sessions
from pairs.calendar import CT, Session
from pairs.front_month import front_month

DATA = Path("data")
JUMP = 0.02  # a larger move from one Session bar to the next is listed, to be looked at


def missing_bars(bars: Sequence[Bar], sessions: Sequence[Session]) -> dict[date, int]:
    """How many 5-minute bars each Session lacks, for the Sessions that lack any."""
    starts = {b.start for b in bars}
    missing = {}
    for session in sessions:
        slots = (session.close - session.open) // BAR_LENGTH
        found = sum(session.open + BAR_LENGTH * i in starts for i in range(slots))
        if found < slots:
            missing[session.day] = slots - found
    return missing


def bar_findings(bars: Sequence[Bar]) -> Iterator[str]:
    """Bars that can't be right, whatever the market did."""
    for bar in bars:
        if bar.start.minute % 5 or bar.start.second:
            yield f"{bar.start}: doesn't start on a 5-minute step"
        if not 0 < bar.low <= min(bar.open, bar.close) <= max(bar.open, bar.close) <= bar.high:
            yield f"{bar.start}: impossible prices {bar.open} {bar.high} {bar.low} {bar.close}"
    for previous, bar in pairwise(bars):
        if bar.start <= previous.start:
            yield f"{bar.start}: not later than the bar before it"


def jumps(bars: Sequence[Bar], sessions: Sequence[Session]) -> Iterator[str]:
    """Large moves between neighbouring bars of a Session. They may be real."""
    closes = {b.start: b.close for b in bars}
    for session in sessions:
        slots = [session.open + BAR_LENGTH * i for i in range((session.close - session.open) // BAR_LENGTH)]
        for before, after in pairwise(s for s in slots if s in closes):
            move = closes[after] / closes[before] - 1
            if abs(move) > JUMP:
                yield f"{after.astimezone(CT):%Y-%m-%d %H:%M} CT: {move:+.1%}"


def _report(name: str, bars: Sequence[Bar], sessions: Sequence[Session]) -> None:
    if not bars:
        print(f"{name}: no bars")
        return
    covered = [s for s in sessions if bars[0].start <= s.open and s.close <= bars[-1].start + BAR_LENGTH]
    missing = missing_bars(bars, sessions)
    print(f"{name}: {len(bars)} bars, {bars[0].start:%Y-%m-%d %H:%M} to {bars[-1].start:%Y-%m-%d %H:%M} UTC")
    print(f"  Sessions: {len(covered)} of {len(sessions)} in range, {len(missing)} with missing bars")
    for day, count in missing.items():
        print(f"    {day}: {count} bars missing")
    for finding in bar_findings(bars):
        print(f"  {finding}")


def main() -> None:
    sessions = read_sessions(DATA / "sessions.csv")
    early = [str(s.day) for s in sessions if s.closes_early]
    print(f"{len(sessions)} Sessions, {sessions[0].day} to {sessions[-1].day}; early closes: {', '.join(early)}")
    for symbol in ("ES", "NQ"):
        contracts = read_contracts(DATA / "bars" / symbol)
        for contract in contracts:
            for finding in bar_findings(contract.bars):
                print(f"{symbol} {contract.last_trade}: {finding}")
        print(f"{symbol} contracts: {len(contracts)}, {sum(len(c.bars) for c in contracts)} bars")
        front = front_month(contracts)
        _report(f"{symbol} front month", [f.bar for f in front], sessions)
        for jump in jumps([f.bar for f in front], sessions):
            print(f"  jump {jump}")
        factors = {f.last_trade: f.factor for f in front}
        print("  factors: " + ", ".join(f"{day} {factor:.5f}" for day, factor in factors.items()))
    for symbol in ("VIX", "VIX1D"):
        _report(symbol, read_series(DATA / "bars" / symbol), sessions)


if __name__ == "__main__":
    main()
