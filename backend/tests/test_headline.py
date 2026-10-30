"""Headline numbers from sim_reference/RESULTS.md must come out of this code.

All runs use the simulated solar profile (solar_source='simulated') so the tests
do not move if a public solar csv is added to data/. Evening solar is zero, so
dark minutes would not change anyway.

Two minute conventions:
  ref   what the Phase 1 reference prints (summed kW divided by hours instead of steps)
  true  corrected value, exactly 4x larger (the reference under-states by 1/DT)
"""
import pytest

from feederflex import compare as C
from feederflex.engine import Params, run
from feederflex.scenario import DT, build

T1, T2, T3, T4 = "T1 poorest", "T2 low", "T3 middle", "T4 upper"


@pytest.fixture(scope="module")
def results():
    return {p: run(Params(policy=p, solar_source="simulated")).summary()
            for p in ("none", "greedy", "profit", "fair")}


def ref(r, tier):
    return r["dark_min_avg_per_evening_ref"][tier]


def test_no_battery_44(results):
    r = results["none"]
    assert ref(r, T1) == pytest.approx(44, abs=1.5)
    assert ref(r, T4) == pytest.approx(44, abs=1.5)


def test_greedy_31_2(results):
    r = results["greedy"]
    assert ref(r, T1) == pytest.approx(31, abs=1.5)
    assert ref(r, T4) == pytest.approx(2, abs=1.5)


def test_profit_66_0(results):
    r = results["profit"]
    assert ref(r, T1) == pytest.approx(66, abs=2)
    assert ref(r, T4) == pytest.approx(0, abs=1)


def test_fair_8_8(results):
    r = results["fair"]
    # reference rolling run prints 8.7 / 8.2; the 1-2 minute spread is tie-breaking
    # above the 95 percent floor (RESULTS.md correction 5)
    assert ref(r, T1) == pytest.approx(8, abs=2)
    assert ref(r, T4) == pytest.approx(8, abs=2)


def test_ens_735_to_614(results):
    assert results["none"]["ens_kwh"] == pytest.approx(735, abs=3)
    for p in ("greedy", "profit", "fair"):
        assert results[p]["ens_kwh"] == pytest.approx(614, abs=3)


def test_true_minutes_are_4x_reference(results):
    for p, r in results.items():
        for t in (T1, T4):
            assert r["dark_min_avg_per_evening"][t] == pytest.approx(
                r["dark_min_avg_per_evening_ref"][t] / DT, rel=1e-9)


def test_true_minutes_independent_check():
    """No-battery case from first principles: supply 14 kW vs mean evening
    demand; proportional shedding gives each household the same unmet share."""
    sc = build(solar_source="simulated")
    eve = sc.eve
    dem = sc.dem.sum(axis=1)
    unmet = (1 - 14.0 / dem[eve]).clip(0)       # fraction shed in each evening step
    # weight by basic load (basic share differs per tier but shedding is proportional)
    dc = sc.dc.sum(axis=1)[eve]
    unmet_basic = (dc * unmet).sum() / dc.sum()
    mins = unmet_basic * 5 * 60                 # share of a 5 h evening
    r = run(Params(policy="none", solar_source="simulated")).summary()
    mean_true = sum(r["dark_min_avg_per_evening"].values()) / 4
    assert mean_true == pytest.approx(mins, rel=0.05)


def test_fair_floor_holds(results):
    r = results["fair"]
    for t, v in r["crit_served_pct"].items():
        assert v >= 94.9, (t, v)


def test_profit_hurts_poorest_more_than_no_battery(results):
    assert ref(results["profit"], T1) > ref(results["none"], T1)


def test_compare_endpoint_shape():
    res = C.compare(Params(solar_source="simulated"))
    assert set(res["policies"]) == {"none", "greedy", "profit", "fair"}
