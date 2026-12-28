"""Rolling MPC controller: 24 h horizon, re-forecast and re-solve every 6 h,
15-min steps. Between solves it follows the committed plan, corrected in real time
for the difference between forecast and actual load (forecast error).

If the controller is faulted it hands over to the local fallback: meter caps are
lifted, flexible loads and EV chargers run unmanaged, and the battery follows the
greedy rule in the inverter."""
from __future__ import annotations

import numpy as np

from . import dispatch as D
from .meters import MeterSource
from .scenario import DT, ETA, SOC_FLOOR, STEPS_PER_DAY, Scenario

HORIZON = 96      # 24 h
COMMIT = 24       # 6 h


class Controller:
    def __init__(self, sc: Scenario, meters: MeterSource, policy: str,
                 floor_frac: float = 0.95, ev_premium: float = D.EV_PREMIUM_RS):
        if policy not in D.POLICIES:
            raise ValueError(f"unknown policy {policy}")
        self.sc, self.meters, self.policy = sc, meters, policy
        self.floor_frac = floor_frac
        self.ev_premium = ev_premium
        self.ent = sc.entitlement()
        self.cap_g = self.ent * sc.battery_kwh
        self.soc = 0.5 * self.cap_g.copy()
        self.kwh_hh = np.array([g["kwh_day"] / g["n_hh"] for g in sc.groups])   # ability-to-pay proxy, as in reference
        self.ctl = sc.ctl_flex
        self.pooled = not bool(np.all(self.ctl))
        self.ev_state = [[j, 0.0] for j in sc.ev.jobs] if sc.ev else []
        self.plan: D.WindowPlan | None = None
        self.plan_jobs: list[int] = []      # global job ids, in plan.ev_jobs column order
        self.plan_end = 0
        self.forecast_demand: np.ndarray | None = None   # last re-forecast (n,G)
        self.forecast_t0 = 0
        self.solve_log: list[tuple[int, float]] = []
        self.last_event: str | None = None
        self.mode_now = policy       # 'fallback' while faulted
        self.floor_slack_log: list[tuple[int, float]] = []

    def invalidate(self):
        self.plan = None

    # ------------------------------------------------------------ EV bookkeeping
    def _ev_open(self, t: int) -> list[int]:
        return [i for i, (j, _) in enumerate(self.ev_state) if j.b > t]

    def _ev_add_unmanaged(self, t: int, delivered: float):
        """Share delivered kW among the jobs in proportion to what each one asked for."""
        if delivered <= 0:
            return
        asks = []
        for i, (j, done) in enumerate(self.ev_state):
            if j.a <= t < j.b:
                asks.append((i, D.ev_unmanaged_now([(j, done)], t)))
        tot = sum(a for _, a in asks)
        for i, a in asks:
            if tot > 0:
                self.ev_state[i][1] += delivered * a / tot * DT

    def _equal_share(self, res: D.StepResult, dem, force: bool = False) -> D.StepResult:
        """Nothing in the homes is being switched (hub_only wiring, or the controller
        is down): whatever the feeder delivers is shed as one share for every home."""
        if not (self.pooled or force):
            return res
        tot = float(res.sv_c.sum() + res.sv_f.sum())
        sv_c, sv_f = D.pool_alloc(dem, self.sc.crit, np.zeros(self.sc.G, dtype=bool), tot)
        return D.StepResult(sv_c, sv_f, res.imp, res.ch, res.di, res.soc, res.ev)

    # -------------------------------------------------------------------- step
    def step(self, t: int, served_c_hist: np.ndarray, fault: bool):
        """Return (StepResult, mode, event) for step t."""
        sc = self.sc
        r = self.meters.read(t)
        dem, solar, cap = r["demand"], r["solar"], r["grid_cap"]
        event = None

        if self.policy == "none" or fault or self.policy == "greedy":
            ev_ask = D.ev_unmanaged_now(self.ev_state, t)
            if self.policy == "none":
                res = D.none_step(dem, sc.crit, solar, cap, self.soc, ev_ask)
                mode = "none"
            else:
                res = D.greedy_step(dem, sc.crit, solar, cap, self.soc, self.cap_g,
                                    self.ent, sc.battery_kw, ev_ask)
                self.soc = res.soc
                mode = "fallback" if fault else "greedy"
                if fault:
                    self.plan = None
            self._ev_add_unmanaged(t, res.ev)
            return self._equal_share(res, dem, force=fault), mode, None

        # profit / fair: MPC
        if self.plan is None or t >= self.plan_end:
            event = self._replan(t, served_c_hist)
            if self.plan is None:           # solver failure: local fallback
                ev_ask = D.ev_unmanaged_now(self.ev_state, t)
                res = D.greedy_step(dem, sc.crit, solar, cap, self.soc, self.cap_g,
                                    self.ent, sc.battery_kw, ev_ask)
                self.soc = res.soc
                self._ev_add_unmanaged(t, res.ev)
                return self._equal_share(res, dem, force=True), "fallback", "solver failed, local rule used"
        return self._follow(t, dem, solar, cap), self.policy, event

    def _follow(self, t, dem, solar, cap) -> D.StepResult:
        """Apply the committed plan to the actual load. With an exact forecast this
        reproduces the plan. With forecast error, a shortfall is met by cutting
        flexible load, then charging less, then extra battery, then EV charging,
        then basic load; a surplus lowers the import."""
        sc, p = self.sc, self.plan
        k = t - p.t0
        crit = sc.crit
        dc, df = dem * crit, dem * (1 - crit)
        fd = self.forecast_demand[t - self.forecast_t0]
        fdc, fdf = fd * crit, fd * (1 - crit)
        rc = np.where(fdc > 1e-9, np.clip(p.sv_c[k] / np.maximum(fdc, 1e-9), 0, 1), 1.0)
        rf = np.where(fdf > 1e-9, np.clip(p.sv_f[k] / np.maximum(fdf, 1e-9), 0, 1), 1.0)
        sv_c, sv_f = dc * rc, df * rf
        ev_j = p.ev_jobs[k].copy() if p.ev_jobs is not None and p.ev_jobs.shape[1] else np.zeros(0)
        # battery: planned per-group action, limited by the actual ledger
        ch_g = p.ch_g[k].copy()
        di_g = np.minimum(p.di_g[k], np.maximum(self.soc - SOC_FLOOR * self.cap_g, 0) * ETA / DT)
        ch_g = np.minimum(ch_g, np.maximum(self.cap_g - self.soc, 0) / ETA / DT)

        def load():
            return sv_c.sum() + sv_f.sum() + ev_j.sum()

        supply = cap + solar + di_g.sum() - ch_g.sum()
        short = load() - supply
        if short > 1e-9:
            cut = min(short, sv_f.sum())                     # 1. flexible load
            if cut > 0:
                sv_f = sv_f * (1 - cut / sv_f.sum())
                short -= cut
            if short > 1e-9 and ch_g.sum() > 0:              # 2. charge less
                r_ = min(short, ch_g.sum())
                ch_g = ch_g * (1 - r_ / ch_g.sum())
                short -= r_
            if short > 1e-9:                                 # 3. extra discharge
                room_p = max(sc.battery_kw - di_g.sum(), 0.0)
                avail = np.maximum(self.soc - SOC_FLOOR * self.cap_g - di_g * DT / ETA, 0) * ETA / DT
                extra = min(short, room_p, avail.sum())
                if extra > 0:
                    di_g = di_g + avail / avail.sum() * extra
                    short -= extra
            if short > 1e-9 and ev_j.sum() > 0:              # 4. EV charging
                r_ = min(short, ev_j.sum())
                ev_j = ev_j * (1 - r_ / ev_j.sum())
                short -= r_
            if short > 1e-9:                                 # 5. basic load, same share
                r_ = min(short, sv_c.sum())
                sv_c = sv_c * (1 - r_ / max(sv_c.sum(), 1e-9))
                short -= r_
        spare = supply - load()
        if spare > 1e-9:                                     # forecast was high: give the
            gap_c = np.maximum(dc - sv_c, 0)                 # room back, basic load first
            add = min(spare, gap_c.sum())
            if add > 0:
                sv_c = sv_c + gap_c * (add / gap_c.sum())
                spare -= add
            gap_f = np.maximum(df - sv_f, 0)
            add = min(spare, gap_f.sum())
            if add > 0:
                sv_f = sv_f + gap_f * (add / gap_f.sum())
        used = load() + ch_g.sum() - di_g.sum()
        imp = float(min(max(used - solar, 0.0), cap))
        self.soc = self.soc + DT * (ETA * ch_g - di_g / ETA)
        for c, gid in enumerate(self.plan_jobs):
            if c < len(ev_j):
                self.ev_state[gid][1] += ev_j[c] * DT
        if self.pooled:
            sv_c, sv_f = D.pool_alloc(dem, crit, self.ctl, float(sv_c.sum() + sv_f.sum()))
        return D.StepResult(sv_c, sv_f, imp, float(ch_g.sum()), float(di_g.sum()),
                            self.soc.copy(), float(ev_j.sum()))

    def _replan(self, t: int, served_c_hist: np.ndarray):
        sc = self.sc
        t1 = min(t + HORIZON, sc.T)
        f = self.meters.forecast(t, t1)
        day0 = t // STEPS_PER_DAY
        ds, de = day0 * STEPS_PER_DAY, min((day0 + 1) * STEPS_PER_DAY, sc.T)
        # basic load of today: metered so far, forecast for the rest of the day
        crit_total = (sc.dem[ds:t] * sc.crit[None, :]).sum(axis=0) + \
            (f["demand"][:de - t] * sc.crit[None, :]).sum(axis=0)
        served_today = served_c_hist[ds:t].sum(axis=0) if t > ds else np.zeros(sc.G)
        self.plan_jobs = self._ev_open(t)
        jobs = [(self.ev_state[i][0], self.ev_state[i][1]) for i in self.plan_jobs]
        plan = D.solve_window(self.policy, t, f["demand"], f["solar"], f["grid_cap"],
                              sc.crit, self.kwh_hh, self.ent, sc.battery_kwh,
                              sc.battery_kw, self.soc, crit_total, served_today,
                              floor_frac=self.floor_frac, ev_jobs=jobs,
                              ctl_flex=None if not self.pooled else self.ctl,
                              ev_premium=self.ev_premium)
        self.plan = plan
        # commit up to the next 6 h boundary
        self.plan_end = min((t // COMMIT + 1) * COMMIT, sc.T)
        self.forecast_demand = f["demand"]
        self.forecast_t0 = t
        if plan is None:
            return None
        self.solve_log.append((t, plan.solve_s))
        if plan.floor_slack > 0.01:
            self.floor_slack_log.append((t, plan.floor_slack))
        return f"re-forecast and re-planned next {t1 - t} steps in {plan.solve_s:.2f} s"
