"""Hourly volume per month in the saved continuous series: shows when it stops being the front month."""

import csv
import sys
from collections import defaultdict

outdir, *names = sys.argv[1:]
for name in names:
    total: dict[str, float] = defaultdict(float)
    with open(f"{outdir}/{name}.csv") as f:
        for row in csv.DictReader(f):
            total[row["start"][:7]] += float(row["volume"])
    print(name, {m: int(v) for m, v in total.items() if m < "2025-04"})
