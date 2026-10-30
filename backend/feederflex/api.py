"""FastAPI app: JSON API plus the built frontend as static files."""
from __future__ import annotations

import os
import threading
from typing import Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import compare as C
from . import economics, views
from .dispatch import POLICIES
from .engine import Params, Simulation
from .scenario import TIER_NAMES, find_solar_csv

app = FastAPI(title="Feeder Flex", version="0.1.0")
_lock = threading.RLock()
_sim: Simulation | None = None


class StartBody(BaseModel):
    policy: str = "fair"
    evening_cap_kw: float = 14.0
    battery_kwh: float = 20.0
    solar_kwp: float = 60.0
    days: int = 7
    battery_kw: Optional[float] = None
    solar_source: str = "simulated"


class FaultBody(BaseModel):
    active: bool = True


def _params(b: StartBody) -> Params:
    if b.policy not in POLICIES:
        raise HTTPException(400, f"policy must be one of {POLICIES}")
    if not (1 <= b.days <= 14):
        raise HTTPException(400, "days must be 1..14")
    if not (0 <= b.battery_kwh <= 500) or not (0 < b.evening_cap_kw <= 200) or not (0 <= b.solar_kwp <= 500):
        raise HTTPException(400, "parameter out of range")
    if b.solar_source not in ("auto", "simulated", "public"):
        raise HTTPException(400, "solar_source must be auto, simulated or public")
    return Params(policy=b.policy, evening_cap_kw=b.evening_cap_kw, battery_kwh=b.battery_kwh,
                  solar_kwp=b.solar_kwp, days=b.days, battery_kw=b.battery_kw,
                  solar_source=b.solar_source)


def _get() -> Simulation:
    global _sim
    with _lock:
        if _sim is None:
            _sim = Simulation(Params())
        return _sim


@app.get("/api/meta")
def meta():
    sim = _get()
    csv = find_solar_csv()
    return dict(
        feeder_label="Simulated feeder: 150 homes",
        n_households=150,
        tiers=TIER_NAMES,
        tier_hh={t: sim.sc.tier_hh(t) for t in TIER_NAMES},
        house_tier=[sim.sc.groups[g]["tier"] for g in views.house_map(sim)],
        meter_source=sim.meters.kind,
        solar=dict(label=sim.sc.solar_label, detail=sim.sc.solar_detail, public_file_present=bool(csv),
                   source_url="https://re.jrc.ec.europa.eu/pvg_tools/en/" if csv else None),
        policies=list(POLICIES),
        defaults=Params().__dict__,
        dark_minutes_note=("Dark minutes = unmet basic-load energy divided by the tier's mean basic evening "
                           "draw. The Phase 1 reference script divides by an extra factor of 4, so its "
                           "figures are 4x smaller. Both are returned (dark_min and dark_min_ref)."),
    )


@app.post("/api/sim/start")
def sim_start(body: StartBody = StartBody()):
    global _sim
    p = _params(body)
    with _lock:
        _sim = Simulation(p)
        return views.state(_sim)


@app.get("/api/sim/state")
def sim_state():
    with _lock:
        return views.state(_get())


@app.post("/api/sim/step")
def sim_step(n: int = Query(1, ge=1, le=700)):
    with _lock:
        s = _get()
        s.step(n)
        return views.state(s)


@app.post("/api/sim/fault")
def sim_fault(body: FaultBody = FaultBody()):
    with _lock:
        s = _get()
        s.set_fault(body.active)
        return views.state(s)


@app.get("/api/household/{hid}")
def household(hid: int):
    with _lock:
        s = _get()
        if not (0 <= hid < 150):
            raise HTTPException(404, "household id must be 0..149")
        return views.household(s, hid)


@app.get("/api/economics")
def econ(solar_kwp: float = 60.0, battery_kwh: float = 20.0, case: str = "cfa"):
    if case not in ("none", "cfa", "grant60"):
        raise HTTPException(400, "case must be none, cfa or grant60")
    return economics.bill_table(solar_kwp, battery_kwh, case)


def _base(evening_cap_kw, battery_kwh, solar_kwp, days, solar_source) -> Params:
    return Params(evening_cap_kw=evening_cap_kw, battery_kwh=battery_kwh, solar_kwp=solar_kwp,
                  days=days, solar_source=solar_source)


@app.get("/api/compare")
def compare(evening_cap_kw: float = 14.0, battery_kwh: float = 20.0, solar_kwp: float = 60.0,
            days: int = 7, solar_source: str = "simulated"):
    return C.compare(_base(evening_cap_kw, battery_kwh, solar_kwp, days, solar_source))


@app.get("/api/capsweep")
def capsweep(battery_kwh: float = 20.0, solar_kwp: float = 60.0, days: int = 7,
             solar_source: str = "simulated", compute: bool = False):
    base = _base(14.0, battery_kwh, solar_kwp, days, solar_source)
    hit = C.cached_sweep(base)
    if hit:
        return hit
    if not compute:
        raise HTTPException(404, "no cached sweep for these settings; call with compute=true (takes about a minute)")
    res = C.cap_sweep(base)
    C.store_sweep(base, res)
    return res


@app.on_event("startup")
def warm():
    def _w():
        try:
            C.compare(Params())
        except Exception:
            pass
    threading.Thread(target=_w, daemon=True).start()


DIST = os.environ.get("FEEDERFLEX_DIST", os.path.join(os.path.dirname(__file__), "..", "..", "frontend", "dist"))
if os.path.isdir(DIST):
    app.mount("/assets", StaticFiles(directory=os.path.join(DIST, "assets")), name="assets")

    @app.get("/{path:path}")
    def spa(path: str):
        f = os.path.join(DIST, path)
        if path and os.path.isfile(f) and ".." not in path:
            return FileResponse(f)
        return FileResponse(os.path.join(DIST, "index.html"))
