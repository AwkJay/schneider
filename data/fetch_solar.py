"""Fetch one year of hourly PV output for Nashik from PVGIS (EU JRC, ERA5 data).
Output: solar_nashik_pvgis.csv with IST timestamps, PV power per 1 kWp (W), plane irradiance (W/m2), temp.
PVGIS timestamps are UTC at minute :30 of each hour; we shift +5:30 to IST.
Usage: python3 fetch_solar.py
"""
import csv, io, urllib.request
from datetime import datetime, timedelta

URL = ("https://re.jrc.ec.europa.eu/api/v5_2/seriescalc?lat=19.99&lon=73.79"
       "&startyear=2020&endyear=2020&pvcalculation=1&peakpower=1&loss=14"
       "&angle=20&aspect=0&outputformat=csv")
raw = urllib.request.urlopen(URL, timeout=90).read().decode()
lines = raw.splitlines()
start = next(i for i, l in enumerate(lines) if l.startswith("time,"))
rows = []
for l in lines[start + 1:]:
    p = l.split(",")
    if len(p) < 5 or ":" not in p[0]:
        break
    t = datetime.strptime(p[0], "%Y%m%d:%H%M") + timedelta(hours=5, minutes=30)
    rows.append((t.strftime("%Y-%m-%d %H:%M"), p[1], p[2], p[4]))
with open("solar_nashik_pvgis.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["time_ist", "pv_w_per_kwp", "irradiance_poa_w_m2", "temp_c"])
    w.writerows(rows)
print(len(rows), "rows written")
