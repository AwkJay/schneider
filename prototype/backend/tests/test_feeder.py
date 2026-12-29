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
        assert fed[t]["dark_min"] < 0.5 * rot[t]["dark_min"], t
        assert fed[t]["total_dark_min"] < 0.5 * rot[t]["total_dark_min"], t


def test_rotating_cuts_spread_darkness_evenly(res60):
    d = [res60["policies"]["rotate"]["tiers"][t]["total_dark_min"] for t in T]
    assert max(d) - min(d) < 2


def test_feeder_layer_narrows_the_gap_between_areas(res45):
    per, fed = res45["policies"]["per_dt"]["areas"], res45["policies"]["feeder"]["areas"]
    gap = lambda a: a["poorer area"]["total_dark_min"] - a["richer area"]["total_dark_min"]
    assert gap(fed) < 0.5 * gap(per)
    assert fed["poorer area"]["total_dark_min"] < per["poorer area"]["total_dark_min"]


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
    assert fed["dt_overload_min"] < 0.5 * none["dt_overload_min"]
    assert max(fed["tiers"][t]["total_dark_min"] for t in T) < 1.0


def test_floor_scaled_when_budget_below_basic():
    L = np.array([1.0, 1.0, 1.0]); floor = np.array([0.5, 0.5, 0.5])
    cap = F.cap_for_budget(L, floor, 0.9)
    assert np.allclose(cap, 0.3, atol=1e-3)
    assert F.cap_for_budget(L, floor, 5.0) is None


def test_meter_step_trip_and_comply():
    rng = np.random.default_rng(0)
    L = np.array([2.0, 0.3]); b = np.array([0.4, 0.2]); cap = np.array([1.0, 1.0]); comp = np.zeros(2, bool)
    served, trip = F.meter_step(L, b, cap, comp, rng, 1.0, 1 / 3)
    assert trip.tolist() == [True, False]
    assert served[1] == pytest.approx(0.3)
    assert comp[0]                       # complies from now on
    served, trip = F.meter_step(L, b, cap, comp, rng, 1.0, 1 / 3)
    assert not trip.any() and served[0] == pytest.approx(1.0)


def test_warning_fitted_only_on_training_days():
    f = F.build_feeder(F.FeederParams())
    beta, err = FC.fit_weather(f)
    f.temp[f.p.train_days:] += 10          # changing test days must not change the fit
    assert FC.fit_weather(f) == (beta, err)


def test_warning_beats_simple_rules(res60):
    w = res60["warning"]
    assert w["model"]["recall"] > w["yesterday"]["recall"]
    assert w["model"]["precision"] > w["yesterday"]["precision"]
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
    assert c.get("/api/feeder?cut_minutes=50").status_code == 422
