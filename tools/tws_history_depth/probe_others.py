"""VIX, VIX1D, SPY and QQQ: one small request per candle size and year."""

from common import OTHERS, bars, connect, span

SIZES = (("1 hour", "1 W"), ("30 mins", "1 W"), ("15 mins", "1 W"), ("5 mins", "2 D"))
ib, errors = connect()
for name, c in OTHERS.items():
    ib.qualifyContracts(c)
    ends = (
        ["20230512-21:00:00", "20240614-21:00:00"]
        if name == "VIX1D"
        else ["20050617-21:00:00", "20100618-21:00:00", "20160617-21:00:00", "20220617-21:00:00"]
    )
    for end in ends:
        for size, duration in SIZES:
            r, note = bars(ib, errors, c, end, duration, size, rth=True, timeout=20)
            print(name, size, end[:8], span(r), note, flush=True)
ib.disconnect()
