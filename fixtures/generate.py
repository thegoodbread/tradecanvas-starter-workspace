"""Deterministic synthetic tape, deliberately exercises runner and timeout."""
import csv
import math
from pathlib import Path

root = Path(__file__).parent
with (root/"bars.csv").open("w") as b, (root/"quotes.csv").open("w") as q:
    bars, quotes = csv.writer(b), csv.writer(q)
    bars.writerow("symbol time open high low close".split())
    quotes.writerow("symbol time expiry strike right bid ask size volume iv delta gamma theta vega".split())
    prev = 596
    for i in range(156):
        t = 1738593060 + i*60  # 2025-02-03 14:31 UTC
        close = round(596 + .38*math.sin(i*.16) + .18*math.cos(i*.37), 2) if i < 124 else round(596.5 + (i-124)*.39, 2)
        low = round(min(prev, close)-.08, 2)
        if i == 124:
            low = 594.8
        bars.writerow(["SPY", t, prev, round(max(prev, close)+.08,2), low, close])
        prev = close
        for strike, delta in [(597,.51),(603,.23)]:
            bid = max(.09, round((1.0 if strike==597 else .31) + max(0,i-125)*(.40 if strike==597 else .21),2))
            quotes.writerow(["SPY",t,"2025-02-04",strike,"C",bid,round(bid+.04,2),12,130+i, .31 if strike==597 or i<132 else .48, delta,.08,-.12,.07])
