"""Shared helpers for the read-only TWS history probes: paper port, historical data only, no orders."""

import os
import time
from typing import Any

from ib_async import IB, BarSize, ContFuture, Future, Index, Stock

CLIENT_ID = int(os.environ.get("PROBE_CLIENT_ID", "961"))  # parallel probes need distinct ids


def connect() -> tuple[IB, list[tuple[int, str]]]:
    ib = IB()
    errors: list[tuple[int, str]] = []
    ib.errorEvent += lambda req_id, code, message, contract: errors.append((code, message))
    ib.connect("127.0.0.1", 7497, clientId=CLIENT_ID, timeout=15, readonly=True)
    errors.clear()
    return ib, errors


def bars(
    ib: IB,
    errors: list[tuple[int, str]],
    contract: Any,
    end: Any,
    duration: str,
    size: str,
    rth: bool = False,
    timeout: float = 90,
) -> tuple[list[Any], str]:
    """One sequential request. Returns the bars and a short note: seconds, and TWS errors if any."""
    errors.clear()
    start = time.monotonic()
    result = ib.reqHistoricalData(
        contract,
        endDateTime=end,
        durationStr=duration,
        barSizeSetting=BarSize(size),
        whatToShow="TRADES",
        useRTH=rth,
        formatDate=2,
        timeout=timeout,
    )
    seconds = time.monotonic() - start
    note = f"{seconds:.1f}s" + (f" TIMEOUT>{timeout:.0f}s" if seconds >= timeout else "")
    if errors:
        note += " " + "; ".join(f"{c}: {m[:160]}" for c, m in errors)
    return list(result), note


def span(result: list[Any]) -> str:
    return f"{len(result)} bars {result[0].date} .. {result[-1].date}" if result else "no bars"


CONTINUOUS = {s: ContFuture(s, "CME", currency="USD") for s in ("ES", "NQ")}
OTHERS = {
    "VIX": Index("VIX", "CBOE", "USD"),
    "VIX1D": Index("VIX1D", "CBOE", "USD"),
    "SPY": Stock("SPY", "SMART", "USD", primaryExchange="ARCA"),
    "QQQ": Stock("QQQ", "SMART", "USD", primaryExchange="NASDAQ"),
}


def listed_futures(ib: IB, symbol: str) -> list[Any]:
    details = ib.reqContractDetails(Future(symbol, exchange="CME", currency="USD", includeExpired=True))
    contracts = [d.contract for d in details if d.contract]
    for c in contracts:
        c.includeExpired = True
    return sorted(contracts, key=lambda c: c.lastTradeDateOrContractMonth)
