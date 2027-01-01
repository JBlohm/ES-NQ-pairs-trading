"""Is the continuous contract back-adjusted? Daily closes against the real contracts, by date."""

from common import CONTINUOUS, bars, connect, listed_futures, span

ib, errors = connect()
for symbol in ("ES", "NQ"):
    cont = CONTINUOUS[symbol]
    ib.qualifyContracts(cont)
    r, note = bars(ib, errors, cont, "", "5 Y", "1 day", timeout=60)
    print(symbol, "continuous daily", span(r), note, flush=True)
    series = {b.date: b for b in r}
    for c in [c for c in listed_futures(ib, symbol) if c.lastTradeDateOrContractMonth < "20270401"]:
        end = "" if c.lastTradeDateOrContractMonth > "20270101" else c.lastTradeDateOrContractMonth + "-23:00:00"
        r, note = bars(ib, errors, c, end, "6 M", "1 day", timeout=30)
        rows = [
            (b.date, round(series[b.date].close - b.close, 2), int(series[b.date].volume), int(b.volume))
            for b in r
            if b.date in series
        ]
        print(c.localSymbol, span(r), note)
        print("   (date, continuous minus contract, continuous volume, contract volume)")
        print("   ", *[f"{d} {x} {v} {w}" for d, x, v, w in rows[::12] + rows[-7:]], sep=" | ", flush=True)
ib.disconnect()
