"""Simulation engine: steps the controller through the week and records
everything the API and the metrics need."""
from __future__ import annotations

import time
from collections import deque
from dataclasses import dataclass, asdict

import numpy as np

from . import economics, metrics
from .controller import Controller
from .meters import SimulatedMeters
from .scenario import DT, STEPS_PER_DAY, TIER_NAMES, Scenario, build

APPLIANCE = {"T1 poorest": "pump", "T2 low": "pump", "T3 middle": "geyser", "T4 upper": "AC"}
PLURAL = {"pump": "pumps", "geyser": "geysers", "AC": "ACs"}


# Evening limit presets. The calibrated value comes from scripts/calibrate_esmi.py:
# the no-battery case gives about 18 min dark per evening, the Prayas ESMI average
# for rural Maharashtra (docs/EVIDENCE.md).
CALIBRATED_CAP_KW = 40.7
SHORTAGE_CAP_KW = 20.0
STRESS_CAP_KW = 14.0
PRESETS = [
    dict(id="calibrated", label="Typical rural evening (ESMI-calibrated)", evening_cap_kw=CALIBRATED_CAP_KW),
    dict(id="shortage", label="Shortage evening", evening_cap_kw=SHORTAGE_CAP_KW),
    dict(id="stress", label="Stress test", evening_cap_kw=STRESS_CAP_KW),
]


@dataclass
class Params:
    policy: str = "fair"
    evening_cap_kw: float = CALIBRATED_CAP_KW
    battery_kwh: float = 20.0
    solar_kwp: float = 60.0
    days: int = 7
    battery_kw: float | None = None
    solar_source: str = "simulated"
    seed: int = 42

    def key(self):
        return tuple(sorted(asdict(self).items()))


def clock(t: int) -> str:
    d, s = divmod(t, STEPS_PER_DAY)
    h, m = divmod(s * 15, 60)
    return f"Day {d + 1} {h:02d}:{m:02d}"


class Simulation:
    def __init__(self, p: Params):
        self.p = p
        self.sc: Scenario = build(seed=p.seed, days=p.days, battery_kwh=p.battery_kwh,
                                  battery_kw=p.battery_kw, solar_kwp=p.solar_kwp,
                                  evening_cap_kw=p.evening_cap_kw, solar_source=p.solar_source)
        self.meters = SimulatedMeters(self.sc)
        self.ctrl = Controller(self.sc, self.meters, p.policy)
        T, G = self.sc.T, self.sc.G
        self.sv_c = np.zeros((T, G))
        self.sv_f = np.zeros((T, G))
        self.imp = np.zeros(T)
        self.batt = np.zeros(T)           # kW, + discharge, - charge
        self.soc_hist = np.zeros(T)       # kWh total ledger
        self.soc_g = np.zeros((T, G))
        self.mode = ["" for _ in range(T)]
        self.fcast_load = np.full(T, np.nan)       # forecast feeder load shown to DISCOM
        self.plan_imp = np.full(T, np.nan)
        self.t = 0
        self.fault = False
        self.log: deque = deque(maxlen=400)
        self.notes = [deque(maxlen=40) for _ in range(G)]
        self.run_flex = {t: 0 for t in TIER_NAMES}     # consecutive delayed steps
        self.run_crit = [0] * G
        self.run_flex_g = [0] * G
        self.solve_ms: list[float] = []
        self.last_solve_ms = 0.0
        self.flex_delayed_peak_kwh = 0.0
        self.batt_shifted_kwh = 0.0
        self.over_cap_kwh = 0.0
        self.actions_count = 0
        self.fault_steps = 0
        self.wall_start = time.time()
        self.log.append(dict(t=0, clock=clock(0), level="info",
                             text=f"Started: policy {p.policy}, evening limit {p.evening_cap_kw:g} kW, "
                                  f"battery {p.battery_kwh:g} kWh"))

    # ------------------------------------------------------------------ stepping
    @property
    def done(self) -> bool:
        return self.t >= self.sc.T

    def set_fault(self, active: bool):
        if active == self.fault:
            return
        self.fault = active
        if active:
            self.ctrl.invalidate()
            self._log(self.t, "alert",
                      "Controller fault. Basic circuits stay on (never switched). "
                      "Flexible loads unmanaged, battery on local rule.")
            for g in range(self.sc.G):
                self.notes[g].appendleft(dict(t=self.t, clock=clock(self.t), kind="fault",
                                              params={}, text="Controller offline. Your lights stay on."))
        else:
            self._log(self.t, "info", "Controller restored. Re-planning from next step.")
            for g in range(self.sc.G):
                self.notes[g].appendleft(dict(t=self.t, clock=clock(self.t), kind="restored",
                                              params={}, text="Controller back. Normal service."))

    def _log(self, t, level, text):
        self.log.append(dict(t=t, clock=clock(t), level=level, text=text))

    def step(self, n: int = 1):
        for _ in range(n):
            if self.done:
                break
            self._one()

    def _one(self):
        t, sc = self.t, self.sc
        res, mode, event = self.ctrl.step(t, self.sv_c, self.fault)
        self.sv_c[t], self.sv_f[t] = res.sv_c, res.sv_f
        self.imp[t] = res.imp
        self.batt[t] = res.di - res.ch
        self.soc_g[t] = res.soc
        self.soc_hist[t] = res.soc.sum()
        self.mode[t] = mode
        if self.fault:
            self.fault_steps += 1
        if self.ctrl.plan is not None and self.ctrl.plan.t0 <= t < self.ctrl.plan.t0 + len(self.ctrl.plan.imp):
            pass
        # forecast for the DISCOM chart: refreshed at every re-plan
        if event and self.ctrl.forecast_demand is not None:
            f = self.ctrl.forecast_demand
            end = min(self.ctrl.forecast_t0 + len(f), sc.T)
            self.fcast_load[self.ctrl.forecast_t0:end] = f.sum(axis=1)[:end - self.ctrl.forecast_t0]
            pl = self.ctrl.plan
            if pl is not None:
                e2 = min(pl.t0 + len(pl.imp), sc.T)
                self.plan_imp[pl.t0:e2] = pl.imp[:e2 - pl.t0]
            ms = self.ctrl.solve_log[-1][1] * 1000
            self.solve_ms.append(ms)
            self.last_solve_ms = ms
            self._log(t, "info", event)
        elif self.ctrl.policy in ("none", "greedy") and np.isnan(self.fcast_load[t]):
            self.fcast_load[t] = sc.dem[t].sum()

        # per-step bookkeeping
        eve = bool(sc.eve[t])
        df_def = sc.df[t] - res.sv_f
        dc_def = sc.dc[t] - res.sv_c
        if eve:
            self.flex_delayed_peak_kwh += float(df_def.sum()) * DT
            self.batt_shifted_kwh += res.di * DT
        self.over_cap_kwh += max(res.imp - sc.gridcap[t], 0.0) * DT
        self._actions(t, res, mode, df_def, dc_def)
        self.t += 1

    def _actions(self, t, res, mode, df_def, dc_def):
        sc = self.sc
        acts = []
        # flexible-load delays, per tier, with running delay length
        for tier in TIER_NAMES:
            idx = sc.tier_index(tier)
            deferred = [i for i in idx if sc.df[t, i] > 1e-6 and df_def[i] > 0.05 * sc.df[t, i]]
            n_hh = sum(sc.groups[i]["n_hh"] for i in deferred)
            app = APPLIANCE[tier]
            if n_hh:
                self.run_flex[tier] += 1
                if self.ctrl.policy not in ("none",) :
                    acts.append(f"delayed {n_hh} {PLURAL[app]} ({tier.split()[0]}) "
                                f"by {self.run_flex[tier] * 15} min")
            else:
                self.run_flex[tier] = 0
        for i in range(sc.G):
            g = sc.groups[i]
            app = APPLIANCE[g["tier"]]
            late = sc.df[t, i] > 1e-6 and df_def[i] > 0.05 * sc.df[t, i]
            if late:
                self.run_flex_g[i] += 1
            elif self.run_flex_g[i]:
                m = self.run_flex_g[i] * 15
                self.run_flex_g[i] = 0
                self.notes[i].appendleft(dict(
                    t=t, clock=clock(t - 1), kind="delayed", params=dict(appliance=app, minutes=m),
                    text=f"Your {app} was delayed {m} minutes to keep the feeder within its limit."))
            low = sc.dc[t, i] > 1e-6 and dc_def[i] > 0.005 * sc.dc[t, i]
            if low:
                self.run_crit[i] += 1
            elif self.run_crit[i]:
                m = self.run_crit[i] * 15
                self.run_crit[i] = 0
                self.notes[i].appendleft(dict(
                    t=t, clock=clock(t - 1), kind="basic_dip", params=dict(minutes=m),
                    text=f"Basic supply was reduced for {m} minutes. Daily guarantee is 95 percent."))
        if res.di > 0.5:
            acts.append(f"battery discharging {res.di:.0f} kW")
        elif res.ch > 0.5:
            acts.append(f"battery charging {res.ch:.0f} kW")
        if mode in ("profit", "fair") and sc.eve[t] and res.imp >= sc.gridcap[t] - 0.05:
            acts.append(f"feeder import held at limit {sc.gridcap[t]:g} kW")
        if mode == "fallback":
            acts.append("local fallback: loads unmanaged, basic circuits on")
        if acts:
            self.actions_count += len(acts)
            self._log(t, "alert" if mode == "fallback" else "action", "; ".join(acts))

    # --------------------------------------------------------------- reporting
    def upto(self) -> int:
        return self.t

    def summary(self) -> dict:
        sc, up = self.sc, self.t
        dark_avg = metrics.dark_minutes_per_evening(sc, self.sv_c, up)
        ens_tot, ens_crit = metrics.ens(sc, self.sv_c, self.sv_f, up)
        sd = metrics.interruptions(sc, self.sv_c, up)
        # "today" = the most recent evening that has started (partial evenings count)
        played_eve = np.nonzero(sc.eve[:up])[0]
        if len(played_eve):
            day = int(played_eve[-1]) // STEPS_PER_DAY
            dark_today = metrics.dark_minutes_day(sc, self.sv_c, day, up)
        else:
            day = 0
            dark_today = {t: 0.0 for t in TIER_NAMES}
        return dict(
            dark_min_avg_per_evening=dark_avg,
            dark_min_today=dark_today,
            dark_today_day=day + 1,
            worst_evening_min=metrics.worst_evening(sc, self.sv_c, up),
            crit_served_pct=metrics.crit_served_pct(sc, self.sv_c, up),
            fairness_gap_pp=metrics.fairness_gap_pp(sc, self.sv_c, up),
            fairness_gap_min_today=metrics.fairness_gap_min(dark_today),
            fairness_gap_min_avg=metrics.fairness_gap_min(dark_avg),
            ens_kwh=ens_tot, ens_basic_kwh=ens_crit,
            interruptions=sd,
            interruptions_total=sum(sd.values()),
            flex_delayed_peak_kwh=self.flex_delayed_peak_kwh,
            battery_shifted_kwh=self.batt_shifted_kwh,
            import_over_cap_kwh=self.over_cap_kwh,
            peak_import_kw=float(self.imp[:up].max()) if up else 0.0,
            peak_import_evening_kw=float(self.imp[:up][sc.eve[:up]].max()) if up and sc.eve[:up].any() else 0.0,
            solve_ms_mean=float(np.mean(self.solve_ms)) if self.solve_ms else 0.0,
            solve_ms_max=float(np.max(self.solve_ms)) if self.solve_ms else 0.0,
            n_solves=len(self.solve_ms),
            actions=self.actions_count,
        )

    def run_to_end(self):
        while not self.done:
            self._one()
        return self


def run(p: Params) -> Simulation:
    return Simulation(p).run_to_end()
