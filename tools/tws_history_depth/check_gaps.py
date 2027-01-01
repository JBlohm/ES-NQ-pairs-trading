"""Gaps in the saved continuous-contract bars. Usage: check_gaps.py OUTDIR FILE..."""

import csv
import sys
from collections import Counter
from datetime import datetime, time, timedelta
from itertools import pairwise
from zoneinfo import ZoneInfo

outdir, *names = sys.argv[1:]
CT = ZoneInfo("America/Chicago")
for name in names:
    with open(f"{outdir}/{name}.csv") as f:
        starts = [datetime.fromisoformat(r["start"]).astimezone(CT) for r in csv.DictReader(f)]
    print(name, len(starts), starts[0], "..", starts[-1])
    print("  bars per month", dict(sorted(Counter(s.strftime("%Y-%m") for s in starts).items())))
    gaps = [(a, b) for a, b in pairwise(starts) if b - a > timedelta(days=4)]
    print("  gaps over 4 days", [(str(a), str(b), (b - a).days) for a, b in gaps])
    print("  off-grid starts", [str(s) for s in starts if s.minute % 5 or s.second][:10])
    session = {s.date() for s in starts if time(8) <= s.time() < time(15) and s.weekday() < 5}
    day, missing = starts[0].date(), []
    while day <= starts[-1].date():
        if day.weekday() < 5 and day not in session:
            missing.append(day)
        day += timedelta(days=1)
    print(
        "  weekdays without Session bars",
        len(missing),
        [str(d) for d in missing][:12],
        "..",
        [str(d) for d in missing][-12:],
    )
