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

    def stub(L, b, cap, state, rng, response, dark_frac):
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
    assert fed["dt_overload_min"] < 0.25 * none["dt_overload_min"]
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
    beta, err = FC.fit_weather(f)
    f.temp[f.p.train_days:] += 10          # changing test days must not change the fit
    assert FC.fit_weather(f) == (beta, err)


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
