"""Rolling MPC controller: 24 h horizon, re-forecast and re-solve every 6 h,
15-min steps. Between solves it follows the committed plan. If the controller
is faulted it hands over to the local fallback (unmanaged loads, greedy battery
rule in the inverter) and never touches the basic circuits."""
from __future__ import annotations

import numpy as np

from . import dispatch as D
from .meters import MeterSource
from .scenario import Scenario, STEPS_PER_DAY

HORIZON = 96      # 24 h
COMMIT = 24       # 6 h


class Controller:
    def __init__(self, sc: Scenario, meters: MeterSource, policy: str,
                 floor_frac: float = 0.95):
        if policy not in D.POLICIES:
            raise ValueError(f"unknown policy {policy}")
        self.sc, self.meters, self.policy = sc, meters, policy
        self.floor_frac = floor_frac
        self.ent = sc.entitlement()
        self.cap_g = self.ent * sc.battery_kwh
        self.soc = 0.5 * self.cap_g.copy()
        self.kwh_hh = np.array([g["kwh_day"] / g["n_hh"] for g in sc.groups])   # ability-to-pay proxy, as in reference
        self.plan: D.WindowPlan | None = None
        self.plan_end = 0
        self.forecast_demand: np.ndarray | None = None   # last re-forecast (n,G)
        self.forecast_t0 = 0
        self.solve_log: list[tuple[int, float]] = []
        self.last_event: str | None = None
        self.mode_now = policy       # 'fallback' while faulted

    def invalidate(self):
        self.plan = None

    def step(self, t: int, served_c_hist: np.ndarray, fault: bool):
        """Return (StepResult, mode, event) for step t."""
        sc = self.sc
        r = self.meters.read(t)
        dem, solar, cap = r["demand"], r["solar"], r["grid_cap"]
        event = None

        if self.policy == "none":
            return D.none_step(dem, sc.crit, solar, cap, self.soc), "none", None

        if fault or self.policy == "greedy":
            res = D.greedy_step(dem, sc.crit, solar, cap, self.soc, self.cap_g,
                                self.ent, sc.battery_kw)
            self.soc = res.soc
            if fault:
                self.plan = None
            return res, ("fallback" if fault else "greedy"), None

        # profit / fair: MPC
        if self.plan is None or t >= self.plan_end:
            event = self._replan(t, served_c_hist)
            if self.plan is None:           # solver failure: local fallback
                res = D.greedy_step(dem, sc.crit, solar, cap, self.soc, self.cap_g,
                                    self.ent, sc.battery_kw)
                self.soc = res.soc
                return res, "fallback", "solver failed, local rule used"
        k = t - self.plan.t0
        p = self.plan
        sv_c = np.minimum(p.sv_c[k], dem * sc.crit)
        sv_f = np.minimum(p.sv_f[k], dem * (1 - sc.crit))
        self.soc = p.soc[k].copy()
        return D.StepResult(sv_c, sv_f, float(p.imp[k]), float(p.ch[k]),
                            float(p.di[k]), self.soc), self.policy, event

    def _replan(self, t: int, served_c_hist: np.ndarray):
        sc = self.sc
        t1 = min(t + HORIZON, sc.T)
        f = self.meters.forecast(t, t1)
        day0 = t // STEPS_PER_DAY
        ds, de = day0 * STEPS_PER_DAY, min((day0 + 1) * STEPS_PER_DAY, sc.T)
        crit_total = (sc.dem[ds:de] * sc.crit[None, :]).sum(axis=0)
        served_today = served_c_hist[ds:t].sum(axis=0) if t > ds else np.zeros(sc.G)
        plan = D.solve_window(self.policy, t, f["demand"], f["solar"], f["grid_cap"],
                              sc.crit, self.kwh_hh, self.ent, sc.battery_kwh,
                              sc.battery_kw, self.soc, crit_total, served_today,
                              floor_frac=self.floor_frac)
        self.plan = plan
        # commit up to the next 6 h boundary
        self.plan_end = min((t // COMMIT + 1) * COMMIT, sc.T)
        self.forecast_demand = f["demand"]
        self.forecast_t0 = t
        if plan is None:
            return None
        self.solve_log.append((t, plan.solve_s))
        return f"re-forecast and re-planned next {t1 - t} steps in {plan.solve_s:.2f} s"
