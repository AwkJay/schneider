"""Test the FeederFlex noon overload warning on REAL household meter data.

Data: CEEW, "High frequency smart meter data from two districts in India (Mathura and
Bareilly)", Harvard Dataverse doi:10.7910/DVN/GOCHJH, licence CC0 1.0 (about 100 homes,
3-minute readings, 2019-2021). Weather: Open-Meteo historical archive, CC BY 4.0
("Weather data by Open-Meteo.com"). Get both with run_all.py (needs normal internet).

The data has no transformers and no ratings, so this script makes them up the same way the
simulation does, and says so in its output:
  * homes of one city are put into groups of --group homes (fixed random order) = "transformers";
  * a group's rating = median evening peak over its training days x --margin (default 1.1).
Then, over hot-season windows (train 14 days, test the next 7, sliding), it runs the same
forecast as feederflex/forecast.py: per home and 15-minute step, the mean of the last 7 days
times (1 + beta x heat) / (1 + beta x mean heat of the last 7 days), heat = degrees above 33 C,
times a peak factor; beta and the peak factor are fitted on each window's training days only.
A group is warned if its forecast evening peak is above (1 - e) x rating, e = median training
error. Scored against: yesterday's peak over rating, yesterday x weather, and no weather.

Run:  python real_data_warning.py --data DIR   (DIR has clean_homes.csv.gz, temp.csv, quality_by_home.csv)
"""
from __future__ import annotations

import argparse
import json
import os

import numpy as np
import pandas as pd

STEPS = 96
LAG = 7
BASE_C = 33.0


def load(data_dir, eve):
    homes = pd.read_csv(os.path.join(data_dir, "clean_homes.csv.gz"), parse_dates=["timestamp"])
    homes["timestamp"] = pd.to_datetime(homes["timestamp"], utc=True).dt.tz_convert("Asia/Kolkata").dt.tz_localize(None)
    temp = pd.read_csv(os.path.join(data_dir, "temp.csv"), parse_dates=["date"])
    q = os.path.join(data_dir, "quality_by_home.csv")
    city = pd.read_csv(q).set_index("home_id")["city"] if os.path.exists(q) else None
    sup = os.path.join(data_dir, "supply_status.csv.gz")
    if os.path.exists(sup):
        # steps when the grid supply itself was off are not demand: blank them out
        st = pd.read_csv(sup, parse_dates=["timestamp"])
        st["timestamp"] = pd.to_datetime(st["timestamp"], utc=True).dt.tz_convert("Asia/Kolkata").dt.tz_localize(None)
        homes = homes.merge(st, on=["timestamp", "home_id"], how="left")
        homes.loc[homes["supply_frac"] < 0.5, "kw"] = np.nan   # most of the 15 minutes without supply
        homes = homes.drop(columns="supply_frac")
    return homes, temp, city


def groups_for(ids, size, seed):
    ids = sorted(ids)
    rng = np.random.default_rng(seed)
    rng.shuffle(ids)
    return [ids[i:i + size] for i in range(0, len(ids) - size + 1, size)]


def score(warn, actual):
    tp = int((warn & actual).sum()); fp = int((warn & ~actual).sum()); fn = int((~warn & actual).sum())
    return dict(caught=tp, false_alarms=fp, missed=fn)


def run(data_dir, group=10, margin=1.1, train=14, test=7, months=(4, 5, 6), eve=(72, 92), seed=1,
        min_cov=0.9, temp_sd=1.2):
    homes, temp, city = load(data_dir, eve)
    out = dict(caught={}, windows=0, groups=0, evenings=0, overloads=0,
               dropped=dict(not_consecutive=0, short_series=0, too_few_complete_homes=0, no_temperature=0, evenings_with_gaps=0))
    tot = {k: dict(caught=0, false_alarms=0, missed=0) for k in ("model", "yesterday", "yesterday_weather", "no_weather")}
    e0, e1 = eve
    cities = [None] if city is None else sorted(city.dropna().unique())
    for c in cities:
        ids = homes.home_id.unique() if c is None else [h for h in homes.home_id.unique() if city.get(h) == c]
        tc = temp if "city" not in temp or c is None else temp[temp.city == c]
        tmax = tc.set_index("date")["tmax_c"].astype(float)
        if tmax.dropna().empty:
            print(f"WARNING: no temperatures for city {c!r}; its homes are skipped (check file names and temp.csv)")
            continue
        wide = homes[homes.home_id.isin(ids)].pivot_table(index="timestamp", columns="home_id", values="kw")
        wide = wide.asfreq("15min")
        days = pd.Index(sorted({t.normalize() for t in wide.index if t.month in months}))
        # keep homes with near-complete data
        for g in groups_for(list(wide.columns), group, seed):
            out["groups"] += 1
            for start in range(0, len(days) - train - test + 1, test):
                win = days[start:start + train + test]
                if (win[-1] - win[0]).days != len(win) - 1:
                    out["dropped"]["not_consecutive"] += 1
                    continue                                   # needs consecutive days
                X = wide.loc[win[0]:win[-1] + pd.Timedelta(hours=23, minutes=45), g]
                if len(X) != len(win) * STEPS:
                    out["dropped"]["short_series"] += 1
                    continue
                good = X.notna().mean() >= min_cov             # drop homes with gaps; keep the group if 8 in 10 remain
                if good.sum() < 0.8 * len(g):
                    out["dropped"]["too_few_complete_homes"] += 1
                    continue
                X = X.loc[:, good]
                ev_gap = X.isna().to_numpy().reshape(len(win), STEPS, -1)[:, e0:e1].any(axis=(1, 2))
                X = X.fillna(X.mean()).to_numpy()              # (T, H)
                T_ = np.array([tmax.get(d, np.nan) for d in win])
                if np.isnan(T_).any():
                    out["dropped"]["no_temperature"] += 1
                    continue
                out["windows"] += 1
                tot_load = X.sum(axis=1).reshape(len(win), STEPS)
                peak = tot_load[:, e0:e1].max(axis=1)
                heat = np.clip(T_ - BASE_C, 0, None)
                # at noon only a forecast of today's maximum is known: add forecast error on test days
                noise = np.random.default_rng(seed * 7919 + out["windows"]).normal(0, temp_sd, len(win))
                heat_fc = heat.copy()
                heat_fc[train:] = np.clip(T_[train:] + noise[train:] - BASE_C, 0, None)
                prof = lambda d: X[(d - LAG) * STEPS:d * STEPS].reshape(LAG, STEPS, -1).mean(axis=0).sum(axis=1)[e0:e1].max()
                P = np.array([prof(d) if d >= LAG else np.nan for d in range(len(win))])
                fac = lambda d, b: (1 + b * heat_fc[d]) / (1 + b * heat[d - LAG:d].mean())
                tr = np.arange(LAG, train)
                best = None
                for b in np.linspace(0, 0.15, 151):
                    fcp = P[tr] * np.array([fac(d, b) for d in tr])
                    gk = float(np.median(peak[tr] / fcp))
                    sse = float(((gk * fcp - peak[tr]) ** 2).sum())
                    if best is None or sse < best[0]:
                        best = (sse, b, gk, float(np.median(np.abs(gk * fcp - peak[tr]) / peak[tr])))
                _, b, gk, err = best
                rating = float(np.median(peak[:train])) * margin
                te = np.arange(train, train + test)
                fc = gk * P[te] * np.array([fac(d, b) for d in te])
                keep_te = ~ev_gap[te]                          # do not score evenings with a supply cut or gap
                out["dropped"]["evenings_with_gaps"] += int((~keep_te).sum())
                te, fc = te[keep_te], fc[keep_te]
                actual = peak[te] > rating
                thr = (1 - err) * rating
                warn = dict(model=fc > thr, yesterday=peak[te - 1] > thr,   # same bar as the model
                            yesterday_weather=peak[te - 1] * np.array([fac(d, b) for d in te]) > thr,
                            no_weather=gk * P[te] > thr)
                out["evenings"] += len(te)
                out["overloads"] += int(actual.sum())
                for k, wv in warn.items():
                    s = score(wv, actual)
                    for m in s:
                        tot[k][m] += s[m]
    out["caught"] = tot
    if out["windows"] == 0:
        raise SystemExit("No usable 21-day windows found (" + json.dumps(out["dropped"]) +
                         "): try --min-cov 0.8, check months and the temperature file.")
    out["assumptions"] = (f"transformers made of {group} real homes each, rating = median training evening peak"
                          f" x {margin}; noon temperature forecast error {temp_sd} C (sd); window {e0 // 4:02d}:00-{e1 // 4:02d}:00; months {list(months)}")
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--group", type=int, default=10)
    ap.add_argument("--margin", type=float, default=1.1)
    ap.add_argument("--min-cov", type=float, default=0.9, help="share of a window's steps a home must have")
    ap.add_argument("--temp-sd", type=float, default=1.2, help="noon forecast error of the day's maximum, C")
    ap.add_argument("--late", action="store_true", help="score 20:00-01:00 style late peaks as 20:00-24:00")
    a = ap.parse_args()
    res = run(a.data, a.group, a.margin, eve=(80, 96) if a.late else (72, 92), temp_sd=a.temp_sd, min_cov=a.min_cov)
    print(json.dumps(res, indent=1))
