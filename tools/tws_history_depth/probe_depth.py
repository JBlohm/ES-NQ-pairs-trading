"""How far back the continuous contract reaches per candle size. Usage: probe_depth.py SYMBOL OUTDIR SIZE:DURATION..."""

import csv
import sys

from common import CONTINUOUS, bars, connect, span

symbol, outdir, *requests = sys.argv[1:]
ib, errors = connect()
c = CONTINUOUS[symbol]
ib.qualifyContracts(c)
for request in requests:
    size, duration = request.split(":")
    r, note = bars(ib, errors, c, "", duration, size, timeout=540)
    print(symbol, size, duration, span(r), note, flush=True)
    if r:
        with open(f"{outdir}/{symbol}_{size.replace(' ', '')}_{duration.replace(' ', '')}.csv", "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["start", "open", "high", "low", "close", "volume"])
            w.writerows([b.date, b.open, b.high, b.low, b.close, b.volume] for b in r)
ib.disconnect()
