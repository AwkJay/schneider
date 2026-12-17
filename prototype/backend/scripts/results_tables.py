"""Prints the tables used in docs/RESULTS.md.

  cd backend
  ../.venv/bin/python scripts/results_tables.py --cap 40.7                  # one case, all 4 policies
  ../.venv/bin/python scripts/results_tables.py --cap 14                    # stress test
  ../.venv/bin/python scripts/results_tables.py --cap 14 --solar public     # PVGIS Nashik solar
  ../.venv/bin/python scripts/results_tables.py --sweep                     # cap sweep 14..50 kW
"""
from __future__ import annotations

import argparse
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from feederflex.engine import Params, Simulation  # noqa: E402
from feederflex.scenario import TIER_NAMES  # noqa: E402

POLS = ("none", "greedy", "profit", "fair")
SWEEP_CAPS = (14, 20, 25, 30, 40, 50)


def one(cap: float, solar: str, pol: str) -> dict:
    return Simulation(Params(policy=pol, evening_cap_kw=cap, solar_source=solar)).run_to_end().summary()


def case(cap: float, solar: str):
    print(f"Evening limit {cap:g} kW, solar {solar}, 20 kWh battery, 7 days")
    print(f"{'policy':<8}" + "".join(f"{t.split()[0]:>8}" for t in TIER_NAMES)
          + f"{'ENS kWh':>10}{'SAIFI T1':>10}{'SAIFI T4':>10}{'solve ms':>10}")
    for pol in POLS:
        s = one(cap, solar, pol)
        d, n = s["dark_min_avg_per_evening"], s["interruptions"]
        print(f"{pol:<8}" + "".join(f"{d[t]:>8.0f}" for t in TIER_NAMES)
              + f"{s['ens_kwh']:>10.0f}{n[TIER_NAMES[0]]:>10d}{n[TIER_NAMES[3]]:>10d}{s['solve_ms_mean']:>10.0f}")


def sweep(solar: str):
    print(f"Cap sweep, solar {solar}: minutes dark per evening for T1")
    print(f"{'cap kW':>7}{'none':>7}{'profit':>8}{'fair':>6}{'ENS none':>10}{'ENS fair':>10}")
    for cap in SWEEP_CAPS:
        r = {p: one(float(cap), solar, p) for p in ("none", "profit", "fair")}
        t1 = TIER_NAMES[0]
        print(f"{cap:>7}" + "".join(f"{r[p]['dark_min_avg_per_evening'][t1]:>{w}.0f}"
                                    for p, w in (("none", 7), ("profit", 8), ("fair", 6)))
              + f"{r['none']['ens_kwh']:>10.0f}{r['fair']['ens_kwh']:>10.0f}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--cap", type=float, default=40.7)
    ap.add_argument("--solar", choices=("simulated", "public"), default="simulated")
    ap.add_argument("--sweep", action="store_true")
    a = ap.parse_args()
    sweep(a.solar) if a.sweep else case(a.cap, a.solar)
