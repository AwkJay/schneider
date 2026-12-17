"""Four-rung ablation: does fairness have to be designed, or does optimisation give it?

S0  no battery, uncontrolled proportional shedding      (the do-nothing baseline)
S1  battery, naive greedy dispatch, pro-rata entitlement
S2  battery, forecast-aware LP,     pro-rata entitlement
S3  battery, forecast-aware LP,     CROSS-SUBSIDY entitlement
"""
import numpy as np, pulp, scenario as S
from scenario import DT, ETA, SOC_FLOOR

# Rs/kWh, attached to LOAD TYPE never to income.
# VOLL_CRIT 120 ~ Delhi household willingness-to-pay study (~Rs125/kWh).
# VOLL_FLEX was 8.0, which sat almost on top of GRID_RS=7 and made the solver nearly
# indifferent to shedding flexible load — that inflated ENS and produced a spurious
# "storage makes ENS worse than no storage" result. 25 is above grid cost by a real
# margin while staying well below critical. Verified: results are stable for 20-40.
VOLL_CRIT, VOLL_FLEX, GRID_RS = 120.0, 25.0, 7.0


def _metrics(sc, served_crit, served_flex):
    """served_* : (T,G) kW actually delivered."""
    dem, crit = sc["dem"], sc["crit"]
    dc, df = dem * crit[None, :], dem * (1 - crit[None, :])
    out, per_tier = {}, {}
    for i, g in enumerate(sc["groups"]):
        t = g["tier"]
        d = per_tier.setdefault(t, dict(n_hh=0, cd=0., cs=0., fd=0., fs=0., ev=[]))
        d["n_hh"] += g["n_hh"]
        d["cd"] += dc[:, i].sum() * DT; d["cs"] += served_crit[:, i].sum() * DT
        d["fd"] += df[:, i].sum() * DT; d["fs"] += served_flex[:, i].sum() * DT
        # outage events: run-length encode steps where <50% of critical load is met
        mask = served_crit[:, i] < 0.5 * dc[:, i] - 1e-9
        d["ev"].append(mask)
    rows = []
    for t, d in per_tier.items():
        m = np.any(np.array(d["ev"]), axis=0)
        edges = np.diff(np.concatenate(([0], m.astype(int), [0])))
        n_ev = int((edges == 1).sum())
        rows.append(dict(tier=t, n_hh=d["n_hh"],
                         crit_served=100 * d["cs"] / d["cd"],
                         crit_ens=d["cd"] - d["cs"],
                         tot_ens=(d["cd"] + d["fd"]) - (d["cs"] + d["fs"]),
                         saifi=n_ev, saidi_min=float(m.sum()) * DT * 60))
    out["tiers"] = rows
    out["served_c"], out["served_f"] = served_crit, served_flex
    out["ens"] = sum(r["tot_ens"] for r in rows)
    out["crit_ens"] = sum(r["crit_ens"] for r in rows)
    worst = min(r["crit_served"] for r in rows); best = max(r["crit_served"] for r in rows)
    out["equity_gap"] = best - worst
    out["worst_tier_crit"] = worst
    return out


def s0_uncontrolled(sc):
    """No battery. Supply shortfall sheds proportionally to demand — dumb feeder."""
    dem, crit = sc["dem"], sc["crit"]
    dc, df = dem * crit[None, :], dem * (1 - crit[None, :])
    sc_, sf_ = np.zeros_like(dc), np.zeros_like(df)
    for t in range(dem.shape[0]):
        supply = sc["gridcap"][t] + sc["solar"][t]
        need = dem[t].sum()
        frac = 1.0 if need <= supply else supply / max(need, 1e-9)
        sc_[t], sf_[t] = dc[t] * frac, df[t] * frac
    return _metrics(sc, sc_, sf_)


def s1_naive(sc, scheme="pro_rata"):
    """Battery, but greedy: discharge on any deficit, no lookahead. Burns the pack
    in the morning window and arrives at the 21:00 peak depleted."""
    dem, crit = sc["dem"], sc["crit"]
    dc, df = dem * crit[None, :], dem * (1 - crit[None, :])
    ent = S.entitlements(sc, scheme)
    cap = ent * S.BATTERY_KWH
    soc = 0.5 * cap.copy()
    sc_, sf_ = np.zeros_like(dc), np.zeros_like(df)
    for t in range(dem.shape[0]):
        supply = sc["gridcap"][t] + sc["solar"][t]
        need = dem[t].sum()
        if need <= supply:                                  # surplus -> charge
            room = np.minimum(cap - soc, S.BATTERY_KW * DT * ent)
            head = max(supply - need, 0.0) * DT
            add = np.minimum(room, head * ent)
            soc += add * ETA
            sc_[t], sf_[t] = dc[t], df[t]
        else:
            share = supply * dem[t] / max(need, 1e-9)       # grid+solar pro-rata
            gap = dem[t] - share                            # kW still short per group
            avail = np.maximum(soc - SOC_FLOOR * cap, 0) / DT * ETA
            avail = np.minimum(avail, S.BATTERY_KW * ent)
            got = np.minimum(gap, avail)
            soc -= got * DT / ETA
            tot = share + got
            sc_[t] = np.minimum(dc[t], tot)                 # critical first
            sf_[t] = np.maximum(tot - sc_[t], 0)
    return _metrics(sc, sc_, sf_)


def s_lp(sc, scheme):
    """Forecast-aware LP over the full 96-step horizon, per-group virtual SoC
    sub-accounts bounded by entitlement. Pure LP — no binaries (verified safe)."""
    dem, crit = sc["dem"], sc["crit"]
    dc, df = dem * crit[None, :], dem * (1 - crit[None, :])
    T = dem.shape[0]
    G = dem.shape[1]
    ent = S.entitlements(sc, scheme)
    cap = ent * S.BATTERY_KWH
    pmax = np.maximum(ent * S.BATTERY_KW, 1e-6)

    m = pulp.LpProblem("d", pulp.LpMinimize)
    R, RG = range(T), range(G)
    sv_c = {(t, g): pulp.LpVariable(f"sc_{t}_{g}", 0, dc[t, g]) for t in R for g in RG}
    sv_f = {(t, g): pulp.LpVariable(f"sf_{t}_{g}", 0, df[t, g]) for t in R for g in RG}
    ch = {(t, g): pulp.LpVariable(f"ch_{t}_{g}", 0, pmax[g]) for t in R for g in RG}
    di = {(t, g): pulp.LpVariable(f"di_{t}_{g}", 0, pmax[g]) for t in R for g in RG}
    so = {(t, g): pulp.LpVariable(f"so_{t}_{g}", SOC_FLOOR * cap[g], cap[g]) for t in R for g in RG}
    imp = pulp.LpVariable.dicts("imp", R, 0)
    spl = pulp.LpVariable.dicts("spl", R, 0)

    for t in R:
        m += imp[t] <= sc["gridcap"][t]
        m += spl[t] <= sc["solar"][t]
        m += pulp.lpSum(ch[(t, g)] for g in RG) <= S.BATTERY_KW
        m += pulp.lpSum(di[(t, g)] for g in RG) <= S.BATTERY_KW
        # feeder-wide power balance
        m += imp[t] + (sc["solar"][t] - spl[t]) + pulp.lpSum(di[(t, g)] for g in RG) == \
             pulp.lpSum(sv_c[(t, g)] + sv_f[(t, g)] + ch[(t, g)] for g in RG)
        for g in RG:
            prev = so[(t - 1, g)] if t else 0.5 * cap[g]
            m += so[(t, g)] == prev + DT * (ETA * ch[(t, g)] - di[(t, g)] / ETA)
    for g in RG:
        m += so[(T - 1, g)] >= 0.5 * cap[g]          # end-of-day parity, no cheating

    m += (pulp.lpSum(DT * VOLL_CRIT * (dc[t, g] - sv_c[(t, g)]) for t in R for g in RG)
          + pulp.lpSum(DT * VOLL_FLEX * (df[t, g] - sv_f[(t, g)]) for t in R for g in RG)
          + pulp.lpSum(DT * GRID_RS * imp[t] for t in R)
          + pulp.lpSum(DT * 0.01 * spl[t] for t in R))

    import time; t0 = time.perf_counter()
    m.solve(pulp.HiGHS(msg=False))
    el = time.perf_counter() - t0
    out = _metrics(sc,
                   np.array([[sv_c[(t, g)].value() for g in RG] for t in R]),
                   np.array([[sv_f[(t, g)].value() for g in RG] for t in R]))
    out["solve_s"] = el; out["status"] = pulp.LpStatus[m.status]
    return out


# ---------------------------------------------------------------------------
# v2 — the degeneracy fix.
#
# v1 gave every group the same critical VoLL, so the objective was INDIFFERENT to
# who got served: total shortfall was identical across allocations and the solver
# broke ties arbitrarily. Per-tier numbers from that model are meaningless.
#
# What actually drives inequity on a real feeder is that an unregulated operator
# maximises revenue, so it serves whoever pays more. That is modelled here by
# weighting VoLL by ability-to-pay. Cross-subsidy is then a HARD SERVICE FLOOR,
# not a storage reserve — a guarantee financed by others giving up flexible load.
# ---------------------------------------------------------------------------

def s_lp2(sc, mode, floor_frac=0.95, soft=True, slack_penalty=5000.0):
    """mode = 'commercial'   revenue-weighted VoLL, no guarantee
       mode = 'flat'         equal critical VoLL, no guarantee
       mode = 'crosssub'     equal critical VoLL + per-day floor on critical service

    soft=True adds a heavily-penalised slack on the floor, so an undersized battery
    degrades gracefully instead of returning Infeasible. The penalty (Rs5000/kWh) is
    ~40x critical VoLL, so the solver only breaks the guarantee when physics forces it.
    """
    dem, crit = sc["dem"], sc["crit"]
    dc, df = dem * crit[None, :], dem * (1 - crit[None, :])
    T = dem.shape[0]
    G = dem.shape[1]
    ent = S.entitlements(sc, "pro_rata")
    cap = ent * S.BATTERY_KWH
    pmax = np.maximum(ent * S.BATTERY_KW, 1e-6)

    # ability to pay, proxied by consumption per household (tariff is telescopic,
    # so a bigger consumer pays a higher marginal rate as well as more total)
    kwh_hh = np.array([g["kwh_day"] / g["n_hh"] for g in sc["groups"]])
    atp = kwh_hh / kwh_hh.mean()

    if mode == "commercial":
        w_c, w_f = VOLL_CRIT * atp, VOLL_FLEX * atp
    else:
        w_c, w_f = np.full(G, VOLL_CRIT), np.full(G, VOLL_FLEX)

    m = pulp.LpProblem("d2", pulp.LpMinimize)
    R, RG = range(T), range(G)
    sv_c = {(t, g): pulp.LpVariable(f"c{t}_{g}", 0, dc[t, g]) for t in R for g in RG}
    sv_f = {(t, g): pulp.LpVariable(f"f{t}_{g}", 0, df[t, g]) for t in R for g in RG}
    ch = {(t, g): pulp.LpVariable(f"h{t}_{g}", 0, pmax[g]) for t in R for g in RG}
    di = {(t, g): pulp.LpVariable(f"d{t}_{g}", 0, pmax[g]) for t in R for g in RG}
    so = {(t, g): pulp.LpVariable(f"s{t}_{g}", SOC_FLOOR * cap[g], cap[g]) for t in R for g in RG}
    imp = pulp.LpVariable.dicts("i", R, 0)
    spl = pulp.LpVariable.dicts("p", R, 0)
    slacks = []

    for t in R:
        m += imp[t] <= sc["gridcap"][t]
        m += spl[t] <= sc["solar"][t]
        m += pulp.lpSum(ch[(t, g)] for g in RG) <= S.BATTERY_KW
        m += pulp.lpSum(di[(t, g)] for g in RG) <= S.BATTERY_KW
        m += imp[t] + (sc["solar"][t] - spl[t]) + pulp.lpSum(di[(t, g)] for g in RG) == \
             pulp.lpSum(sv_c[(t, g)] + sv_f[(t, g)] + ch[(t, g)] for g in RG)
        for g in RG:
            prev = so[(t - 1, g)] if t else 0.5 * cap[g]
            m += so[(t, g)] == prev + DT * (ETA * ch[(t, g)] - di[(t, g)] / ETA)
    for g in RG:
        m += so[(T - 1, g)] >= 0.5 * cap[g]
        if mode == "crosssub":
            # THE CROSS-SUBSIDY: guaranteed PER DAY, not pooled across the horizon.
            # A horizon-wide constraint would let the optimiser blackout the poorest
            # tier for a whole day and repay the energy later in the week.
            for d0 in range(0, T, 96):
                d1 = min(d0 + 96, T)
                need = floor_frac * dc[d0:d1, g].sum()
                if soft:
                    sl = pulp.LpVariable(f"sl_{d0}_{g}", 0)
                    slacks.append(sl)
                    m += pulp.lpSum(sv_c[(t, g)] for t in range(d0, d1)) * DT >= need * DT - sl
                else:
                    m += pulp.lpSum(sv_c[(t, g)] for t in range(d0, d1)) >= need

    m += (pulp.lpSum(DT * w_c[g] * (dc[t, g] - sv_c[(t, g)]) for t in R for g in RG)
          + pulp.lpSum(DT * w_f[g] * (df[t, g] - sv_f[(t, g)]) for t in R for g in RG)
          + pulp.lpSum(DT * GRID_RS * imp[t] for t in R)
          + pulp.lpSum(DT * 0.01 * spl[t] for t in R)
          + pulp.lpSum(slack_penalty * s_ for s_ in slacks))

    import time; t0 = time.perf_counter()
    m.solve(pulp.HiGHS(msg=False))
    el = time.perf_counter() - t0
    st = pulp.LpStatus[m.status]
    if st != "Optimal":
        return dict(status=st, solve_s=el, infeasible=True)
    out = _metrics(sc,
                   np.array([[sv_c[(t, g)].value() for g in RG] for t in R]),
                   np.array([[sv_f[(t, g)].value() for g in RG] for t in R]))
    out["solve_s"] = el; out["status"] = st; out["infeasible"] = False
    return out


# ---------------------------------------------------------------------------
# Rolling-horizon (MPC) dispatch — the production-honest design.
#
# s_lp2 sees all 672 steps at once: perfect foresight over a whole week, which no
# real controller has. Here we re-solve on a moving window, commit only the first
# `commit` steps, carry SoC forward, and slide.
#
# The crux is the TERMINAL SoC. Without a terminal requirement the optimiser drains
# the pack to its floor at every window edge, because stored energy has no value
# after the horizon ends. `terminal_frac` is the guard.
# ---------------------------------------------------------------------------

def _solve_window(sc, mode, t0, t1, soc0, floor_frac, terminal_frac,
                  slack_penalty=5000.0, served_today=None):
    """Solve one window [t0,t1). Returns (ch, di, served_c, served_f) arrays."""
    dem, crit = sc["dem"], sc["crit"]
    dc, df = dem * crit[None, :], dem * (1 - crit[None, :])
    G = dem.shape[1]
    n = t1 - t0
    ent = S.entitlements(sc, "pro_rata")
    cap = ent * S.BATTERY_KWH
    pmax = np.maximum(ent * S.BATTERY_KW, 1e-6)
    kwh_hh = np.array([g["kwh_day"] / g["n_hh"] for g in sc["groups"]])
    atp = kwh_hh / kwh_hh.mean()
    if mode == "commercial":
        w_c, w_f = VOLL_CRIT * atp, VOLL_FLEX * atp
    else:
        w_c, w_f = np.full(G, VOLL_CRIT), np.full(G, VOLL_FLEX)

    m = pulp.LpProblem("w", pulp.LpMinimize)
    R, RG = range(n), range(G)
    sv_c = {(t, g): pulp.LpVariable(f"c{t}_{g}", 0, dc[t0 + t, g]) for t in R for g in RG}
    sv_f = {(t, g): pulp.LpVariable(f"f{t}_{g}", 0, df[t0 + t, g]) for t in R for g in RG}
    ch = {(t, g): pulp.LpVariable(f"h{t}_{g}", 0, pmax[g]) for t in R for g in RG}
    di = {(t, g): pulp.LpVariable(f"d{t}_{g}", 0, pmax[g]) for t in R for g in RG}
    so = {(t, g): pulp.LpVariable(f"s{t}_{g}", SOC_FLOOR * cap[g], cap[g]) for t in R for g in RG}
    imp = pulp.LpVariable.dicts("i", R, 0)
    spl = pulp.LpVariable.dicts("p", R, 0)
    slacks = []

    for t in R:
        gt = t0 + t
        m += imp[t] <= sc["gridcap"][gt]
        m += spl[t] <= sc["solar"][gt]
        m += pulp.lpSum(ch[(t, g)] for g in RG) <= S.BATTERY_KW
        m += pulp.lpSum(di[(t, g)] for g in RG) <= S.BATTERY_KW
        m += imp[t] + (sc["solar"][gt] - spl[t]) + pulp.lpSum(di[(t, g)] for g in RG) == \
             pulp.lpSum(sv_c[(t, g)] + sv_f[(t, g)] + ch[(t, g)] for g in RG)
        for g in RG:
            prev = so[(t - 1, g)] if t else soc0[g]
            m += so[(t, g)] == prev + DT * (ETA * ch[(t, g)] - di[(t, g)] / ETA)

    for g in RG:
        m += so[(n - 1, g)] >= terminal_frac * cap[g]          # the guard
        if mode == "crosssub":
            # A daily-energy guarantee does not compose naively with a sub-daily
            # commit: a 24h window starting mid-day contains NO complete calendar
            # day, so a "fully-inside-window" rule applies no constraint at all.
            # Correct MPC form: carry what has already been delivered earlier today
            # and require the remainder of today, inside this window, to close the
            # balance. Whole future days inside the window get the plain constraint.
            cur = t0 // 96
            cur_end = (cur + 1) * 96
            if cur_end <= t0 + n:                       # window covers rest of today
                need = floor_frac * dc[cur * 96:cur_end, g].sum()
                done = 0.0 if served_today is None else float(served_today[g])
                sl = pulp.LpVariable(f"slc{cur}_{g}", 0); slacks.append(sl)
                m += done + pulp.lpSum(sv_c[(t, g)] for t in range(0, cur_end - t0)) \
                     >= need - sl
            for day in range(cur + 1, (t0 + n) // 96):
                a, b = day * 96 - t0, (day + 1) * 96 - t0
                if b > n:
                    continue
                need = floor_frac * dc[day * 96:(day + 1) * 96, g].sum()
                sl = pulp.LpVariable(f"sl{day}_{g}", 0); slacks.append(sl)
                m += pulp.lpSum(sv_c[(t, g)] for t in range(a, b)) >= need - sl

    m += (pulp.lpSum(DT * w_c[g] * (dc[t0 + t, g] - sv_c[(t, g)]) for t in R for g in RG)
          + pulp.lpSum(DT * w_f[g] * (df[t0 + t, g] - sv_f[(t, g)]) for t in R for g in RG)
          + pulp.lpSum(DT * GRID_RS * imp[t] for t in R)
          + pulp.lpSum(DT * 0.01 * spl[t] for t in R)
          + pulp.lpSum(slack_penalty * s_ for s_ in slacks))
    m.solve(pulp.HiGHS(msg=False))
    if pulp.LpStatus[m.status] != "Optimal":
        return None
    A = lambda D: np.array([[D[(t, g)].value() for g in RG] for t in R])
    return A(sv_c), A(sv_f), np.array([[so[(t, g)].value() for g in RG] for t in R])


def s_lp_rolling(sc, mode, lookahead=144, commit=96, floor_frac=0.95,
                 terminal_frac=0.5):
    """Re-solve every `commit` steps over a `lookahead`-step window."""
    import time
    dem = sc["dem"]; T, G = dem.shape
    ent = S.entitlements(sc, "pro_rata"); cap = ent * S.BATTERY_KWH
    soc = 0.5 * cap.copy()
    out_c = np.zeros((T, G)); out_f = np.zeros((T, G))
    t0 = 0; n_solves = 0; el = 0.0
    while t0 < T:
        t1 = min(t0 + lookahead, T)
        k = time.perf_counter()
        day_start = (t0 // 96) * 96
        served_today = out_c[day_start:t0].sum(axis=0) if t0 > day_start else np.zeros(G)
        res = _solve_window(sc, mode, t0, t1, soc, floor_frac, terminal_frac,
                            served_today=served_today)
        el += time.perf_counter() - k; n_solves += 1
        if res is None:
            return dict(status="Infeasible", infeasible=True, solve_s=el)
        svc, svf, socs = res
        c = min(commit, t1 - t0)
        out_c[t0:t0 + c] = svc[:c]; out_f[t0:t0 + c] = svf[:c]
        soc = socs[c - 1].copy()
        t0 += c
    r = _metrics(sc, out_c, out_f)
    r["solve_s"] = el; r["status"] = "Optimal"; r["infeasible"] = False
    r["n_solves"] = n_solves
    return r
