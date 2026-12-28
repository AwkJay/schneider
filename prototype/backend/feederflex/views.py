"""Turns a running Simulation into JSON-friendly dicts for the API."""
from __future__ import annotations

import numpy as np

from . import economics
from .engine import FLOOR_PCT, Simulation, clock
from .scenario import STEPS_PER_DAY, TIER_NAMES, WIRING_LABEL

BAND = 0.08     # assumed forecast error band shown to the DISCOM (illustrative)


def _nn(a):
    """numpy array to list with NaN -> None."""
    return [None if (x is None or (isinstance(x, float) and np.isnan(x))) else round(float(x), 3)
            for x in a]


def house_map(sim: Simulation) -> list[int]:
    out = []
    for gi, g in enumerate(sim.sc.groups):
        out += [gi] * g["n_hh"]
    return out


def series_today(sim: Simulation, day: int) -> dict:
    sc, t = sim.sc, sim.t
    a, b = day * STEPS_PER_DAY, min((day + 1) * STEPS_PER_DAY, sc.T)
    sl = slice(a, b)
    done = np.arange(a, b) < t
    imp = np.where(done, sim.imp[sl], np.nan)
    batt = np.where(done, sim.batt[sl], np.nan)
    soc = np.where(done, sim.soc_hist[sl], np.nan)
    fc = sim.fcast_load[sl]
    lo, hi = fc * (1 - BAND), fc * (1 + BAND)
    # forecast only meaningful for not-yet-played steps
    fut = ~done
    fc_f = np.where(fut, fc, np.nan)
    return dict(
        day=day,
        hour=[round(i * 0.25, 2) for i in range(b - a)],
        demand=_nn(sc.dem[sl].sum(axis=1)),
        cap=_nn(sc.gridcap[sl]),
        solar=_nn(sc.solar[sl]),
        feeder_import=_nn(imp),
        battery_kw=_nn(batt),
        soc_kwh=_nn(soc),
        forecast=_nn(fc_f),
        forecast_lo=_nn(np.where(fut, lo, np.nan)),
        forecast_hi=_nn(np.where(fut, hi, np.nan)),
        plan_import=_nn(np.where(fut, sim.plan_imp[sl], np.nan)),
        ev_kw=_nn(np.where(done, sim.ev[sl], np.nan)) if sc.ev is not None else [None] * (b - a),
        ev_unmanaged_kw=_nn(sc.ev_unmanaged()[sl]) if sc.ev is not None else [None] * (b - a),
        solar_used=_nn(np.where(done, sim.solar_used[sl], np.nan)),
    )


def per_day(sim: Simulation) -> list[dict]:
    from . import metrics
    out = []
    full_days = sim.t // STEPS_PER_DAY
    for d in range(full_days):
        m = metrics.dark_minutes_day(sim.sc, sim.sv_c, d, sim.t)
        out.append(dict(day=d + 1, dark_min=m))
    return out


def house_status(sim: Simulation) -> list[int]:
    """0 ok, 1 flexible delayed now, 2 basic reduced now, 3 controller fault."""
    if sim.t == 0:
        return [0] * 150
    t = sim.t - 1
    sc = sim.sc
    code = []
    for gi in house_map(sim):
        c = 0
        if sc.df[t, gi] > 1e-6 and sc.df[t, gi] - sim.sv_f[t, gi] > 0.05 * sc.df[t, gi]:
            c = 1
        if sc.dc[t, gi] > 1e-6 and sc.dc[t, gi] - sim.sv_c[t, gi] > 0.005 * sc.dc[t, gi]:
            c = 2
        if sim.fault and c == 0:
            c = 3
        code.append(c)
    return code


def state(sim: Simulation, include_log: int = 60) -> dict:
    sc = sim.sc
    t = sim.t
    day = max(min(t, sc.T) - 1, 0) // STEPS_PER_DAY
    last = max(t - 1, 0)
    summ = sim.summary()
    cur = None
    if t > 0:
        cur = dict(
            feeder_load_kw=float(sc.dem[last].sum()),
            feeder_import_kw=float(sim.imp[last]),
            cap_kw=float(sc.gridcap[last]),
            solar_kw=float(sc.solar[last]),
            battery_kw=float(sim.batt[last]),
            soc_kwh=float(sim.soc_hist[last]),
            ev_kw=float(sim.ev[last]),
            mode=sim.mode[last],
        )
    return dict(
        params=sim.p.__dict__,
        step=t, total_steps=sc.T, done=sim.done,
        clock=clock(min(t, sc.T - 1)), day=day + 1,
        fault=sim.fault, fault_steps=sim.fault_steps,
        current=cur,
        battery=dict(kwh=sc.battery_kwh, kw=sc.battery_kw,
                     soc_pct=(100 * sim.soc_hist[last] / sc.battery_kwh) if (t and sc.battery_kwh) else 50.0),
        solar=dict(label=sc.solar_label, detail=sc.solar_detail, kwp=sc.solar_kwp),
        wiring=dict(id=sc.wiring, label=WIRING_LABEL[sc.wiring]),
        ev_hub=(dict(vehicles=sc.ev.n_vehicles, kwh_each=sc.ev.kwh_each, charger_kw=sc.ev.charger_kw,
                     swap_kwh_day=sc.ev.swap_kwh_day) if sc.ev is not None else None),
        solve=dict(last_ms=sim.last_solve_ms, mean_ms=summ["solve_ms_mean"],
                   max_ms=summ["solve_ms_max"], n=summ["n_solves"]),
        metrics=summ,
        series=series_today(sim, day),
        per_day=per_day(sim),
        log=list(sim.log)[-include_log:][::-1],
        houses=house_status(sim),
    )


def _live_notes(sim: Simulation, gi: int) -> list[dict]:
    """A delay that is still running, so the home sees it now and not only when it ends."""
    run = sim.run_flex_g[gi]
    if run <= 0 or sim.t == 0:
        return []
    app = {"T1 poorest": "pump", "T2 low": "pump", "T3 middle": "geyser", "T4 upper": "AC"}[sim.sc.groups[gi]["tier"]]
    return [dict(t=sim.t - 1, clock=clock(sim.t - 1), kind="delaying",
                 params=dict(appliance=app, minutes=run * 15),
                 text=f"Your {app} is being delayed right now ({run * 15} minutes so far).")]


def household(sim: Simulation, hid: int) -> dict:
    sc = sim.sc
    gi = house_map(sim)[hid]
    g = sc.groups[gi]
    t = sim.t
    day = max(min(t, sc.T) - 1, 0) // STEPS_PER_DAY
    a = day * STEPS_PER_DAY
    want = float(sc.dc[a:t, gi].sum() / g["n_hh"]) if t > a else 0.0
    got = float(sim.sv_c[a:t, gi].sum() / g["n_hh"]) if t > a else 0.0
    # per-day basic load fraction so far today, not rounded: 94.6 is below the promise
    basic_pct = 100.0 * got / want if want > 0 else 100.0
    full_day_want = float(sc.dc[a:a + STEPS_PER_DAY, gi].sum() / g["n_hh"]) * 0.25
    bal = float(sim.soc_g[max(t - 1, 0), gi] / g["n_hh"]) if t else float(sim.ctrl.cap_g[gi] * 0.5 / g["n_hh"])
    cap_hh = float(sim.ctrl.cap_g[gi] / g["n_hh"])
    mdl = economics.model(sc.solar_kwp, sc.battery_kwh, case="cfa")
    bill = economics.tier_bill(g["tier"], mdl)
    mdl_none = economics.model(sc.solar_kwp, sc.battery_kwh, case="none")
    bill_none = economics.tier_bill(g["tier"], mdl_none)
    status = house_status(sim)[hid]
    # the power limit the smart meter enforces for this home right now (kW per home)
    cap_now = None
    if t > 0 and sim.mode[t - 1] in ("profit", "fair"):
        served = float((sim.sv_c[t - 1, gi] + sim.sv_f[t - 1, gi]) / g["n_hh"])
        want = float(sc.dem[t - 1, gi] / g["n_hh"])
        if served < want - 1e-6:
            cap_now = round(served, 2)
    if sc.ev is not None:
        hub = economics.hub_model(sc.ev.n_vehicles, sc.ev.kwh_each, sc.ev.swap_kwh_day, sc.battery_kwh)
        bill_out = dict(mode="hub", units=bill["units"], fee=0.0, solar_credit=0.0, net=0.0,
                        net_no_grant=0.0, fixed=0.0, per_unit=0.0, case="EV hub",
                        hub_fee_rs_per_kwh=hub["fee_rs_per_kwh"], hub_covered_pct=round(hub["covered_pct"]),
                        gap_month_per_feeder=round(hub["gap_month"]))
    else:
        bill_out = dict(mode="coop", units=bill["units"], fee=round(bill["fee"], 1),
                        solar_credit=round(bill["solar_credit"], 1), net=round(bill["net"], 1),
                        net_no_grant=round(bill_none["net"], 1), fixed=economics.FIXED_FEE,
                        per_unit=round(mdl["p"], 2), case="PM Surya Ghar CFA")
    return dict(
        id=hid, tier=g["tier"], group=gi,
        balance_kwh=round(bal, 3), balance_cap_kwh=round(cap_hh, 3),
        basic_load_pct_today=float(np.floor(basic_pct * 10) / 10),
        guarantee_pct=FLOOR_PCT,
        guarantee_met=bool(basic_pct >= FLOOR_PCT - 1e-6),
        wiring=sc.wiring,
        status=status,
        fault=sim.fault,
        appliance={"T1 poorest": "pump", "T2 low": "pump", "T3 middle": "geyser", "T4 upper": "AC"}[g["tier"]],
        flex_delayed_now=status == 1,
        bill=bill_out,
        power_limit_kw_now=cap_now,
        notifications=(_live_notes(sim, gi) + list(sim.notes[gi]))[:12],
        clock=clock(min(t, sc.T - 1)),
    )
