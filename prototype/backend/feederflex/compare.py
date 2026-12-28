"""Whole-run comparisons across policies and the evening-limit sweep.
Results are cached in memory (and the sweep optionally on disk)."""
from __future__ import annotations

import json
import os
import threading

from .dispatch import POLICIES
from .engine import Params, run
from .scenario import TIER_NAMES, build

_cache: dict = {}
_lock = threading.Lock()
SWEEP_CAPS = [14, 20, 25, 30, 40, 50]
SWEEP_FILE = os.path.join(os.path.dirname(__file__), "sweep_cache.json")


def _label(p: Params) -> str:
    return build(seed=p.seed, days=1, solar_source=p.solar_source).solar_label


_SCEN_KEYS = ("wiring", "ev_vehicles", "ev_kwh_each", "ev_charger_kw", "swap_kwh_day", "forecast_noise")


def run_summary(p: Params) -> dict:
    sim = run(p)
    m = sim.summary()
    return dict(
        policy=p.policy,
        dark_min=m["dark_min_avg_per_evening"],
        worst_evening_min=m["worst_evening_min"],
        crit_served_pct=m["crit_served_pct"],
        fairness_gap_pp=m["fairness_gap_pp"],
        fairness_gap_min=m["fairness_gap_min_avg"],
        ens_kwh=m["ens_kwh"], ens_basic_kwh=m["ens_basic_kwh"],
        interruptions=m["interruptions"],
        flex_delayed_peak_kwh=m["flex_delayed_peak_kwh"],
        battery_shifted_kwh=m["battery_shifted_kwh"],
        peak_import_evening_kw=m["peak_import_evening_kw"],
        import_over_cap_kwh=m["import_over_cap_kwh"],
        solve_ms_mean=m["solve_ms_mean"],
        sustainability=m["sustainability"],
        floor=m["floor"],
    )


def compare(base: Params) -> dict:
    key = ("cmp",) + tuple(sorted((k, v) for k, v in base.__dict__.items() if k != "policy"))
    with _lock:
        if key in _cache:
            return _cache[key]
    out = {}
    for pol in POLICIES:
        q = Params(**{**base.__dict__, "policy": pol})
        out[pol] = run_summary(q)
    # what the controller itself adds: solar used and CO2 against no control
    ref = out["none"]["sustainability"]
    for pol in POLICIES:
        su = out[pol]["sustainability"]
        su["solar_used_extra_kwh"] = su["solar_used_kwh"] - ref["solar_used_kwh"]
        su["co2_extra_vs_no_control_kg"] = su["solar_used_extra_kwh"] * su["co2_factor_kg_per_kwh"]
    res = dict(params={k: v for k, v in base.__dict__.items() if k != "policy"},
               solar_label=_label(base), tiers=TIER_NAMES, policies=out)
    with _lock:
        _cache[key] = res
    return res


def cap_sweep(base: Params, caps=None, policies=("none", "profit", "fair")) -> dict:
    caps = caps or SWEEP_CAPS
    rows = []
    for cap in caps:
        row = dict(cap_kw=cap)
        for pol in policies:
            q = Params(**{**base.__dict__, "policy": pol, "evening_cap_kw": float(cap)})
            s = run_summary(q)
            row[pol] = dict(dark_min=s["dark_min"], ens_kwh=s["ens_kwh"],
                            floor_days_met=s["floor"]["group_days_met"],
                            ev_kwh_evening=s["sustainability"]["ev_kwh_evening"])
        rows.append(row)
    return dict(params={k: v for k, v in base.__dict__.items() if k not in ("policy", "evening_cap_kw")},
                solar_label=_label(base), caps=caps, policies=list(policies), rows=rows)


def cached_sweep(base: Params) -> dict | None:
    """Disk cache is valid only for the default scenario: default battery, solar size
    and days, simulated solar, no EV hub, smart-meter caps, exact forecast."""
    d = Params()
    same = ((base.battery_kwh, base.solar_kwp, base.days, base.seed, base.solar_source)
            == (d.battery_kwh, d.solar_kwp, d.days, d.seed, "simulated")
            and all(getattr(base, k) == getattr(d, k) for k in _SCEN_KEYS))
    if same and os.path.exists(SWEEP_FILE):
        with open(SWEEP_FILE) as f:
            return json.load(f)
    with _lock:
        return _cache.get(_sweep_key(base))


def store_sweep(base: Params, res: dict):
    with _lock:
        _cache[_sweep_key(base)] = res


def _sweep_key(base: Params):
    return ("sweep", base.battery_kwh, base.solar_kwp, base.days, base.solar_source) + tuple(
        getattr(base, k) for k in _SCEN_KEYS)
