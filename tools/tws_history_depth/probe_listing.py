"""Which contracts exist, their earliest timestamps, and how the continuous contract behaves."""

from common import CONTINUOUS, OTHERS, bars, connect, listed_futures, span

ib, errors = connect()
print("server version", ib.client.serverVersion())
for symbol in ("ES", "NQ", "MES", "MNQ"):
    found = listed_futures(ib, symbol)
    print(symbol, len(found), [(c.localSymbol, c.lastTradeDateOrContractMonth) for c in found], flush=True)
for name, c in {**CONTINUOUS, **OTHERS}.items():
    ib.qualifyContracts(c)
    for what in ("TRADES", "BID_ASK") if name in ("ES", "NQ", "SPY", "QQQ") else ("TRADES",):
        errors.clear()
        head = ib.reqHeadTimeStamp(c, whatToShow=what, useRTH=False, formatDate=2)
        print("head", name, what, head, c.localSymbol, errors, flush=True)
es = CONTINUOUS["ES"]
for end, duration, size in (
    ("", "5 Y", "1 day"),
    ("", "1 M", "1 hour"),
    ("20261001-00:00:00", "1 M", "1 hour"),
    ("", "6 M", "1 hour"),
    ("", "1 Y", "1 hour"),
):
    r, note = bars(ib, errors, es, end, duration, size)
    print("cont ES", repr(end), duration, size, span(r), note, flush=True)
ib.disconnect()
