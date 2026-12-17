"""ESMI calibration of the evening limit.

Prayas ESMI (docs/EVIDENCE.md) measured about 18 minutes of average evening
(5 to 11 pm) outage in rural Maharashtra. We find the evening limit (kW) at which
the no-battery case gives about 18 dark minutes per evening for the average
household, everything else unchanged, then run all four policies at that limit.

Run:  cd backend && ../.venv/bin/python scripts/calibrate_esmi.py
"""
from __future__ import annotations

import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from feederflex import metrics  # noqa: E402
from feederflex.engine import Params, Simulation  # noqa: E402
from feederflex.scenario import TIER_NAMES, build  # noqa: E402

TARGET_MIN = 18.0


def avg_household_dark(dark: dict, tier_hh: dict) -> float:
    n = sum(tier_hh.values())
    return sum(dark[t] * tier_hh[t] for t in TIER_NAMES) / n


def none_dark(cap: float, solar_source: str = "simulated") -> float:
    p = Params(policy="none", evening_cap_kw=cap, solar_source=solar_source)
    sim = Simulation(p).run_to_end()
    sc = build(seed=p.seed, days=p.days, evening_cap_kw=cap, solar_source=solar_source)
    return avg_household_dark(sim.summary()["dark_min_avg_per_evening"],
                              {t: sc.tier_hh(t) for t in TIER_NAMES})


def calibrate(target: float = TARGET_MIN, lo: float = 14.0, hi: float = 60.0,
              tol: float = 0.01, solar_source: str = "simulated") -> float:
    """Bisect the evening limit. Dark minutes fall as the limit rises."""
    assert none_dark(lo, solar_source) > target > none_dark(hi, solar_source)
    while hi - lo > tol:
        mid = 0.5 * (lo + hi)
        if none_dark(mid, solar_source) > target:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def main():
    t0 = time.time()
    cap = calibrate()
    cap_r = round(cap, 1)
    print(f"Target: {TARGET_MIN:g} min dark per evening, average household, no battery")
    print(f"Bisected evening limit: {cap:.3f} kW (rounded {cap_r} kW), "
          f"no battery gives {none_dark(cap_r):.2f} min at {cap_r} kW")
    print(f"(bisection took {time.time() - t0:.0f} s)\n")
    sc = build(evening_cap_kw=cap_r, solar_source="simulated")
    hh = {t: sc.tier_hh(t) for t in TIER_NAMES}
    res, hit = {}, {}
    for pol in ("none", "greedy", "profit", "fair"):
        sim = Simulation(Params(policy=pol, evening_cap_kw=cap_r, solar_source="simulated")).run_to_end()
        res[pol] = sim.summary()
        hit[pol] = sum(metrics.dark_minutes_day(sim.sc, sim.sv_c, d, sim.sc.T)[TIER_NAMES[0]] > 0.5
                       for d in range(sim.sc.T // 96))
    print(f"All policies at {cap_r} kW, 20 kWh battery, simulated solar, 7 days")
    print(f"{'policy':<8}" + "".join(f"{t.split()[0]:>8}" for t in TIER_NAMES)
          + f"{'avg hh':>9}{'ENS kWh':>10}{'SAIFI T1':>10}{'SAIFI T4':>10}{'T1 eves hit':>12}{'gap min':>9}")
    for pol, s in res.items():
        d = s["dark_min_avg_per_evening"]
        n = s["interruptions"]
        print(f"{pol:<8}" + "".join(f"{d[t]:>8.1f}" for t in TIER_NAMES)
              + f"{avg_household_dark(d, hh):>9.1f}{s['ens_kwh']:>10.0f}"
              + f"{n[TIER_NAMES[0]]:>10d}{n[TIER_NAMES[3]]:>10d}{hit[pol]:>12d}{s['fairness_gap_min_avg']:>9.1f}")
    dp, df = res["profit"]["dark_min_avg_per_evening"], res["fair"]["dark_min_avg_per_evening"]
    print("\nSAIFI = interruptions over the 7 days (runs where a house group gets under half its basic load).")
    print("T1 eves hit = evenings (of 7) where T1 loses more than 0.5 min of basic load.")
    print("Profit minus fair, minutes dark per evening:",
          {t.split()[0]: round(float(dp[t] - df[t]), 1) for t in TIER_NAMES})
    print(f"Profit-vs-fair gap (worst tier minus best tier): profit "
          f"{res['profit']['fairness_gap_min_avg']:.1f} min, fair {res['fair']['fairness_gap_min_avg']:.1f} min")
    print(f"Solve time mean (fair): {res['fair']['solve_ms_mean']:.0f} ms")


if __name__ == "__main__":
    main()
