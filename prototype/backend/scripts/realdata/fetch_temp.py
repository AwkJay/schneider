#!/usr/bin/env python3
"""Daily max temperature (2 m) from the Open-Meteo historical archive
(ERA5-based reanalysis; API data licence CC BY 4.0, https://open-meteo.com/en/licence;
credit "Weather data by Open-Meteo.com").

Run with:
  python3 -I fetch_temp.py --out /tmp/realdata [--start 2019-05-01 --end 2021-10-31]
If --start/--end are left out and /tmp/realdata/quality_summary.json exists,
the date range of the cleaned smart meter file is used.

Writes:
  temp.csv              date, city, tmax_c    (both cities, long format)
  temp_mathura.csv      date, tmax_c
  temp_bareilly.csv     date, tmax_c
Note: values are a ~9-25 km grid-cell reanalysis, not a weather station.
"""
import argparse
import csv
import json
import os
import urllib.parse
import urllib.request

CITIES = {"Mathura": (27.4924, 77.6737), "Bareilly": (28.3670, 79.4304)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="/tmp/realdata")
    ap.add_argument("--start")
    ap.add_argument("--end")
    a = ap.parse_args()
    start, end = a.start, a.end
    qs = os.path.join(a.out, "quality_summary.json")
    if (not start or not end) and os.path.exists(qs):
        q = json.load(open(qs))
        start = start or q["first"][:10]
        end = end or q["last"][:10]
    start = start or "2019-05-01"
    end = end or "2021-10-31"
    rows = []
    for city, (lat, lon) in CITIES.items():
        p = urllib.parse.urlencode({"latitude": lat, "longitude": lon, "start_date": start, "end_date": end,
                                    "daily": "temperature_2m_max", "timezone": "Asia/Kolkata"})
        url = "https://archive-api.open-meteo.com/v1/archive?" + p
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "research-data-fetch/1.0"}),
                                    timeout=120) as r:
            d = json.load(r)
        days, tmax = d["daily"]["time"], d["daily"]["temperature_2m_max"]
        assert d["daily_units"]["temperature_2m_max"] in ("°C", "C"), d["daily_units"]
        with open(os.path.join(a.out, f"temp_{city.lower()}.csv"), "w", newline="") as f:
            w = csv.writer(f); w.writerow(["date", "tmax_c"])
            for t, v in zip(days, tmax):
                w.writerow([t, "" if v is None else v])
                rows.append([t, city, "" if v is None else v])
        miss = sum(v is None for v in tmax)
        print(f"{city}: {len(days)} days {days[0]}..{days[-1]}, missing {miss}, "
              f"max {max(v for v in tmax if v is not None)} C")
    with open(os.path.join(a.out, "temp.csv"), "w", newline="") as f:
        w = csv.writer(f); w.writerow(["date", "city", "tmax_c"]); w.writerows(rows)


if __name__ == "__main__":
    main()
