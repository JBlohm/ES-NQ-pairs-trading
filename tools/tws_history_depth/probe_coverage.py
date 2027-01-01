"""Front-month coverage of each real contract at 1 hour, then retries of requests that timed out. Usage: SYMBOL [SKIP]"""

import sys
from collections import Counter
from datetime import time
from zoneinfo import ZoneInfo

from common import OTHERS, bars, connect, listed_futures, span

CT = ZoneInfo("America/Chicago")
symbol, skip = sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 0
ib, errors = connect()
contracts = [c for c in listed_futures(ib, symbol) if c.lastTradeDateOrContractMonth < "20270401"]
for c in contracts[skip:]:
    expiry = c.lastTradeDateOrContractMonth
    end = "" if expiry > "20270101" else f"{expiry}-23:00:00"
    for size, duration, expected in (("1 hour", "4 M", 7), ("5 mins", "1 W", 78)):
        r, note = bars(ib, errors, c, end, duration, size, timeout=60)
        days = Counter(
            b.date.astimezone(CT).date()
            for b in r
            if time(8) <= b.date.astimezone(CT).time() < time(15)
            and (size == "1 hour" or b.date.astimezone(CT).time() >= time(8, 30))
        )
        short = [f"{d}:{n}" for d, n in days.items() if n < expected]
        print(c.localSymbol, size, span(r), note, "| days", len(days), "short", short, flush=True)
if symbol == "NQ":
    r, note = bars(ib, errors, contracts[0], "20241221-00:00:00", "2 W", "1 hour", timeout=60)
    print(contracts[0].localSymbol, "around the Dec 2024 Roll", span(r), note, flush=True)
    retries: tuple[tuple[str, str, str, str], ...] = (("QQQ", "20220617-21:00:00", "1 W", "30 mins"),)
else:
    retries = (("VIX", "20100618-21:00:00", "1 W", "15 mins"), ("VIX", "20080620-21:00:00", "1 W", "1 hour"))
for name, end, duration, size in retries:
    ib.qualifyContracts(OTHERS[name])
    r, note = bars(ib, errors, OTHERS[name], end, duration, size, rth=True, timeout=60)
    print(name, size, span(r), note, flush=True)
ib.disconnect()
