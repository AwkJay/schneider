#!/usr/bin/env python3
"""Clean CEEW Mathura/Bareilly 3-minute smart meter files into
timestamp, home_id, kw  (average kW over each 15/30/60-minute interval).

Run with:
  python3 -I clean_ceew.py --raw /tmp/realdata/raw --out /tmp/realdata [--bin 15]

Inputs: every *.csv / *.tab / *.tsv / *.txt in --raw whose header has a
timestamp column, a kWh column and a meter column (CEEW names are
x_Timestamp, t_kWh, meter, z_Avg Voltage/"Volatge", z_Avg Current, y_Freq).
Files are read as data only.

Outputs (in --out):
  clean_homes.csv.gz    timestamp (IST, ISO, start of interval), home_id, kw
  supply_status.csv.gz  timestamp, home_id, supply_frac (share of readings in
                        the interval with voltage >= 100 V; 0 = power cut)
  quality_by_home.csv   per home: city, first, last, bins kept, coverage, kWh mode,
                        mean/max kW, dropped spikes, outage share
  quality_summary.json  overall checks (timestamp parse choice, peak hour, etc.)

Rules:
  * Timestamps: tz-aware values are converted to Asia/Kolkata; naive values
    are taken as IST (the CEEW meters log local time). The hour of the mean
    daily peak is reported so a UTC mix-up (peak near 14:00-17:00) is visible.
  * Day-first vs month-first dates are chosen by trying both on a sample.
  * kWh: if a meter's kWh never (or almost never) falls, it is a running
    register and is differenced; otherwise each value is the energy of its
    own reading interval. Negative steps (resets) become missing.
  * Readings implying more than --cap-kw (default 15 kW, far above a
    single-phase home) are dropped as spikes.
  * Duplicate (meter, timestamp) rows: first kept.
  * An interval is kept only if at least --min-cov (default 0.8) of the
    expected readings are present; kW is scaled up by expected/present.
    Power-cut readings (0 kWh at ~0 V) are real readings and count as present.
"""
import argparse
import glob
import json
import os
import re
import sys

import numpy as np
import pandas as pd

TZ = "Asia/Kolkata"


def find_col(cols, patterns):
    for p in patterns:
        for c in cols:
            if re.search(p, c, re.I):
                return c
    return None


def sniff_sep(path):
    with open(path, "r", errors="replace") as f:
        head = f.readline()
    return "\t" if head.count("\t") > head.count(",") else ","


def city_from_name(path):
    n = os.path.basename(path).lower()
    if "mathura" in n:
        return "Mathura"
    if "bareilly" in n or "bareily" in n:
        return "Bareilly"
    return "unknown"


def parse_ts(s, dayfirst_choice=None):
    """Return (parsed Series of naive IST timestamps, choice string)."""
    s = s.astype(str).str.strip()
    iso = s.head(2000).str.match(r"^\d{4}-\d{2}-\d{2}").mean() > 0.95
    if iso:
        z = s.str.contains(r"(?:Z|[+-]\d{2}:?\d{2})$", regex=True)
        if z.any():
            # readings with a time zone go to IST; any without one are taken as IST already
            t = pd.Series(pd.NaT, index=s.index, dtype="datetime64[ns]")
            t[z] = pd.to_datetime(s[z], errors="coerce", utc=True, format="mixed").dt.tz_convert(TZ).dt.tz_localize(None)
            if (~z).any():
                t[~z] = pd.to_datetime(s[~z], errors="coerce", format="mixed")
        else:
            t = pd.to_datetime(s, errors="coerce", format="mixed")
        choice = "iso"
    else:
        if dayfirst_choice is None:
            samp = s.sample(min(len(s), 200000), random_state=0) if len(s) > 200000 else s
            m = samp.str.extract(r"^(\d{1,2})[/\-.](\d{1,2})[/\-.]\d{2,4}").astype(float)
            if (m[0] > 12).any() and not (m[1] > 12).any():
                dayfirst_choice = True
            elif (m[1] > 12).any() and not (m[0] > 12).any():
                dayfirst_choice = False
            else:  # cannot tell from the values: Indian convention is day-first
                dayfirst_choice = True
                print("  WARNING: day/month order not provable from values; assuming day-first")
        t = pd.to_datetime(s, errors="coerce", dayfirst=dayfirst_choice, format="mixed")
        choice = "dayfirst" if dayfirst_choice else "monthfirst"
    if getattr(t.dt, "tz", None) is not None:
        t = t.dt.tz_convert(TZ).dt.tz_localize(None)
        choice += "+tz->IST"
    return t, choice


def load_file(path, args):
    sep = sniff_sep(path)
    head = pd.read_csv(path, sep=sep, nrows=5)
    cols = list(head.columns)
    c_ts = find_col(cols, [r"timestamp", r"^x_", r"date.?time", r"^time"])
    c_kwh = find_col(cols, [r"kwh", r"^t_", r"energy"])
    c_m = find_col(cols, [r"^meter$", r"meter", r"home", r"house", r"id$"])
    c_v = find_col(cols, [r"volt", r"vol"])
    if not (c_ts and c_kwh and c_m):
        print(f"  skip {os.path.basename(path)}: columns {cols}")
        return None, None
    use = [c for c in (c_ts, c_kwh, c_m, c_v) if c]
    df = pd.read_csv(path, sep=sep, usecols=use, dtype={c_m: str}, low_memory=False)
    df = df.rename(columns={c_ts: "ts", c_kwh: "kwh", c_m: "meter", **({c_v: "volt"} if c_v else {})})
    df["ts"], choice = parse_ts(df["ts"], args.dayfirst)
    df["kwh"] = pd.to_numeric(df["kwh"], errors="coerce")
    if "volt" in df:
        df["volt"] = pd.to_numeric(df["volt"], errors="coerce")
    df["meter"] = df["meter"].astype(str).str.strip()
    n0 = len(df)
    df = df.dropna(subset=["ts", "meter"])
    info = {"file": os.path.basename(path), "rows": n0, "bad_ts_or_meter": n0 - len(df),
            "ts_parse": choice, "columns": {"ts": c_ts, "kwh": c_kwh, "meter": c_m, "volt": c_v}}
    return df, info


def per_meter(g, args):
    g = g.sort_values("ts").drop_duplicates("ts", keep="first")
    step_min = g["ts"].diff().dt.total_seconds().div(60).median()
    if not np.isfinite(step_min) or step_min <= 0:
        step_min = args.step
    k = g["kwh"].to_numpy(dtype=float)
    d = np.diff(k[~np.isnan(k)])
    # A running register almost never steps down AND rises steadily with time
    # (rank correlation with time near 1). Flat or noisy per-interval values fail
    # the second test even when most steps are zero.
    kk = pd.Series(k).dropna()
    rho = kk.reset_index(drop=True).rank().corr(pd.Series(np.arange(len(kk)), dtype=float)) if len(kk) > 10 else np.nan  # Spearman without scipy
    cumulative = bool(len(d) > 10 and (d >= -1e-9).mean() > 0.99 and np.isfinite(rho) and rho > 0.95)
    if cumulative:
        e = g["kwh"].diff()
        e[e < 0] = np.nan  # register reset / glitch
        # a step across a gap holds the energy of the missed readings too; drop it, because
        # the bin total is later scaled up for missing readings (otherwise it is counted twice)
        gap = g["ts"].diff().dt.total_seconds().div(60) > 1.5 * step_min
        e[gap.to_numpy()] = np.nan
        # first reading has no step
    else:
        e = g["kwh"].copy()
        e[e < 0] = np.nan
    cap = args.cap_kw * step_min / 60.0
    spikes = int((e > cap).sum())
    e[e > cap] = np.nan
    out = pd.DataFrame({"ts": g["ts"].to_numpy(), "e": e.to_numpy()})
    if "volt" in g:
        out["sup"] = (g["volt"].to_numpy() >= 100).astype(float)
        out.loc[g["volt"].isna().to_numpy(), "sup"] = np.nan
    return out, {"mode": "cumulative" if cumulative else "interval", "step_min": float(step_min), "spikes": spikes}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", default="/tmp/realdata/raw")
    ap.add_argument("--out", default="/tmp/realdata")
    ap.add_argument("--bin", type=int, default=15, choices=[15, 30, 60])
    ap.add_argument("--step", type=float, default=3.0, help="expected reading step, minutes")
    ap.add_argument("--min-cov", type=float, default=0.8)
    ap.add_argument("--cap-kw", type=float, default=15.0)
    ap.add_argument("--dayfirst", type=lambda x: x.lower() in ("1", "true", "yes"), default=None)
    args = ap.parse_args()

    paths = sorted(p for ext in ("csv", "tab", "tsv", "txt") for p in glob.glob(os.path.join(args.raw, f"*.{ext}")))
    if not paths:
        sys.exit(f"No data files in {args.raw}")
    bins_all, sup_all, qual, finfo = [], [], {}, []
    meters_city = {}
    for p in paths:
        print("reading", os.path.basename(p))
        try:
            df, info = load_file(p, args)
        except Exception as ex:  # readme / codebook / odd file: skip, never execute
            print(f"  skip {os.path.basename(p)}: {type(ex).__name__}: {str(ex)[:120]}")
            continue
        if df is None:
            continue
        finfo.append(info)
        city = city_from_name(p)
        for m, g in df.groupby("meter", sort=False):
            meters_city.setdefault(m, set()).add(city)
            r, q = per_meter(g, args)
            r["bin"] = r["ts"].dt.floor(f"{args.bin}min")
            agg = r.groupby("bin").agg(e=("e", "sum"), n=("e", "count"))
            if "sup" in r:
                agg["sup"] = r.groupby("bin")["sup"].mean()
            agg["meter"] = m
            agg["city"] = city
            agg["file"] = info["file"]
            bins_all.append(agg.reset_index())
            qq = qual.setdefault(m, {"city": city, "modes": set(), "spikes": 0, "step_min": q["step_min"]})
            qq["modes"].add(q["mode"]); qq["spikes"] += q["spikes"]
        del df
    if not bins_all:
        sys.exit("No usable files (columns not found).")
    b = pd.concat(bins_all, ignore_index=True)
    # same meter+bin from two files (year boundary): keep the fuller one
    b = b.sort_values("n", ascending=False).drop_duplicates(["meter", "city", "bin"], keep="first")
    clash = {m for m, c in meters_city.items() if len(c) > 1}
    b["home_id"] = np.where(b["meter"].isin(clash), b["city"].str[:3].str.upper() + "_" + b["meter"], b["meter"])
    expected = args.bin / args.step
    keep = b["n"] >= np.ceil(args.min_cov * expected)
    b["kw"] = b["e"] * (expected / b["n"]) / (args.bin / 60.0)
    kept = b[keep].sort_values(["bin", "home_id"])

    os.makedirs(args.out, exist_ok=True)
    out = pd.DataFrame({"timestamp": kept["bin"].dt.strftime("%Y-%m-%dT%H:%M:%S+05:30"),
                        "home_id": kept["home_id"], "kw": kept["kw"].round(4)})
    out.to_csv(os.path.join(args.out, "clean_homes.csv.gz"), index=False, compression="gzip")
    if "sup" in b:
        s = b[b["sup"].notna()].sort_values(["bin", "home_id"])
        pd.DataFrame({"timestamp": s["bin"].dt.strftime("%Y-%m-%dT%H:%M:%S+05:30"),
                      "home_id": s["home_id"], "supply_frac": s["sup"].round(3)}
                     ).to_csv(os.path.join(args.out, "supply_status.csv.gz"), index=False, compression="gzip")

    rows = []
    for h, g in b.groupby("home_id"):
        gk = g[g["n"] >= np.ceil(args.min_cov * expected)]
        first, last = g["bin"].min(), g["bin"].max()
        span = int((last - first) / pd.Timedelta(minutes=args.bin)) + 1
        m = g["meter"].iloc[0]
        rows.append({"home_id": h, "city": g["city"].iloc[0], "first": first, "last": last,
                     "bins_kept": len(gk), "bins_in_span": span, "coverage": round(len(gk) / span, 3),
                     "kwh_mode": "/".join(sorted(qual[m]["modes"])), "reading_step_min": qual[m]["step_min"],
                     "spikes_dropped": qual[m]["spikes"],
                     "mean_kw": round(gk["kw"].mean(), 3) if len(gk) else np.nan,
                     "p99_kw": round(gk["kw"].quantile(0.99), 3) if len(gk) else np.nan,
                     "outage_share": round(1 - g["sup"].mean(), 3) if "sup" in g and g["sup"].notna().any() else np.nan})
    qdf = pd.DataFrame(rows).sort_values(["city", "home_id"])
    qdf.to_csv(os.path.join(args.out, "quality_by_home.csv"), index=False)

    prof = kept.groupby(kept["bin"].dt.hour)["kw"].mean()
    summ = {"files": finfo, "bin_minutes": args.bin, "rows_out": int(len(out)), "homes": int(out["home_id"].nunique()),
            "first": str(kept["bin"].min()), "last": str(kept["bin"].max()),
            "bins_dropped_low_coverage": int((~keep).sum()),
            "mean_kw_by_hour_IST": {int(k): round(float(v), 3) for k, v in prof.items()},
            "peak_hour_IST": int(prof.idxmax()), "min_hour_IST": int(prof.idxmin()),
            "timezone_check": ("ok: peak in evening/night" if prof.idxmax() >= 18 or prof.idxmax() <= 1
                               else "CHECK: daily peak not in evening; timestamps may not be IST"),
            "meter_ids_prefixed_for_city_clash": sorted(clash)}
    with open(os.path.join(args.out, "quality_summary.json"), "w") as f:
        json.dump(summ, f, indent=1, default=str)
    print(json.dumps({k: v for k, v in summ.items() if k != "files"}, indent=1, default=str))


if __name__ == "__main__":
    main()
