"""Dispatch policies.

none    no battery, feeder sheds in proportion to demand (the do-nothing case)
greedy  battery discharges on any deficit, no lookahead
profit  forecast LP, load value weighted by ability to pay, no guarantee
fair    forecast LP, equal value per load type, plus a daily 95 percent
        floor on basic (critical) load for every household

Value of lost load is attached to load type, never to income:
Rs120/kWh basic, Rs25/kWh flexible, grid Rs7/kWh (sim_reference/dispatch.py).
'profit' only differs from 'fair' by weighting with ability to pay and having no floor.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pulp

from .scenario import DT, ETA, SOC_FLOOR, STEPS_PER_DAY

VOLL_CRIT, VOLL_FLEX, GRID_RS = 120.0, 25.0, 7.0
POLICIES = ("none", "greedy", "profit", "fair")


@dataclass
class StepResult:
    sv_c: np.ndarray           # (G,) served basic kW
    sv_f: np.ndarray           # (G,) served flexible kW
    imp: float                 # feeder import kW
    ch: float                  # battery charge kW (grid side)
    di: float                  # battery discharge kW (to load)
    soc: np.ndarray            # (G,) per-group ledger kWh after the step


def none_step(dem, crit, solar, gridcap, soc) -> StepResult:
    supply = gridcap + solar
    need = dem.sum()
    frac = 1.0 if need <= supply else supply / max(need, 1e-9)
    served = need * frac
    imp = min(max(served - solar, 0.0), gridcap)
    return StepResult(dem * crit * frac, dem * (1 - crit) * frac, imp, 0.0, 0.0, soc)


def greedy_step(dem, crit, solar, gridcap, soc, cap_g, ent, batt_kw) -> StepResult:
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


def solve_window(mode, t0, dem, solar, gridcap, crit, kwh_hh, ent, batt_kwh,
                 batt_kw, soc0, cur_day_crit_total, served_today,
                 floor_frac=0.95, terminal_frac=0.5, slack_penalty=5000.0):
    """One LP over [t0, t0+n). dem is the forecast window (n,G).

    cur_day_crit_total (G,) is basic-load demand of the whole current calendar
    day; served_today (G,) is what was already delivered earlier today. Same
    rolling form as sim_reference _solve_window (finding 4 in RESULTS.md).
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

    for t in R:
        m += imp[t] <= gridcap[t]
        m += spl[t] <= solar[t]
        m += pulp.lpSum(ch[(t, g)] for g in RG) <= batt_kw
        m += pulp.lpSum(di[(t, g)] for g in RG) <= batt_kw
        m += imp[t] + (solar[t] - spl[t]) + pulp.lpSum(di[(t, g)] for g in RG) == \
            pulp.lpSum(sv_c[(t, g)] + sv_f[(t, g)] + ch[(t, g)] for g in RG)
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
          + pulp.lpSum(slack_penalty * s_ for s_ in slacks))
    k = time.perf_counter()
    m.solve(pulp.HiGHS(msg=False))
    el = time.perf_counter() - k
    if pulp.LpStatus[m.status] != "Optimal":
        return None
    A = lambda D: np.array([[D[(t, g)].value() for g in RG] for t in R])
    return WindowPlan(
        t0=t0, sv_c=A(sv_c), sv_f=A(sv_f),
        imp=np.array([imp[t].value() for t in R]),
        ch=A(ch).sum(axis=1), di=A(di).sum(axis=1), soc=A(so), solve_s=el)
