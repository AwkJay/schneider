"""Headline numbers from sim_reference/RESULTS.md must come out of this code.

All runs use the simulated solar profile (solar_source='simulated') so the tests
do not move if a public solar csv is added to data/. Evening solar is zero, so
dark minutes would not change anyway.

Stress test: 14 kW evening limit. Calibrated case: 40.7 kW (see scripts/calibrate_esmi.py).
Minutes dark = unmet basic-load energy divided by the tier's mean basic draw.
"""
import os
import sys

import pytest

from feederflex import compare as C
from feederflex.engine import CALIBRATED_CAP_KW, STRESS_CAP_KW, Params, run
from feederflex.scenario import build

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import calibrate_esmi  # noqa: E402

T1, T2, T3, T4 = "T1 poorest", "T2 low", "T3 middle", "T4 upper"
POLS = ("none", "greedy", "profit", "fair")


@pytest.fixture(scope="module")
def results():
    return {p: run(Params(policy=p, evening_cap_kw=STRESS_CAP_KW, solar_source="simulated")).summary()
            for p in POLS}


@pytest.fixture(scope="module")
def calibrated():
    return {p: run(Params(policy=p, evening_cap_kw=CALIBRATED_CAP_KW, solar_source="simulated")).summary()
            for p in POLS}


def mins(r, tier):
    return r["dark_min_avg_per_evening"][tier]


def test_no_battery_178(results):
    r = results["none"]
    assert mins(r, T1) == pytest.approx(178, abs=4)
    assert mins(r, T4) == pytest.approx(178, abs=4)


def test_greedy_125_8(results):
    r = results["greedy"]
    assert mins(r, T1) == pytest.approx(125, abs=5)
    assert mins(r, T4) == pytest.approx(8, abs=5)


def test_profit_263_0(results):
    r = results["profit"]
    assert mins(r, T1) == pytest.approx(263, abs=6)
    assert mins(r, T4) == pytest.approx(0, abs=3)


def test_fair_spreads_the_shortfall(results):
    """Test the properties, not exact minutes: above the 95% floor the LP has many
    equal-cost answers, so a few minutes between tiers is tie-breaking and moves
    with the solver version."""
    r, p, n = results["fair"], results["profit"], results["none"]
    d = r["dark_min_avg_per_evening"]
    assert max(d.values()) < 0.25 * mins(n, T1)            # far below no battery (178)
    assert max(d.values()) - min(d.values()) < 15            # no tier carries the shortfall
    assert mins(r, T1) < 0.25 * mins(p, T1)                  # far below profit-first (263)
    assert r["ens_kwh"] == pytest.approx(p["ens_kwh"], abs=3)  # same energy served


def test_floor_report_is_honest(results):
    """At 14 kW the promise cannot be kept on every day. The report says so."""
    f = results["fair"]["floor"]
    assert f["group_days"] == 84
    assert f["group_days_met"] >= 75
    assert f["group_days_met"] == 84 - len(f["shortfall"])
    assert all(x["pct"] < 95.0 for x in f["shortfall"])
    assert f["worst_day_pct"] > 85.0


def test_no_simultaneous_charge_and_discharge(results):
    for p in ("profit", "fair"):
        assert results[p]["sustainability"]["simultaneous_charge_discharge_steps"] == 0


def test_ens_735_to_614(results):
    assert results["none"]["ens_kwh"] == pytest.approx(735, abs=3)
    for p in ("greedy", "profit", "fair"):
        assert results[p]["ens_kwh"] == pytest.approx(614, abs=3)


def test_dark_minutes_independent_check():
    """No-battery case from first principles: supply 14 kW vs mean evening
    demand; proportional shedding gives each household the same unmet share."""
    sc = build(solar_source="simulated")
    eve = sc.eve
    dem = sc.dem.sum(axis=1)
    unmet = (1 - 14.0 / dem[eve]).clip(0)       # fraction shed in each evening step
    dc = sc.dc.sum(axis=1)[eve]
    unmet_basic = (dc * unmet).sum() / dc.sum()
    expected = unmet_basic * 5 * 60             # share of a 5 h evening
    r = run(Params(policy="none", evening_cap_kw=14.0, solar_source="simulated")).summary()
    mean_min = sum(r["dark_min_avg_per_evening"].values()) / 4
    assert mean_min == pytest.approx(expected, rel=0.05)


def test_fair_floor_holds(results):
    r = results["fair"]
    for t, v in r["crit_served_pct"].items():
        assert v >= 94.9, (t, v)


def test_profit_hurts_poorest_more_than_no_battery(results):
    assert mins(results["profit"], T1) > mins(results["none"], T1)


def test_compare_endpoint_shape():
    res = C.compare(Params(solar_source="simulated"))
    assert set(res["policies"]) == {"none", "greedy", "profit", "fair"}


# ---- ESMI-calibrated case -------------------------------------------------

def test_calibration_reproduces_cap():
    cap = calibrate_esmi.calibrate()
    assert cap == pytest.approx(CALIBRATED_CAP_KW, abs=0.1)


def test_calibrated_no_battery_is_18_min(calibrated):
    r = calibrated["none"]
    hh = {t: build(evening_cap_kw=CALIBRATED_CAP_KW, solar_source="simulated").tier_hh(t) for t in (T1, T2, T3, T4)}
    avg = calibrate_esmi.avg_household_dark(r["dark_min_avg_per_evening"], hh)
    assert avg == pytest.approx(18, abs=1.0)
    for t in (T1, T2, T3, T4):
        assert mins(r, t) == pytest.approx(18, abs=1.5)


def test_calibrated_battery_policies_clear_the_gap(calibrated):
    # at a typical evening limit the 20 kWh battery covers the shortfall for every policy
    for p in ("greedy", "profit", "fair"):
        for t in (T1, T2, T3, T4):
            assert mins(calibrated[p], t) < 1.0
        assert calibrated[p]["ens_kwh"] < 5
    assert calibrated["none"]["ens_kwh"] > 50
    # so profit and fair give the same result here: the policy gap shows up under stress
    gap = abs(calibrated["profit"]["fairness_gap_min_avg"] - calibrated["fair"]["fairness_gap_min_avg"])
    assert gap < 1.0
