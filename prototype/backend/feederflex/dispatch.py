"""Dispatch policies.

none    no battery, feeder sheds in proportion to demand (the do-nothing case)
greedy  battery discharges on any deficit, no lookahead
profit  forecast LP, load value weighted by ability to pay, no guarantee
fair    forecast LP, equal value per load type, plus a daily 95 percent
        floor on basic (critical) load for every household

Value of lost load is attached to load type, never to income:
Rs120/kWh basic, Rs25/kWh flexible, grid Rs7/kWh (sim_reference/dispatch.py).
'profit' only differs from 'fair' by weighting with ability to pay and having no floor.

EV hub (optional). Every charging job must finish by its deadline (drivers leave
charged). 'profit' also sells charging on arrival at a premium, so it pays to charge
as early as possible. 'fair' gets no premium and a small push away from the
evening peak. 'none' and 'greedy' charge as soon as the vehicle is plugged in.

Wiring. 'meter_cap': every home has a smart meter whose load cap the controller can
set, so each home group can be served separately. 'hub_only': only the hub chargers
and the T3/T4 heavy-appliance spurs can be switched; any further shortfall is shed
by the feeder, the same share for every home.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pulp

from .scenario import DT, ETA, SOC_FLOOR, STEPS_PER_DAY

VOLL_CRIT, VOLL_FLEX, GRID_RS = 120.0, 25.0, 7.0
POLICIES = ("none", "greedy", "profit", "fair")
THROUGHPUT_RS = 0.10           # Rs/kWh on battery charge and discharge: stops the LP
                               # from charging and discharging in the same step
EV_PREMIUM_RS = 200.0          # profit: Rs/kWh value of charging at plug-in, falls to 0 at departure
EV_PEAK_NUDGE_RS = 0.5         # fair: small cost on EV charging 17:00-24:00 (DISCOM peak signal)
EV_SLACK_RS = 100.0            # cost per kWh of a vehicle not ready by its deadline: above
                               # flexible home load (25) but below basic load (120), so a
                               # vehicle never outranks a home's lights
PEAK_H = (17.0, 24.0)


@dataclass
class StepResult:
    sv_c: np.ndarray           # (G,) served basic kW
    sv_f: np.ndarray           # (G,) served flexible kW
    imp: float                 # feeder import kW
    ch: float                  # battery charge kW (grid side)
    di: float                  # battery discharge kW (to load)
    soc: np.ndarray            # (G,) per-group ledger kWh after the step
    ev: float = 0.0            # kW delivered to the EV hub


def pool_alloc(dem, crit, ctl, served_total):
    """hub_only wiring: give the homes `served_total` kW. Switchable flexible load
    (ctl True) is dropped first, the rest is shed as one share for every home.
    Returns (sv_c, sv_f)."""
    dc, df = dem * crit, dem * (1 - crit)
    need = dem.sum()
    if served_total >= need - 1e-9:
        return dc.copy(), df.copy()
    deficit = need - max(served_total, 0.0)
    sw = df * ctl
    cut = min(deficit, sw.sum())
    sv_f = df - (sw * (cut / sw.sum()) if sw.sum() > 0 else 0.0)
    deficit -= cut
    rest = dc.sum() + sv_f.sum()
    frac = 1.0 - deficit / rest if rest > 0 else 0.0
    frac = max(frac, 0.0)
    return dc * frac, sv_f * frac


def ev_unmanaged_now(ev_state, t) -> float:
    """kW an unmanaged hub draws at step t: chargers run as soon as a vehicle (or a
    swap pack) is plugged in, and catch up if the feeder shed them earlier.
    ev_state is a list of [job, delivered_kwh]."""
    kw = 0.0
    for j, done in ev_state:
        if j.a <= t < j.b:
            k = t - j.a
            target = min(float(j.unmanaged[:k + 1].sum() * DT), j.need)
            kw += float(np.clip((target - done) / DT, 0.0, j.p_max[k]))
    return kw


def none_step(dem, crit, solar, gridcap, soc, ev_kw=0.0) -> StepResult:
    """No battery, no control: the feeder sheds everything (hub included) by the same share."""
    supply = gridcap + solar
    need = dem.sum() + ev_kw
    frac = 1.0 if need <= supply else supply / max(need, 1e-9)
    served = need * frac
    imp = min(max(served - solar, 0.0), gridcap)
    return StepResult(dem * crit * frac, dem * (1 - crit) * frac, imp, 0.0, 0.0, soc, ev_kw * frac)


def greedy_step(dem, crit, solar, gridcap, soc, cap_g, ent, batt_kw, ev_kw=0.0) -> StepResult:
    """Greedy battery; an unmanaged hub is one more load that gets its share."""
    if ev_kw <= 0:
        return _greedy(dem, crit, solar, gridcap, soc, cap_g, ent, batt_kw)
    r = _greedy(np.append(dem, ev_kw), np.append(crit, 0.0), solar, gridcap,
                np.append(soc, 0.0), np.append(cap_g, 0.0), np.append(ent, 0.0), batt_kw)
    return StepResult(r.sv_c[:-1], r.sv_f[:-1], r.imp, r.ch, r.di, r.soc[:-1], float(r.sv_f[-1]))


def _greedy(dem, crit, solar, gridcap, soc, cap_g, ent, batt_kw) -> StepResult:
    """Port of sim_reference s1_naive for one step. Returns new soc."""
    dc, df = dem * crit, dem * (1 - crit)
    supply = gridcap + solar
    need = dem.sum()
    soc = soc.copy()
    if need <= supply:
        room = np.minimum(cap_g - soc, batt_kw * DT * ent)
        head = max(supply - need, 0.0) * DT
        add = np.minimum(room, head * ent)
        soc += add * ETA
        imp = max(need - solar, 0.0) + add.sum() / DT
        return StepResult(dc, df, imp, add.sum() / DT, 0.0, soc)
    share = supply * dem / max(need, 1e-9)
    gap = dem - share
    avail = np.maximum(soc - SOC_FLOOR * cap_g, 0) / DT * ETA
    avail = np.minimum(avail, batt_kw * ent)
    got = np.minimum(gap, avail)
    soc -= got * DT / ETA
    tot = share + got
    sv_c = np.minimum(dc, tot)
    sv_f = np.maximum(tot - sv_c, 0)
    return StepResult(sv_c, sv_f, min(max(supply - solar, 0.0), gridcap), 0.0,
                      float(got.sum()), soc)


@dataclass
class WindowPlan:
    t0: int
    sv_c: np.ndarray           # (n,G)
    sv_f: np.ndarray
    imp: np.ndarray            # (n,)
    ch: np.ndarray             # (n,) total kW
    di: np.ndarray
    soc: np.ndarray            # (n,G)
    solve_s: float
    ch_g: np.ndarray = None    # (n,G)
    di_g: np.ndarray = None    # (n,G)
    ev: np.ndarray = None      # (n,) kW to the hub
    ev_jobs: np.ndarray = None # (n, J) kW per open job, in the order passed in
    floor_slack: float = 0.0   # kWh of basic load the plan could not fit above the floor


def solve_window(mode, t0, dem, solar, gridcap, crit, kwh_hh, ent, batt_kwh,
                 batt_kw, soc0, cur_day_crit_total, served_today,
                 floor_frac=0.95, terminal_frac=0.5, slack_penalty=5000.0,
                 ev_jobs=(), ctl_flex=None, ev_premium=EV_PREMIUM_RS):
    """One LP over [t0, t0+n). dem is the forecast window (n,G).

    cur_day_crit_total (G,) is basic-load demand of the whole current calendar
    day; served_today (G,) is what was already delivered earlier today. Same
    rolling form as sim_reference _solve_window (finding 4 in RESULTS.md).

    ev_jobs: list of (EVJob, delivered_kwh) still open at t0.
    ctl_flex: (G,) bool; None means every group can be served separately
    (meter_cap). Otherwise hub_only: one shed share per step for every home.
    """
    import time

    n, G = dem.shape
    dc, df = dem * crit[None, :], dem * (1 - crit[None, :])
    cap = ent * batt_kwh
    pmax = np.maximum(ent * batt_kw, 1e-6)
    atp = kwh_hh / kwh_hh.mean()
    if mode == "profit":
        w_c, w_f = VOLL_CRIT * atp, VOLL_FLEX * atp
    else:
        w_c, w_f = np.full(G, VOLL_CRIT), np.full(G, VOLL_FLEX)

    m = pulp.LpProblem("w", pulp.LpMinimize)
    R, RG = range(n), range(G)
    sv_c = {(t, g): pulp.LpVariable(f"c{t}_{g}", 0, dc[t, g]) for t in R for g in RG}
    sv_f = {(t, g): pulp.LpVariable(f"f{t}_{g}", 0, df[t, g]) for t in R for g in RG}
    ch = {(t, g): pulp.LpVariable(f"h{t}_{g}", 0, pmax[g]) for t in R for g in RG}
    di = {(t, g): pulp.LpVariable(f"d{t}_{g}", 0, pmax[g]) for t in R for g in RG}
    so = {(t, g): pulp.LpVariable(f"s{t}_{g}", SOC_FLOOR * cap[g], max(cap[g], SOC_FLOOR * cap[g]))
          for t in R for g in RG}
    imp = pulp.LpVariable.dicts("i", R, 0)
    spl = pulp.LpVariable.dicts("p", R, 0)
    slacks = []
    tod = ((np.arange(t0, t0 + n)) * DT) % 24.0
    peak = (tod >= PEAK_H[0]) & (tod < PEAK_H[1])

    # EV hub jobs
    evv, ev_obj, ev_sl = {}, [], []
    for ji, (job, done) in enumerate(ev_jobs):
        lo, hi = max(job.a, t0), min(job.b, t0 + n)
        if hi <= lo:
            continue
        ks = range(lo - t0, hi - t0)
        for k in ks:
            evv[(k, ji)] = pulp.LpVariable(f"e{k}_{ji}", 0, float(job.p_max[t0 + k - job.a]))
        run = float(done)
        for k in ks:
            run = run + DT * evv[(k, ji)]
            cm = job.cum_max[t0 + k - job.a]
            if np.isfinite(cm):
                m += run <= float(cm)
        # what must be done inside this window so the job can still finish
        later = float(job.p_max[hi - job.a:].sum() * DT) if hi < job.b else 0.0
        req = job.need - done - later
        if req > 1e-6 and not job.open_end:
            sl = pulp.LpVariable(f"evsl{ji}", 0)
            ev_sl.append(sl)
            m += pulp.lpSum(DT * evv[(k, ji)] for k in ks) >= req - sl
        # job.need also caps what can be delivered
        m += pulp.lpSum(DT * evv[(k, ji)] for k in ks) <= max(job.need - done, 0.0)
        for k in ks:
            if mode == "profit":
                frac_left = (job.b - (t0 + k)) / max(job.b - job.a, 1)
                ev_obj.append(-DT * ev_premium * frac_left * evv[(k, ji)])
            elif peak[k]:
                ev_obj.append(DT * EV_PEAK_NUDGE_RS * evv[(k, ji)])
    ev_t = [pulp.lpSum(v for (k, _), v in evv.items() if k == t) for t in R]

    pooled = ctl_flex is not None and not np.all(ctl_flex)
    if pooled:
        frac = pulp.LpVariable.dicts("sh", R, 0, 1)
        for t in R:
            for g in RG:
                m += sv_c[(t, g)] == frac[t] * float(dc[t, g])
                if ctl_flex[g]:
                    m += sv_f[(t, g)] <= frac[t] * float(df[t, g])
                else:
                    m += sv_f[(t, g)] == frac[t] * float(df[t, g])

    for t in R:
        m += imp[t] <= gridcap[t]
        m += spl[t] <= solar[t]
        m += pulp.lpSum(ch[(t, g)] for g in RG) <= batt_kw
        m += pulp.lpSum(di[(t, g)] for g in RG) <= batt_kw
        m += imp[t] + (solar[t] - spl[t]) + pulp.lpSum(di[(t, g)] for g in RG) == \
            pulp.lpSum(sv_c[(t, g)] + sv_f[(t, g)] + ch[(t, g)] for g in RG) + ev_t[t]
        for g in RG:
            prev = so[(t - 1, g)] if t else soc0[g]
            m += so[(t, g)] == prev + DT * (ETA * ch[(t, g)] - di[(t, g)] / ETA)

    for g in RG:
        m += so[(n - 1, g)] >= terminal_frac * cap[g]
        if mode == "fair":
            day0 = t0 // STEPS_PER_DAY
            cur_end = (day0 + 1) * STEPS_PER_DAY
            if cur_end <= t0 + n:
                need = floor_frac * cur_day_crit_total[g]
                sl = pulp.LpVariable(f"slc{day0}_{g}", 0)
                slacks.append(sl)
                m += float(served_today[g]) + pulp.lpSum(
                    sv_c[(t, g)] for t in range(0, cur_end - t0)) >= need - sl
            for day in range(day0 + 1, (t0 + n) // STEPS_PER_DAY):
                a, b = day * STEPS_PER_DAY - t0, (day + 1) * STEPS_PER_DAY - t0
                if b > n:
                    continue
                need = floor_frac * dc[a:b, g].sum()
                sl = pulp.LpVariable(f"sl{day}_{g}", 0)
                slacks.append(sl)
                m += pulp.lpSum(sv_c[(t, g)] for t in range(a, b)) >= need - sl

    m += (pulp.lpSum(DT * w_c[g] * (dc[t, g] - sv_c[(t, g)]) for t in R for g in RG)
          + pulp.lpSum(DT * w_f[g] * (df[t, g] - sv_f[(t, g)]) for t in R for g in RG)
          + pulp.lpSum(DT * GRID_RS * imp[t] for t in R)
          + pulp.lpSum(DT * 0.01 * spl[t] for t in R)
          + pulp.lpSum(DT * THROUGHPUT_RS * (ch[(t, g)] + di[(t, g)]) for t in R for g in RG)
          + pulp.lpSum(ev_obj)
          + pulp.lpSum(EV_SLACK_RS * s_ for s_ in ev_sl)
          + pulp.lpSum(slack_penalty * s_ for s_ in slacks))
    k = time.perf_counter()
    m.solve(pulp.HiGHS(msg=False))
    el = time.perf_counter() - k
    if pulp.LpStatus[m.status] != "Optimal":
        return None
    A = lambda D: np.array([[D[(t, g)].value() or 0.0 for g in RG] for t in R])
    chg, dig = A(ch), A(di)
    ev_j = np.zeros((n, len(ev_jobs)))
    for (k, ji), v in evv.items():
        ev_j[k, ji] = v.value() or 0.0
    ev_kw = ev_j.sum(axis=1)
    return WindowPlan(
        t0=t0, sv_c=A(sv_c), sv_f=A(sv_f),
        imp=np.array([imp[t].value() or 0.0 for t in R]),
        ch=chg.sum(axis=1), di=dig.sum(axis=1), soc=A(so), solve_s=el,
        ch_g=chg, di_g=dig, ev=ev_kw, ev_jobs=ev_j,
        floor_slack=float(sum((s_.value() or 0.0) for s_ in slacks)))
