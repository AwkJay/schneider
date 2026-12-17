import numpy as np
import pytest
from fastapi.testclient import TestClient

from feederflex import economics
from feederflex.api import app
from feederflex.engine import Params, Simulation
from feederflex.meters import CsvReplayMeters, SimulatedMeters
from feederflex.scenario import build


def test_economics_matches_reference():
    b = economics.bill_table()
    assert b["model"]["p"] == pytest.approx(3.97, abs=0.01)
    net = {t["tier"]: t["net"] for t in b["tiers"]}
    assert net["T1 poorest"] == pytest.approx(100, abs=2)
    assert net["T4 upper"] == pytest.approx(282, abs=2)
    assert b["model"]["capex"] == pytest.approx(4_510_000, rel=0.01)


def test_import_never_exceeds_evening_limit_when_managed():
    sim = Simulation(Params(policy="fair", evening_cap_kw=14.0, solar_source="simulated", days=2)).run_to_end()
    eve = sim.sc.eve[:sim.t]
    assert sim.imp[:sim.t][eve].max() <= 14.0 + 1e-6
    assert sim.summary()["import_over_cap_kwh"] < 1e-6


def test_fault_keeps_basic_circuit_logic_and_recovers():
    sim = Simulation(Params(policy="fair", evening_cap_kw=14.0, solar_source="simulated", days=2))
    sim.step(40)
    sim.set_fault(True)
    sim.step(30)
    assert all(m == "fallback" for m in sim.mode[40:70])
    sim.set_fault(False)
    sim.step(30)
    assert sim.mode[70] == "fair"


def test_meter_interface():
    sc = build(solar_source="simulated", days=1)
    m = SimulatedMeters(sc)
    r = m.read(10)
    assert r["demand"].shape == (sc.G,)
    f = m.forecast(0, 96)
    assert f["demand"].shape == (96, sc.G)
    with pytest.raises(Exception):
        CsvReplayMeters("/nonexistent.csv", 12)


def test_solar_label_switches():
    assert build(solar_source="simulated").solar_label == "simulated"
    # auto picks the public file only if present in data/
    assert build(solar_source="auto").solar_label in ("simulated", "public data")


def test_api_flow():
    c = TestClient(app)
    meta = c.get("/api/meta").json()
    assert meta["feeder_label"] == "Simulated feeder: 150 homes"
    s = c.post("/api/sim/start", json={"policy": "fair", "evening_cap_kw": 14.0, "solar_source": "simulated"}).json()
    assert s["step"] == 0
    s = c.post("/api/sim/step?n=90").json()
    assert s["step"] == 90 and s["solve"]["n"] >= 1
    assert s["current"]["feeder_import_kw"] <= 14.0 + 1e-6
    assert len(s["houses"]) == 150
    h = c.get("/api/household/10").json()
    assert 0 <= h["balance_kwh"] and "bill" in h
    s = c.post("/api/sim/fault", json={"active": True}).json()
    assert s["fault"] is True
    assert c.get("/api/household/9999").status_code == 404
    assert c.post("/api/sim/start", json={"policy": "bogus"}).status_code == 400


def test_default_preset_is_calibrated():
    c = TestClient(app)
    meta = c.get("/api/meta").json()
    ids = [p["id"] for p in meta["presets"]]
    assert ids == ["calibrated", "shortage", "stress"]
    assert meta["presets"][0]["label"] == "Typical rural evening (ESMI-calibrated)"
    assert meta["presets"][1]["evening_cap_kw"] == 20.0
    assert meta["presets"][2]["evening_cap_kw"] == 14.0
    assert meta["defaults"]["evening_cap_kw"] == meta["presets"][0]["evening_cap_kw"]
    s = c.post("/api/sim/start", json={}).json()
    assert s["params"]["evening_cap_kw"] == meta["presets"][0]["evening_cap_kw"]
