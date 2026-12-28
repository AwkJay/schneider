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
from .scenario import DT, SOLAR_H, STEPS_PER_DAY, TIER_NAMES, Scenario, build

FLOOR_PCT = 95.0

APPLIANCE = {"T1 poorest": "pump", "T2 low": "pump", "T3 middle": "geyser", "T4 upper": "AC"}
PLURAL = {"pump": "pumps", "geyser": "geysers", "AC": "ACs"}


# Evening limit presets. The calibrated value comes from scripts/calibrate_esmi.py:
# the no-battery case gives about 18 min dark per evening, the Prayas ESMI average
# for rural Maharashtra (docs/EVIDENCE.md).
CALIBRATED_CAP_KW = 40.7
SHORTAGE_CAP_KW = 20.0
STRESS_CAP_KW = 14.0
EV_HUB_CAP_KW = 25.0           # same feeder, plus a hub of 15 e-rickshaws and a swap rack
_NO_HUB = dict(ev_vehicles=0, swap_kwh_day=0.0, wiring="meter_cap")
_HUB = dict(ev_vehicles=15, swap_kwh_day=20.0)
PRESETS = [
    dict(id="calibrated", label="Typical rural evening (ESMI-calibrated)", evening_cap_kw=CALIBRATED_CAP_KW,
         params=dict(evening_cap_kw=CALIBRATED_CAP_KW, **_NO_HUB)),
    dict(id="shortage", label="Shortage evening", evening_cap_kw=SHORTAGE_CAP_KW,
         params=dict(evening_cap_kw=SHORTAGE_CAP_KW, **_NO_HUB)),
    dict(id="stress", label="Stress test", evening_cap_kw=STRESS_CAP_KW,
         params=dict(evening_cap_kw=STRESS_CAP_KW, **_NO_HUB)),
    dict(id="ev_hub", label="Peri-urban feeder + e-rickshaw hub (smart-meter caps)", evening_cap_kw=EV_HUB_CAP_KW,
         params=dict(evening_cap_kw=EV_HUB_CAP_KW, wiring="meter_cap", **_HUB)),
    dict(id="ev_hub_no_meter", label="Same hub, switches at hub and heavy appliances only",
         evening_cap_kw=EV_HUB_CAP_KW,
         params=dict(evening_cap_kw=EV_HUB_CAP_KW, wiring="hub_only", **_HUB)),
]
START_PRESET = "shortage"      # the app opens where the fair rule makes a difference
CO2_KG_PER_KWH = 0.716         # CEA CO2 Baseline Database v19, Indian grid FY2022-23 (docs/EVIDENCE.md)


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
    wiring: str = "meter_cap"
    ev_vehicles: int = 0
    ev_kwh_each: float = 6.0
    ev_charger_kw: float = 1.2
    swap_kwh_day: float = 0.0
    forecast_noise: float = 0.0
    noise_seed: int = 7
    ev_premium_rs: float = 200.0     # profit-first only: what it earns for charging at plug-in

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
                                  evening_cap_kw=p.evening_cap_kw, solar_source=p.solar_source,
                                  ev_vehicles=p.ev_vehicles, ev_kwh_each=p.ev_kwh_each,
                                  ev_charger_kw=p.ev_charger_kw, swap_kwh_day=p.swap_kwh_day,
                                  wiring=p.wiring)
        self.meters = SimulatedMeters(self.sc, forecast_noise=p.forecast_noise, seed=p.noise_seed)
        self.ctrl = Controller(self.sc, self.meters, p.policy, ev_premium=p.ev_premium_rs)
        T, G = self.sc.T, self.sc.G
        self.sv_c = np.zeros((T, G))
        self.sv_f = np.zeros((T, G))
        self.imp = np.zeros(T)
        self.batt = np.zeros(T)           # kW, + discharge, - charge
        self.soc_hist = np.zeros(T)       # kWh total ledger
        self.soc_g = np.zeros((T, G))
        self.ev = np.zeros(T)              # kW delivered to the EV hub
        self.solar_used = np.zeros(T)      # kW of solar actually used
        self.ch = np.zeros(T)
        self.di = np.zeros(T)
        self.floor_report: list[dict] = []   # one row per group and finished day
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
                      "Controller fault. Meter caps lifted and EV chargers unmanaged; the battery "
                      "follows its local rule and any shortfall is shared equally by all homes.")
            for g in range(self.sc.G):
                self.notes[g].appendleft(dict(t=self.t, clock=clock(self.t), kind="fault",
                                              params={}, text="Controller offline. Supply may be cut, the same for every home."))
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
        self.ch[t], self.di[t] = res.ch, res.di
        self.ev[t] = res.ev
        used = res.sv_c.sum() + res.sv_f.sum() + res.ev + res.ch - res.di - res.imp
        self.solar_used[t] = float(np.clip(used, 0.0, sc.solar[t]))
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
        if (t + 1) % STEPS_PER_DAY == 0:
            self._close_day(t // STEPS_PER_DAY)
        self.t += 1

    def _close_day(self, d: int):
        """Honest 95% check: record every group-day, flag and report the ones below."""
        sc = self.sc
        a, b = d * STEPS_PER_DAY, (d + 1) * STEPS_PER_DAY
        want = sc.dc[a:b].sum(axis=0)
        got = self.sv_c[a:b].sum(axis=0)
        short = []
        for g in range(sc.G):
            pct = 100.0 * got[g] / want[g] if want[g] > 0 else 100.0
            met = pct >= FLOOR_PCT - 1e-6
            self.floor_report.append(dict(day=d + 1, group=g, tier=sc.groups[g]["tier"],
                                          pct=float(pct), met=bool(met)))
            if not met:
                short.append((g, pct))
                self.notes[g].appendleft(dict(t=b - 1, clock=clock(b - 1), kind="floor_short",
                                              params=dict(pct=round(pct, 1)),
                                              text=f"Yesterday you got {pct:.1f}% of your basic power, "
                                                   f"below the {FLOOR_PCT:g}% promise."))
        if short and self.ctrl.policy == "fair":
            worst = min(p for _, p in short)
            self._log(b - 1, "alert", f"95% promise not met for {len(short)} of {sc.G} home groups on day {d + 1} "
                                      f"(lowest {worst:.1f}%): the evening limit left too little power")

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
        if res.ev > 0.5 and sc.eve[t]:
            acts.append(f"EV hub charging {res.ev:.0f} kW")
        elif sc.ev is not None and sc.eve[t] and mode in ("profit", "fair"):
            want = sc.ev_unmanaged()[t]
            if want - res.ev > 0.5:
                acts.append(f"EV charging moved out of peak ({want - res.ev:.0f} kW)")
        if res.di > 0.5:
            acts.append(f"battery discharging {res.di:.0f} kW")
        elif res.ch > 0.5:
            acts.append(f"battery charging {res.ch:.0f} kW")
        if mode in ("profit", "fair") and sc.eve[t] and res.imp >= sc.gridcap[t] - 0.05:
            acts.append(f"feeder import held at limit {sc.gridcap[t]:g} kW")
        if mode == "fallback":
            acts.append("local fallback: caps lifted, loads unmanaged, shortfall shared equally")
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
            sustainability=self.sustainability(),
            floor=self.floor_summary(),
        )

    def sustainability(self) -> dict:
        sc, up = self.sc, self.t
        sol = float(sc.solar[:up].sum() * DT)
        used = float(self.solar_used[:up].sum() * DT)
        out = dict(solar_kwh=sol, solar_used_kwh=used,
                   solar_used_pct=100.0 * used / sol if sol > 0 else 0.0,
                   # gross: all solar used on the feeder, not only what the controller adds.
                   # compare() adds the difference against no control.
                   co2_avoided_kg=used * CO2_KG_PER_KWH, co2_factor_kg_per_kwh=CO2_KG_PER_KWH,
                   solar_export_allowed=False,
                   battery_throughput_kwh=float((self.ch[:up] + self.di[:up]).sum() * DT),
                   simultaneous_charge_discharge_steps=int(((self.ch[:up] > 1e-3) & (self.di[:up] > 1e-3)).sum()),
                   ev_kwh_total=None, ev_kwh_solar_hours=None, ev_kwh_evening=None,
                   ev_kwh_evening_unmanaged=None, ev_need_met_worst_pct=None)
        if sc.ev is not None:
            tod = sc.tod[:up]
            solar_h = (tod >= SOLAR_H[0]) & (tod < SOLAR_H[1])
            ev = self.ev[:up]
            worst = 100.0
            for j, done in self.ctrl.ev_state:
                # the last night runs past the end of the run, so it is not judged
                if j.b <= up and j.b < sc.T and j.need > 0:
                    worst = min(worst, 100.0 * done / j.need)
            out.update(ev_kwh_total=float(ev.sum() * DT),
                       ev_kwh_solar_hours=float(ev[solar_h].sum() * DT),
                       ev_kwh_evening=float(ev[sc.eve[:up]].sum() * DT),
                       ev_kwh_evening_unmanaged=float(sc.ev_unmanaged()[:up][sc.eve[:up]].sum() * DT),
                       ev_need_met_worst_pct=worst)
        return out

    def floor_summary(self) -> dict:
        rows = self.floor_report
        short = [dict(day=r["day"], tier=r["tier"], pct=round(r["pct"], 1)) for r in rows if not r["met"]]
        return dict(floor_pct=FLOOR_PCT, group_days=len(rows), group_days_met=sum(r["met"] for r in rows),
                    worst_day_pct=min((r["pct"] for r in rows), default=100.0), shortfall=short[:40])

    def run_to_end(self):
        while not self.done:
            self._one()
        return self


def run(p: Params) -> Simulation:
    return Simulation(p).run_to_end()
