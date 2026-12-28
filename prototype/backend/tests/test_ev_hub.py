"""EV hub, wiring, forecast error and sustainability metrics."""
import pytest

from feederflex import economics
from feederflex.engine import EV_HUB_CAP_KW, Params, run
from feederflex.scenario import build

T1, T4 = "T1 poorest", "T4 upper"
HUB = dict(evening_cap_kw=EV_HUB_CAP_KW, ev_vehicles=15, swap_kwh_day=20.0)


@pytest.fixture(scope="module")
def hub():
    return {p: run(Params(policy=p, **HUB)).summary() for p in ("none", "profit", "fair")}


@pytest.fixture(scope="module")
def hub_only():
    return {p: run(Params(policy=p, wiring="hub_only", **HUB)).summary() for p in ("profit", "fair")}


def test_no_hub_by_default_and_households_unchanged():
    a, b = build(solar_source="simulated"), build(solar_source="simulated", ev_vehicles=15, swap_kwh_day=20)
    assert a.ev is None and b.ev is not None
    assert (a.dem == b.dem).all()             # the hub has its own random draws


def test_hub_jobs_add_up():
    sc = build(solar_source="simulated", ev_vehicles=15, swap_kwh_day=20)
    bays = [j for j in sc.ev.jobs if j.kind == "bays"]
    assert len(bays) == 7
    for j in bays[:-1]:
        assert j.need == pytest.approx(15 * 6.0)
        assert j.unmanaged.sum() * 0.25 == pytest.approx(j.need, rel=1e-6)
        assert (j.unmanaged <= j.p_max + 1e-9).all()


def test_unmanaged_hub_charges_in_the_evening(hub):
    su = hub["none"]["sustainability"]
    assert su["ev_kwh_evening_unmanaged"] > 300


def test_fair_moves_ev_charging_out_of_the_peak_and_drivers_leave_charged(hub):
    su = hub["fair"]["sustainability"]
    assert su["ev_kwh_evening"] < 0.25 * su["ev_kwh_evening_unmanaged"]
    assert su["ev_need_met_worst_pct"] > 99.0


def test_profit_sells_evening_headroom_to_ev_and_poorest_pay(hub):
    p, f = hub["profit"], hub["fair"]
    assert p["sustainability"]["ev_kwh_evening"] > 2 * f["sustainability"]["ev_kwh_evening"]
    assert p["dark_min_avg_per_evening"][T1] > 5 * max(f["dark_min_avg_per_evening"][T1], 1)
    assert p["dark_min_avg_per_evening"][T4] < 5


def test_fair_keeps_the_floor_with_meter_caps(hub):
    assert hub["fair"]["floor"]["group_days_met"] == hub["fair"]["floor"]["group_days"]


def test_hub_only_wiring_spreads_darkness_evenly(hub_only):
    """With no lever inside homes every tier gets the same share, so the fair rule
    cannot protect one tier over another: the trap the smart-meter cap fixes."""
    for p in ("profit", "fair"):
        d = hub_only[p]["dark_min_avg_per_evening"]
        assert max(d.values()) - min(d.values()) < 3


def test_battery_never_charges_and_discharges_at_once(hub):
    for p in ("profit", "fair"):
        assert hub[p]["sustainability"]["simultaneous_charge_discharge_steps"] == 0


def test_import_within_limit_with_hub(hub):
    for p in ("profit", "fair"):
        assert hub[p]["import_over_cap_kwh"] < 1e-6


def test_forecast_error_run_stays_close():
    exact = run(Params(policy="fair", evening_cap_kw=20.0)).summary()
    noisy = run(Params(policy="fair", evening_cap_kw=20.0, forecast_noise=0.1)).summary()
    assert noisy["import_over_cap_kwh"] < 1e-6
    assert max(noisy["dark_min_avg_per_evening"].values()) < 30
    assert noisy["ens_kwh"] < 1.3 * exact["ens_kwh"] + 20


def test_sustainability_fields():
    s = run(Params(policy="fair", evening_cap_kw=20.0, days=2)).summary()["sustainability"]
    assert 0 < s["solar_used_pct"] <= 100
    assert s["co2_avoided_kg"] == pytest.approx(s["solar_used_kwh"] * s["co2_factor_kg_per_kwh"])
    assert s["ev_kwh_total"] is None


def test_hub_economics_is_labelled_and_positive():
    m = economics.hub_model()
    assert m["capex"] > 0 and 0 <= m["covered_pct"] <= 100
    assert "assumption" in m["note"].lower()


def test_ev_never_outranks_basic_load():
    """Heavy hub (30 vehicles x 10 kWh) at a tight limit: the fair rule must not charge
    EVs in the evening while homes lose basic load."""
    s = run(Params(policy="fair", evening_cap_kw=20.0, ev_vehicles=30, ev_kwh_each=10.0, days=3))
    sc = s.sc
    eve = sc.eve[:s.t]
    basic_short = (sc.dc[:s.t] - s.sv_c[:s.t]).sum(axis=1) > 0.05
    both = eve & basic_short & (s.ev[:s.t] > 0.05)
    assert both.sum() == 0


def test_fallback_shares_shortfall_equally():
    from feederflex.engine import Simulation
    s = Simulation(Params(policy="fair", evening_cap_kw=14.0, days=1))
    s.step(72)
    s.set_fault(True)
    s.step(20)
    t = 80
    frac = (s.sv_c[t] + s.sv_f[t]) / s.sc.dem[t]
    assert frac.max() - frac.min() < 1e-6


def test_profit_premium_sensitivity_is_monotone():
    lo = run(Params(policy="profit", evening_cap_kw=25.0, ev_premium_rs=0.0, **{k: v for k, v in HUB.items() if k != "evening_cap_kw"})).summary()
    hi = run(Params(policy="profit", evening_cap_kw=25.0, ev_premium_rs=200.0, **{k: v for k, v in HUB.items() if k != "evening_cap_kw"})).summary()
    assert lo["dark_min_avg_per_evening"][T1] < hi["dark_min_avg_per_evening"][T1]


def test_compare_reports_co2_against_no_control():
    from feederflex import compare as C
    r = C.compare(Params(evening_cap_kw=20.0, days=2))
    su = r["policies"]["fair"]["sustainability"]
    assert su["co2_extra_vs_no_control_kg"] == pytest.approx(su["solar_used_extra_kwh"] * su["co2_factor_kg_per_kwh"])
    assert r["policies"]["none"]["sustainability"]["co2_extra_vs_no_control_kg"] == 0
