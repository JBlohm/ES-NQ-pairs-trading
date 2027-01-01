"""Do the micros' continuous contracts reach further back? Is the adjustment a constant factor or a constant amount?"""

from statistics import mean, pstdev

from common import CONTINUOUS, bars, connect, listed_futures, span
from ib_async import ContFuture

ib, errors = connect()
for symbol in ("MES", "MNQ"):
    c = ContFuture(symbol, "CME", currency="USD")
    ib.qualifyContracts(c)
    r, note = bars(ib, errors, c, "", "5 Y", "1 day", timeout=60)
    print(symbol, "continuous daily", span(r), note, flush=True)
for symbol in ("ES", "NQ"):
    c = CONTINUOUS[symbol]
    ib.qualifyContracts(c)
    series = {b.date: b for b in bars(ib, errors, c, "", "5 Y", "1 day", timeout=60)[0]}
    for f in [f for f in listed_futures(ib, symbol) if f.lastTradeDateOrContractMonth < "20270101"]:
        r, _ = bars(ib, errors, f, f.lastTradeDateOrContractMonth + "-23:00:00", "6 M", "1 day", timeout=30)
        front = [b for b in r if b.date in series and series[b.date].volume == b.volume and b.volume > 50000]
        for label, x in (
            ("factor", [series[b.date].close / b.close for b in front]),
            ("amount", [series[b.date].close - b.close for b in front]),
        ):
            print(f.localSymbol, label, f"{mean(x):.5f} sd {pstdev(x):.5f}", front[0].date, front[-1].date, flush=True)
ib.disconnect()
