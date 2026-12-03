"""Download hourly market prices (RCE, PSE) for the last 12 full months.

Output: js/data/prices-hourly.json with 8760 hourly prices (zł/MWh) ordered
Jan 1 00:00 .. Dec 31 23:00 by calendar position, so they line up with the
simulation calendar in js/simulate.js. Months are taken from the most recent
12 complete months (e.g. Dec 2025 + Jan–Nov 2026).

Usage:  python scripts/fetch_prices.py [END_YEAR END_MONTH]
"""
import json
import sys
import urllib.parse
import urllib.request
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

API = "https://api.raporty.pse.pl/api/rce-pln"
OUT = Path(__file__).resolve().parent.parent / "js" / "data" / "prices-hourly.json"
DAYS = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]


def fetch_range(start: date, end: date):
    flt = f"business_date ge '{start}' and business_date le '{end}'"
    url = f"{API}?$filter={urllib.parse.quote(flt)}&$select=dtime,period,rce_pln,business_date"
    rows = []
    while url:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "energy-calculator"}), timeout=60) as r:
            data = json.load(r)
        rows += data["value"]
        url = data.get("nextLink") or data.get("@odata.nextLink")
    return rows


def main():
    if len(sys.argv) == 3:
        end_y, end_m = int(sys.argv[1]), int(sys.argv[2])
    else:
        first_this_month = date.today().replace(day=1)
        last = first_this_month - timedelta(days=1)
        end_y, end_m = last.year, last.month

    # 12 months ending at end_y/end_m
    months = []
    y, m = end_y, end_m
    for _ in range(12):
        months.append((y, m))
        m -= 1
        if m == 0:
            y, m = y - 1, 12

    hourly = {}  # (month, day, hour) -> list of quarter-hour prices
    for y, m in sorted(months):
        start = date(y, m, 1)
        end = date(y, m, DAYS[m - 1] if m != 2 else 28)
        rows = fetch_range(start, end)
        buckets = defaultdict(list)
        for r in rows:
            d = date.fromisoformat(r["business_date"])
            hour = int(r["period"][:2])  # local time, start of the period
            buckets[(d.month, d.day, hour)].append(float(r["rce_pln"]))
        hourly.update(buckets)
        print(f"{y}-{m:02d}: {len(rows)} rows")

    prices, missing = [], 0
    for mi, nd in enumerate(DAYS):
        for d in range(1, nd + 1):
            for h in range(24):
                vals = hourly.get((mi + 1, d, h))
                if not vals:  # DST gap: reuse previous hour
                    missing += 1
                    prices.append(prices[-1] if prices else 0)
                else:
                    prices.append(round(sum(vals) / len(vals), 2))

    span = f"{min(months)[0]}-{min(months)[1]:02d} – {max(months)[0]}-{max(months)[1]:02d}"
    OUT.write_text(json.dumps({"source": "PSE, Rynkowa Cena Energii (RCE), średnie godzinowe", "period": span, "unit": "zł/MWh", "prices": prices}, separators=(",", ":")), encoding="utf-8")
    avg = sum(prices) / len(prices)
    print(f"wrote {len(prices)} hours, filled {missing}, avg {avg:.1f} zł/MWh, min {min(prices)}, max {max(prices)} -> {OUT}")


if __name__ == "__main__":
    main()
