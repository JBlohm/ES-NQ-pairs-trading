"""Expired contracts: candle sizes, depth, and whether anything older than the listed ones can be reached."""

from common import bars, connect, listed_futures, span
from ib_async import Future

ib, errors = connect()
for symbol in ("ES", "NQ"):
    for month in ("202412", "202212"):
        errors.clear()
        found = ib.reqContractDetails(Future(symbol, month, "CME", currency="USD", includeExpired=True))
        print("lookup", symbol, month, len(found), errors, flush=True)
    oldest = listed_futures(ib, symbol)[0]
    for size, duration in (("1 hour", "1 M"), ("30 mins", "1 M"), ("15 mins", "2 W"), ("5 mins", "1 W")):
        r, note = bars(ib, errors, oldest, "20250314-21:00:00", duration, size, timeout=30)
        print(oldest.localSymbol, size, duration, span(r), "volume", sum(b.volume for b in r), note, flush=True)
    for end in ("20241215-00:00:00", "20240915-00:00:00", "20240315-00:00:00", "20230615-00:00:00"):
        r, note = bars(ib, errors, oldest, end, "1 W", "1 hour", timeout=30)
        print(oldest.localSymbol, "1 hour before", end, span(r), "volume", sum(b.volume for b in r), note, flush=True)
ib.disconnect()
