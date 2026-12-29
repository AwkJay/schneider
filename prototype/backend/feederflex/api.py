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
from . import economics, feeder as FD, views
from .dispatch import POLICIES
from .engine import PRESETS, SHORTAGE_CAP_KW, START_PRESET, Params, Simulation
from .scenario import TIER_NAMES, WIRING_LABEL, WIRINGS, find_solar_csv

app = FastAPI(title="Feeder Flex", version="0.1.0")
_lock = threading.RLock()
_sim: Simulation | None = None


class StartBody(BaseModel):
    policy: str = "fair"
    evening_cap_kw: float = SHORTAGE_CAP_KW
    battery_kwh: float = 20.0
    solar_kwp: float = 60.0
    days: int = 7
    battery_kw: Optional[float] = None
    solar_source: str = "simulated"
    wiring: str = "meter_cap"
    ev_vehicles: int = 0
    ev_kwh_each: float = 6.0
    ev_charger_kw: float = 1.2
    swap_kwh_day: float = 0.0
    forecast_noise: float = 0.0


def _check_extra(wiring, ev_vehicles, ev_kwh_each, ev_charger_kw, swap_kwh_day, forecast_noise):
    if wiring not in WIRINGS:
        raise HTTPException(400, f"wiring must be one of {WIRINGS}")
    if not (0 <= ev_vehicles <= 60) or not (0.5 <= ev_kwh_each <= 20) or not (0.3 <= ev_charger_kw <= 7.5):
        raise HTTPException(400, "EV hub parameter out of range")
    if not (0 <= swap_kwh_day <= 200) or not (0 <= forecast_noise <= 0.3):
        raise HTTPException(400, "parameter out of range")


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
    _check_extra(b.wiring, b.ev_vehicles, b.ev_kwh_each, b.ev_charger_kw, b.swap_kwh_day, b.forecast_noise)
    return Params(policy=b.policy, evening_cap_kw=b.evening_cap_kw, battery_kwh=b.battery_kwh,
                  solar_kwp=b.solar_kwp, days=b.days, battery_kw=b.battery_kw,
                  solar_source=b.solar_source, wiring=b.wiring, ev_vehicles=b.ev_vehicles,
                  ev_kwh_each=b.ev_kwh_each, ev_charger_kw=b.ev_charger_kw,
                  swap_kwh_day=b.swap_kwh_day, forecast_noise=b.forecast_noise)


def _start_params() -> Params:
    pre = next(p for p in PRESETS if p["id"] == START_PRESET)
    return Params(**pre["params"])


def _get() -> Simulation:
    global _sim
    with _lock:
        if _sim is None:
            _sim = Simulation(_start_params())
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
        presets=PRESETS,
        start_preset=START_PRESET,
        wiring_options=[dict(id=w, label=WIRING_LABEL[w]) for w in WIRINGS],
        dark_minutes_note=("Dark minutes = unmet basic-load energy divided by the tier's mean basic evening "
                           "draw per household."),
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


def _base(evening_cap_kw, battery_kwh, solar_kwp, days, solar_source, wiring="meter_cap", ev_vehicles=0,
          ev_kwh_each=6.0, ev_charger_kw=1.2, swap_kwh_day=0.0, forecast_noise=0.0) -> Params:
    if solar_source not in ("auto", "simulated", "public"):
        raise HTTPException(400, "solar_source must be auto, simulated or public")
    _check_extra(wiring, ev_vehicles, ev_kwh_each, ev_charger_kw, swap_kwh_day, forecast_noise)
    return Params(evening_cap_kw=evening_cap_kw, battery_kwh=battery_kwh, solar_kwp=solar_kwp,
                  days=days, solar_source=solar_source, wiring=wiring, ev_vehicles=ev_vehicles,
                  ev_kwh_each=ev_kwh_each, ev_charger_kw=ev_charger_kw, swap_kwh_day=swap_kwh_day,
                  forecast_noise=forecast_noise)


@app.get("/api/compare")
def compare(evening_cap_kw: float = SHORTAGE_CAP_KW, battery_kwh: float = 20.0, solar_kwp: float = 60.0,
            days: int = 7, solar_source: str = "simulated", wiring: str = "meter_cap", ev_vehicles: int = 0,
            ev_kwh_each: float = 6.0, ev_charger_kw: float = 1.2, swap_kwh_day: float = 0.0,
            forecast_noise: float = 0.0):
    return C.compare(_base(evening_cap_kw, battery_kwh, solar_kwp, days, solar_source, wiring, ev_vehicles,
                           ev_kwh_each, ev_charger_kw, swap_kwh_day, forecast_noise))


@app.get("/api/economics/hub")
def econ_hub(ev_vehicles: int = 15, ev_kwh_each: float = 6.0, swap_kwh_day: float = 20.0,
             battery_kwh: float = 0.0, fee_rs_per_kwh: float = 3.0, existing_hub: bool = True):
    return economics.hub_model(ev_vehicles, ev_kwh_each, swap_kwh_day, battery_kwh,
                               fee_rs_per_kwh=fee_rs_per_kwh, existing_hub=existing_hub)


@app.get("/api/capsweep")
def capsweep(battery_kwh: float = 20.0, solar_kwp: float = 60.0, days: int = 7,
             solar_source: str = "simulated", compute: bool = False, wiring: str = "meter_cap",
             ev_vehicles: int = 0, ev_kwh_each: float = 6.0, ev_charger_kw: float = 1.2,
             swap_kwh_day: float = 0.0, forecast_noise: float = 0.0):
    base = _base(14.0, battery_kwh, solar_kwp, days, solar_source, wiring, ev_vehicles, ev_kwh_each,
                 ev_charger_kw, swap_kwh_day, forecast_noise)
    hit = C.cached_sweep(base)
    if hit:
        return hit
    if not compute:
        raise HTTPException(404, "no cached sweep for these settings; call with compute=true (takes about a minute)")
    res = C.cap_sweep(base)
    C.store_sweep(base, res)
    return res


_FEEDER_CACHE: dict = {}
_FEEDER_LOCK = threading.Lock()


@app.get("/api/feeder")
def feeder(budget_pct: Optional[int] = Query(None), seed: int = Query(7, ge=0, le=999),
           response: float = Query(0.8, ge=0.0, le=1.0), reconnect_min: float = Query(2.0, ge=0.0, le=15.0),
           cut_minutes: int = Query(60, ge=15, le=240), lifeline_w: int = Query(300, ge=100, le=1000),
           coverage_pct: int = Query(100, ge=50, le=100), solar_pct: int = Query(100, ge=0, le=300),
           solar_month: str = Query("apr"), shift_pct: int = Query(0, ge=0, le=50),
           release: str = Query("staged"), enrol_pct: int = Query(100, ge=10, le=100),
           ratings: str = Query("typical"), storage_kwh: int = Query(0, ge=0, le=4000),
           dt_storage_kwh: int = Query(0, ge=0, le=200), dt_storage_n: int = Query(0, ge=0, le=20)):
    """Feeder layer: 20 transformers, rotating cuts vs meter limits, and the overload warning.
    budget_pct: evening feeder budget as % of the typical feeder peak, 40 to 100; 0 or missing = no shortage.
    enrol_pct: with no shortage, the share of homes on the opt-in contract (only they get limits)."""
    if budget_pct and not 40 <= budget_pct <= 100:
        raise HTTPException(422, "budget_pct must be 40 to 100, or 0 for no shortage")
    if cut_minutes % 15:
        raise HTTPException(422, "cut_minutes must be a multiple of 15")
    starts = {"apr": "2020-04-15", "jun": "2020-06-01"}
    if solar_month not in starts:
        raise HTTPException(422, "solar_month must be apr or jun")
    if release not in ("staged", "instant"):
        raise HTTPException(422, "release must be staged or instant")
    margins = {"typical": (1.0, 1.2), "older": (0.85, 1.0)}
    if ratings not in margins:
        raise HTTPException(422, "ratings must be typical or older")
    frac = None if not budget_pct else budget_pct / 100
    key = (frac, seed, float(response), float(reconnect_min), cut_minutes, lifeline_w, coverage_pct, solar_pct,
           solar_month, shift_pct, release, enrol_pct, ratings, storage_kwh, dt_storage_kwh, dt_storage_n)
    with _FEEDER_LOCK:
        hit = _FEEDER_CACHE.get(key)
    if hit is None:
        hit = FD.compare(FD.FeederParams(budget_frac=frac, seed=seed, response=response,
                                         reconnect_min=reconnect_min, cut_minutes=cut_minutes,
                                         lifeline_kw=lifeline_w / 1000, coverage=coverage_pct / 100,
                                         solar_frac=solar_pct / 100, solar_start=starts[solar_month],
                                         shift_frac=shift_pct / 100, release=release, enrol_frac=enrol_pct / 100,
                                         rating_margin=margins[ratings], storage_kwh=float(storage_kwh),
                                         dt_storage_kwh=float(dt_storage_kwh), dt_storage_n=dt_storage_n))
        hit["value"] = economics.feeder_value(n_dt=len(hit["transformers"]), homes=hit["homes"])
        hit["storage_cost"] = economics.storage_cost(storage_kwh, homes=hit["homes"])
        n_b = dt_storage_n or len(hit["transformers"])
        hit["dt_storage_cost"] = (economics.storage_cost(dt_storage_kwh * n_b, homes=hit["homes"],
                                                         capex_rs_per_kwh=(15_000, 15_000)) if dt_storage_kwh else dict(kwh=0))
        with _FEEDER_LOCK:
            if len(_FEEDER_CACHE) > 64:
                _FEEDER_CACHE.clear()
            _FEEDER_CACHE[key] = hit
    return hit


@app.on_event("startup")
def warm():
    def _w():
        try:
            for b, e in ((0, 0), (60, 0), (80, 0), (60, 500)):
                feeder(b, 7, 0.8, 2.0, 60, 300, 100, 100, "apr", 0, "staged", 100, "typical", e, 0, 0)
            C.compare(_start_params())
        except Exception as e:                  # warm-up only fills the cache; say why it failed
            print(f"FeederFlex warm-up failed: {e!r}")
    threading.Thread(target=_w, daemon=True).start()


DIST = os.environ.get("FEEDERFLEX_DIST", os.path.join(os.path.dirname(__file__), "..", "..", "frontend", "dist"))
if os.path.isdir(DIST):
    app.mount("/assets", StaticFiles(directory=os.path.join(DIST, "assets")), name="assets")

    _WIN_DEVICES = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(10)), *(f"LPT{i}" for i in range(10))}

    @app.get("/{path:path}")
    def spa(path: str):
        if path == "api" or path.startswith("api/"):
            raise HTTPException(404, "unknown API path")
        # check the text before touching the filesystem: on Windows a path like \\host\share would
        # make the server open a network share (and send the user's login to it)
        parts = path.split("/")
        if ("\\" in path or ":" in path or path.startswith("/") or "\x00" in path
                or any(x in ("..", ".") for x in parts)
                or any(x.split(".")[0].upper() in _WIN_DEVICES for x in parts)):
            return FileResponse(os.path.join(DIST, "index.html"))
        root = os.path.realpath(DIST)
        try:
            f = os.path.realpath(os.path.join(root, path))
            inside = os.path.commonpath([root, f]) == root
        except ValueError:                      # another drive or a device name on Windows
            inside = False
        if path and inside and os.path.isfile(f):
            return FileResponse(f)
        return FileResponse(os.path.join(DIST, "index.html"))
