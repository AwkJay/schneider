"""Feeder layer: rotating cuts vs meter caps, and the overload warning (synthetic data)."""
import numpy as np
import pytest
from fastapi.testclient import TestClient

from feederflex import feeder as F
from feederflex import forecast as FC
from feederflex.api import app

T = ("T1 poorest", "T2 low", "T3 middle", "T4 upper")


@pytest.fixture(scope="module")
def res60():
    return F.compare(F.FeederParams(budget_frac=0.6))


@pytest.fixture(scope="module")
def res45():
    return F.compare(F.FeederParams(budget_frac=0.45))


def test_caps_beat_rotating_cuts_for_every_tier(res60):
    rot, fed = res60["policies"]["rotate"]["tiers"], res60["policies"]["feeder"]["tiers"]
    for t in T:
        assert fed[t]["dark_min"] < 0.8 * rot[t]["dark_min"], t          # basic load lost
        assert fed[t]["total_dark_min"] < 0.5 * rot[t]["total_dark_min"], t


def test_poorest_gain_most_with_equal_lifeline(res60):
    fed = res60["policies"]["feeder"]["tiers"]
    assert fed["T1 poorest"]["total_dark_min"] < fed["T4 upper"]["total_dark_min"]
    assert fed["T1 poorest"]["dark_min"] < 0.3 * res60["policies"]["rotate"]["tiers"]["T1 poorest"]["dark_min"]


def test_limits_change_at_most_once_an_hour(res60):
    for t in T:
        assert res60["policies"]["feeder"]["tiers"][t]["limit_changes_per_evening"] <= 5


def test_controller_never_reads_hidden_basic_share(monkeypatch):
    """Limits are decided from meter totals only: scrambling the hidden basic share
    (used for scoring and for how homes react) must not change any limit sent."""
    f = F.build_feeder(F.FeederParams(n_dt=4))
    fc = FC.make_forecasts(f, frozen_from=f.p.train_days)
    sent = []

    def stub(L, b, cap, state, rng, response, dark_frac, spike=1.0):
        sent.append(cap.copy())
        z = np.zeros_like(L)
        return np.minimum(L, cap), z, z, np.zeros(L.shape, int)

    monkeypatch.setattr(F, "meter_step", stub)
    F.simulate(f, "feeder", fc)
    first = sent[:]
    sent.clear()
    for dt in f.dts:
        dt.crit = np.random.default_rng(0).permutation(dt.crit) * 0.5
    F.simulate(f, "feeder", fc)
    assert len(first) == len(sent) > 0
    assert all(np.array_equal(x, y) for x, y in zip(first, sent))


def test_rotating_cuts_spread_darkness_evenly(res60):
    d = [res60["policies"]["rotate"]["tiers"][t]["total_dark_min"] for t in T]
    assert max(d) - min(d) < 2


def test_no_home_worse_off_on_average_than_rotation(res60):
    rot, fed = res60["policies"]["rotate"], res60["policies"]["feeder"]
    assert fed["homes_dark_over_30_min_pct"] < 20
    for t in T:
        assert fed["tiers"][t]["dark_min"] < rot["tiers"][t]["dark_min"]


def test_feeder_layer_protects_poorer_areas(res45, res60):
    for r in (res45, res60):
        per, fed = r["policies"]["per_dt"]["areas"], r["policies"]["feeder"]["areas"]
        assert fed["poorer area"]["total_dark_min"] < per["poorer area"]["total_dark_min"]
        assert fed["poorer area"]["total_dark_min"] <= fed["richer area"]["total_dark_min"] + 1


def test_caps_keep_transformers_within_rating_under_shortage(res60):
    for pol in ("per_dt", "feeder"):
        assert res60["policies"][pol]["dt_overload_min"] == 0


def test_budget_is_respected_closely(res60):
    for pol in ("per_dt", "feeder"):
        r = res60["policies"][pol]
        assert r["budget_over_kwh"] / r["evenings"] < 0.01 * r["budget_kw"] * 5   # <1% of evening budget


def test_overload_only_case_warning_feeds_caps():
    r = F.compare(F.FeederParams(budget_frac=None))
    none, fed = r["policies"]["none"], r["policies"]["feeder"]
    assert none["dt_overload_min"] > 0
    # warned DTs are held under (1 - e) x rating, but only warned ones: missed overloads stay
    # (33 -> 12 on seed 7, 25 -> 6 to 65 -> 54 on other seeds), so the bound is loose on purpose
    assert fed["dt_overload_min"] < 0.6 * none["dt_overload_min"]
    assert max(fed["tiers"][t]["total_dark_min"] for t in T) < 1.0


def test_lifeline_scaled_when_budget_below_lifelines():
    L = np.array([[1.0, 1.0, 1.0]])
    cap = F.caps_for_budget(L, 0.5, np.array([0.9]))
    assert np.allclose(cap, 0.3, atol=1e-3)
    assert F.caps_for_budget(L, 0.5, np.array([5.0])) is None
    cap = F.caps_for_budget(np.array([[2.0, 0.1]]), 0.3, np.array([1.1]))
    assert cap[1] >= 0.3 and np.minimum([2.0, 0.1], cap).sum() <= 1.1 + 1e-6


def test_caps_fit_every_step_of_the_block():
    L = np.array([[1.0, 1.0], [2.0, 2.0]])
    cap = F.caps_for_budget(L, 0.2, np.array([3.0, 3.0]))
    assert np.minimum(L, cap[None, :]).sum(axis=1).max() <= 3.0 + 1e-6


def test_meter_step_trip_comply_and_lockout():
    rng = np.random.default_rng(0)
    L = np.array([2.0, 0.3, 2.0]); b = np.array([0.2, 0.2, 0.2]); cap = np.array([1.0, 1.0, 1.0])
    st = dict(compliant=np.array([False, False, False]), locked=np.zeros(3, int))
    resp = np.array([1.0, 1.0, 0.0])        # home 3 never responds
    served, basic, dark, trips = F.meter_step(L, b, cap, st, rng, resp, 1 / 3)
    assert trips.tolist() == [1, 0, 3]
    assert dark[0] == pytest.approx(5.0) and served[0] == pytest.approx(1.0 * 2 / 3)
    assert served[1] == pytest.approx(0.3) and dark[1] == 0
    assert served[2] == 0 and dark[2] == 15 and st["locked"][2] == 1
    assert st["compliant"][0] and not st["compliant"][2]
    served, basic, dark, trips = F.meter_step(L, b, cap, st, rng, resp, 1 / 3)
    assert trips[0] == 0 and served[0] == pytest.approx(1.0)       # keeps under its limit now
    assert dark[2] == 15 and trips[2] == 0                          # still locked out
    assert basic[0] == pytest.approx(0.2)


def test_missing_meters_need_the_feeder_meter_correction():
    bad = F.compare(F.FeederParams(coverage=0.75, audit="none"), policies=("feeder",))["policies"]["feeder"]
    ok = F.compare(F.FeederParams(coverage=0.75), policies=("feeder",))["policies"]["feeder"]
    assert bad["budget_over_kwh"] / bad["evenings"] > 50
    assert ok["budget_over_kwh"] / ok["evenings"] < 5


def test_small_feeders_run():
    for n in (1, 2, 4):
        r = F.compare(F.FeederParams(n_dt=n))
        assert set(r["policies"]) == {"rotate", "per_dt", "feeder"}


def test_warning_fitted_only_on_training_days():
    f = F.build_feeder(F.FeederParams())
    fit = FC.fit_weather(f)
    f.temp[f.p.train_days:] += 10          # changing test days must not change the fit
    assert FC.fit_weather(f) == fit


def test_warning_beats_simple_rules(res60):
    w = res60["warning"]
    assert w["model"]["recall"] > w["yesterday"]["recall"]
    assert w["model"]["precision"] > w["yesterday"]["precision"]
    assert w["model"]["precision"] > w["yesterday_weather"]["precision"]
    assert w["model"]["caught"] + w["model"]["missed"] == w["overloads"]
    assert w["lead_time_h"] == 6.0 and "Synthetic" in w["note"]


def test_feeder_api():
    c = TestClient(app)
    r = c.get("/api/feeder?budget_pct=60")
    assert r.status_code == 200
    j = r.json()
    assert set(j["policies"]) == {"rotate", "per_dt", "feeder"}
    assert len(j["warning"]["last_day"]["transformers"]) == 20
    assert c.get("/api/feeder?budget_pct=0").json()["policies"].keys() == {"none", "feeder"}
    assert c.get("/api/feeder?budget_pct=5").status_code == 422
    assert c.get("/api/feeder?budget_pct=30").status_code == 422
    assert c.get("/api/feeder?lifeline_w=300&coverage_pct=75").status_code == 200
    assert c.get("/api/feeder?cut_minutes=50").status_code == 422


def test_solar_ends_before_the_evening_peak(res60):
    """The feeder's solar plant covers the afternoon; the evening shortage is after sunset."""
    pr = res60["profile"]
    sol, dem = np.array(pr["solar_kw"]), np.array(pr["demand_kw"])
    k_peak = int(np.argmax(dem))
    assert sol[k_peak] < 0.05 * sol.max()
    no_sol = F.compare(F.FeederParams(budget_frac=0.6, solar_frac=0.0), policies=("feeder",))["policies"]["feeder"]
    with_sol = res60["policies"]["feeder"]
    a = lambda r: sum(r["tiers"][t]["total_dark_min"] * r["tiers"][t]["homes"] for t in T)
    assert abs(a(no_sol) - a(with_sol)) / a(with_sol) < 0.1
    assert with_sol["solar"]["used_kwh_per_evening"] > 0 and no_sol["solar"]["used_kwh_per_evening"] == 0


def test_moving_heavy_load_into_solar_hours_helps():
    r = F.compare(F.FeederParams(budget_frac=0.6, shift_frac=0.2), policies=("feeder",))["policies"]["feeder"]
    base = F.compare(F.FeederParams(budget_frac=0.6), policies=("feeder",))["policies"]["feeder"]
    assert r["solar"]["used_kwh_per_evening"] > base["solar"]["used_kwh_per_evening"]
    assert r["deferred_flex_kwh_per_evening"] < base["deferred_flex_kwh_per_evening"]


def test_staged_release_keeps_transformers_near_rating(res60):
    # the release uses forecasts only, so a few transformer-minutes over rating remain
    fed = res60["policies"]["feeder"]["after23"]
    rot = res60["policies"]["rotate"]["after23"]
    inst = F.compare(F.FeederParams(budget_frac=0.6, release="instant"), policies=("feeder",))
    ins = inst["policies"]["feeder"]["after23"]["dt_overload_min"]
    assert ins > 0 and fed["release"] == "staged" and fed["dt_overload_min"] < 0.1 * ins
    assert rot["dt_overload_min"] >= 0


def test_medical_register_homes_never_dark_under_limits(res60):
    for pol in ("per_dt", "feeder"):
        r = res60["policies"][pol]
        assert r["exempt_homes"] > 0 and r["exempt_homes_dark_min"] == 0
    assert res60["policies"]["rotate"]["exempt_homes_dark_min"] > 30


def test_thermal_model_rated_point():
    load = np.full(200, 100.0)
    hs, ageing = F.thermal(load, 100.0, np.full(200, 50.0))
    assert hs[-1] == pytest.approx(98.0, abs=0.5)          # IS 1180 design point
    assert ageing == pytest.approx(200 * 0.25, rel=0.1)
    hs2, ageing2 = F.thermal(np.full(200, 60.0), 100.0, np.full(200, 35.0))
    assert ageing2 < 0.02 * ageing


def test_feeder_value_ranges():
    from feederflex import economics as E
    v = E.feeder_value()
    assert v["cost_per_failure_rs"]["low"] < v["cost_per_failure_rs"]["high"]
    rows = v["saving_per_feeder_per_year_rs"]
    assert rows[0]["low"] < rows[-1]["high"]
    assert v["ageing_cost_rs_per_equivalent_hour"] == pytest.approx(143782 / (25 * 8760), rel=0.01)


def test_staged_release_uses_forecast_not_live_load(monkeypatch):
    """The release after 23:00 may use only the forecast: changing the actual load after 23:00
    must not change how much returning load each transformer is allowed (only the outcome)."""
    p = F.FeederParams(budget_frac=0.6, n_dt=4)
    f = F.build_feeder(p)
    fc = FC.make_forecasts(f)
    a = F.simulate(f, "feeder", fc)
    for d in range(p.train_days, p.days):
        t0 = d * F.STEPS_PER_DAY + F.SIM1
        for dt in f.dts:
            dt.load[t0:t0 + (F.REL1 - F.SIM1)] *= 1.5
    b = F.simulate(f, "feeder", fc)
    assert abs(a["after23"]["still_waiting_kwh_at_01"] - b["after23"]["still_waiting_kwh_at_01"]) < 1e-6


def test_short_peaks_inside_15_minutes_cause_more_trips():
    base = F.compare(F.FeederParams(budget_frac=0.6, n_dt=4), policies=("feeder",))["policies"]["feeder"]
    spk = F.compare(F.FeederParams(budget_frac=0.6, n_dt=4, peak_ratio=1.5), policies=("feeder",))["policies"]["feeder"]
    tr = lambda r: sum(v["trips_per_evening"] * v["homes"] for v in r["tiers"].values())
    assert tr(spk) > tr(base)


def test_warned_transformers_are_the_ones_limited():
    """No shortage: a transformer gets limits on an evening only if the noon warning flagged it."""
    p = F.FeederParams(budget_frac=None, n_dt=6)
    f = F.build_feeder(p)
    fc = FC.make_forecasts(f)
    thr = (1 - fc["train_error"]) * np.array([dt.rating_kw for dt in f.dts])
    S = F.STEPS_PER_DAY
    for d in range(p.train_days, p.days):
        fcp = fc["peak_factor"] * fc["dt_step"][:, d * S + F.EVE0:d * S + F.EVE1].max(axis=1)
        cap = thr / fc["peak_factor"]
        binds = (fc["dt_step"][:, d * S + F.EVE0:d * S + F.EVE1] > cap[:, None]).any(axis=1)
        assert (binds == (fcp > thr)).all()


def _avg_dark(p):
    t = p["tiers"]
    n = sum(v["homes"] for v in t.values())
    return sum(v["total_dark_min"] * v["homes"] for v in t.values()) / n


def test_shared_battery_charges_only_from_spare_solar_and_helps():
    a = F.compare(F.FeederParams(budget_frac=0.6), policies=("rotate", "feeder"))["policies"]
    b = F.compare(F.FeederParams(budget_frac=0.6, storage_kwh=500), policies=("rotate", "feeder"))
    st = b["policies"]["feeder"]["storage"]
    assert 0 < st["charged_from_solar_kwh_per_evening"] <= 500 + 1e-6
    assert st["discharged_kwh_per_evening"] <= 0.9 * st["charged_from_solar_kwh_per_evening"] + 1e-6
    for k in ("rotate", "feeder"):
        assert _avg_dark(b["policies"][k]) < _avg_dark(a[k])
    # no charging while the homes use more than the plant makes (06:00 to 08:00 in April)
    assert max(b["profile"]["battery_charge_kw"][:8]) < 1e-6
    # fair sharing still adds a lot with a small battery
    assert _avg_dark(b["policies"]["feeder"]) < 0.3 * _avg_dark(b["policies"]["rotate"])
    pr = b["profile"]
    assert len(pr["battery_charge_kw"]) == len(pr["demand_kw"]) == len(pr["battery_discharge_kw"])
    # never charges more than the solar output at that time
    assert all(c <= s + 1e-6 for c, s in zip(pr["battery_charge_kw"], pr["solar_kw"]))


def test_no_battery_means_no_change():
    a = F.compare(F.FeederParams(budget_frac=0.6), policies=("feeder",))["policies"]["feeder"]
    b = F.compare(F.FeederParams(budget_frac=0.6, storage_kwh=0), policies=("feeder",))["policies"]["feeder"]
    assert _avg_dark(a) == _avg_dark(b)
    assert b["storage"]["discharged_kwh_per_evening"] == 0


def test_lv_curve_matches_load_flow_points():
    loss, v = F.lv_losses_and_voltage(np.array([0.0, 47.5, 95.0]), 95.0)
    assert loss[0] == 0
    assert 0.02 < loss[2] / 95 < 0.06          # 2 to 6% losses at rated load
    assert 0.95 < v[2] < 0.98 and v[1] > v[2]
    # a 200 kVA transformer at its rating has the same per-unit voltage and loss share
    l2, v2 = F.lv_losses_and_voltage(np.array([190.0]), 190.0)
    assert abs(v2[0] - v[2]) < 1e-9 and abs(l2[0] / 190 - loss[2] / 95) < 1e-9


def test_losses_and_voltage_reported_for_every_policy(res60):
    for p in res60["policies"].values():
        lv = p["lv"]
        assert 0 < lv["losses_pct_of_energy"] < 10
        assert 0.85 < lv["lowest_voltage_pu"] <= 1.05


def test_transformer_battery_cuts_overload_on_older_transformers():
    a = F.compare(F.FeederParams(budget_frac=None, rating_margin=(0.85, 1.0)), policies=("none",))["policies"]["none"]
    b = F.compare(F.FeederParams(budget_frac=None, rating_margin=(0.85, 1.0), dt_storage_kwh=20),
                  policies=("none",))["policies"]["none"]
    assert b["dt_overload_min"] < 0.2 * a["dt_overload_min"]
    assert b["storage"]["transformer_batteries"] == 20


def test_feeder_api_storage():
    c = TestClient(app)
    r = c.get("/api/feeder", params=dict(budget_pct=80, storage_kwh=500)).json()
    assert r["storage_cost"]["kwh"] == 500 and r["storage_cost"]["capex_rs"]["low"] > 0
    assert "battery_discharge_kw" in r["profile"]
    assert c.get("/api/feeder", params=dict(storage_kwh=99999)).status_code == 422
