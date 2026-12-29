"""Feeder layer: one 11 kV feeder with many distribution transformers (DTs).

FeederFlex at feeder level does two things:
1. PREDICT (forecast.py): from home smart-meter data and the weather forecast, it
   predicts each transformer's evening load at noon, and warns which ones will overload.
2. SHARE: when the DISCOM gives the feeder an evening budget below demand, or a
   transformer is predicted to overload, it sets a power limit on each home's smart meter
   (an equal lifeline allowance for every home, plus a share of what is left), instead of
   switching whole transformers off in rotation.

Everything here is simulated. The controller only uses what a DISCOM can see: each smart
meter's past 15-minute total readings, the weather forecast, transformer ratings and the
feeder budget. It never sees how much of a home's load is basic (lights, fan, phone,
fridge); that hidden share is used only to score the result.

Homes are modelled one by one, so limits fail the way real meter load limiters fail.
A home that draws more than its limit trips. If it then switches heavy load off, it is dark
for `reconnect_min` minutes and keeps under its limit for the rest of the evening. If it
does not, the meter trips again and locks out (dark for the whole 15-minute step and the
next one, like Eskom's three tries then a 30-minute wait), and it gets another chance after.
By default a meter gets two limits: one for 15:00-18:00 (solar hours) and one for 18:00-23:00,
so the noon message can name tonight's limit. A home that kept under a limit can trip again
when a lower limit arrives. `cap_minutes` > 0 instead changes limits every that many minutes.

Policies compared on the same evenings and the same feeder budget:
  rotate   today's practice: whole transformers switched off in rotation, in blocks
           of `cut_minutes`, chosen from the noon forecast so the feeder fits its budget
  per_dt   meter limits, each transformer gets a budget in proportion to its forecast load
  feeder   meter limits, the feeder budget goes to every home's lifeline first, then the
           rest in proportion; warned transformers are held under their rating (FeederFlex)
  none     no budget enforced, nothing controlled (for overload-only cases)
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from . import forecast as FC
import os

from .scenario import DT, STEPS_PER_DAY, TIER_NAMES, build, find_solar_csv, load_public_solar

EVE0, EVE1 = 72, 92                  # 18:00-23:00 steps of a day (the warning's window)
SIM0, SIM1 = 60, 92                  # 15:00-23:00: shortage window, as solar fades
REL1 = 100                           # 23:00-01:00: limits lifted, deferred load returns
MIXES = [                            # homes per tier relative to the base scenario
    ("poorer area", dict(T1=1.6, T2=1.3, T3=0.7, T4=0.3)),
    ("mixed area", dict(T1=1.0, T2=1.0, T3=1.0, T4=1.0)),
    ("richer area", dict(T1=0.5, T2=0.8, T3=1.3, T4=1.8)),
]
# share of a home's load that rises per degree C above 33 C (fans, coolers, ACs): assumption
HEAT_PER_C = {"T1": 0.012, "T2": 0.018, "T3": 0.030, "T4": 0.050}
POLICIES = ("none", "rotate", "per_dt", "feeder")


@dataclass
class FeederParams:
    n_dt: int = 20
    days: int = 28
    train_days: int = 14
    seed: int = 7
    budget_frac: float | None = 0.6     # evening feeder budget, share of the typical feeder peak; None = no shortage
    cut_minutes: int = 60               # rotate: length of one cut block
    cap_minutes: int = 0                # 0: one limit 15:00-18:00 and one 18:00-23:00 (the noon message
                                        # can then name tonight's limit); else limits fixed for this many minutes
    lifeline_kw: float = 0.3            # equal allowance every home keeps, unless even that does not fit
    floor_rule: str = "equal"           # "equal": same lifeline for all; "own_history": each home's own typical
                                        # low evening draw from its meter (quantile floor_q of last week)
    floor_q: float = 0.25
    home_spread: float = 0.5            # lognormal sigma of home size within a group
    step_noise: float = 0.3             # lognormal sigma of each home's 15-min load
    response: float = 0.8               # share of tripped homes that then keep under their limit
    reconnect_min: float = 2.0          # minutes a home is dark after a trip it responds to (auto reconnect;
                                        # under 3 min it is a "short interruption" in MERC's 2021 rules)
    temp_fc_error: float = 1.2          # degrees C, noon weather forecast error
    rating_margin: tuple = (1.0, 1.2)   # DT rating as a multiple of its typical evening peak
    heat_shape: str = "linear"          # "linear" or "curved" heat effect in the synthetic data
    coverage: float = 1.0               # share of homes with a working smart meter (others: no data, no limit)
    unmetered_frac: float = 0.0         # extra DT load no meter sees (theft, unmetered), share of metered load
    solar_frac: float = 1.0             # substation solar plant, kWp per kW of typical evening feeder peak
    solar_start: str = "2020-04-15"     # PVGIS hourly output for Nashik 2020 from this date (real weather)
    intraday: bool = True               # re-scale the solar forecast every hour from the last hour
    peak_ratio: float = 1.0             # highest draw inside 15 min / 15-min mean, seen by the limiter (1 = mean only)
    storage_kwh: float = 0.0            # shared battery at the substation, charged only from solar 06:00-15:00
    storage_hours: float = 2.0          # its energy / power: 2 hours fits the short evening peak
    storage_eff: float = 0.9            # round trip
    dt_storage_kwh: float = 0.0         # battery at a transformer (own meter, shaves that transformer's peak)
    dt_storage_n: int = 0               # on this many most-overloaded transformers (0 = all of them)
    weather_persist: float = 0.0        # 0: each day's heat drawn on its own; e.g. 0.7: hot spells last days
    rebound_hours: float = 2.0          # deferred load comes back over this long after 23:00 (front-loaded)
    release_margin: float = 0.2         # staged release: extra share added to the forecast load before giving room
    release: str = "staged"             # after 23:00: "staged" (returning load held under DT ratings) or "instant"
    return_frac: float = 0.6            # share of deferred flexible energy that comes back after release
    shift_frac: float = 0.0             # FeederFlex only: share of each home's flexible 18:00-23:00 energy
                                        # moved to 15:00-18:00 (solar hours) after the noon message
    exempt_frac: float = 0.01           # homes on a medical-device register: never limited
    enrol_frac: float = 1.0             # no shortage: share of homes that signed the opt-in contract (only they are limited)
    audit: str = "feeder"               # forecast correction for load the home meters miss: "none"; "feeder": one
                                        # ratio from the 11 kV feeder meter at the substation; "dt": a ratio per DT
                                        # from a DT meter or energy audit


@dataclass
class Transformer:
    idx: int
    area: str
    tier: np.ndarray        # (H,) tier name per home
    crit: np.ndarray        # (H,) basic share per home: HIDDEN from the controller, used only to score
    load: np.ndarray        # (T, H) kW actual demand per home
    covered: np.ndarray     # (H,) home has a working smart meter
    unmetered: np.ndarray   # (T,) kW load on this DT that no meter sees
    exempt: np.ndarray = None   # (H,) home on the medical-device register: never limited
    enrolled: np.ndarray = None  # (H,) home signed up to the opt-in contract (all homes in a declared shortage)
    rating_kw: float = 0.0

    @property
    def limitable(self):
        return self.covered & ~self.exempt & self.enrolled

    def true_load(self):
        return self.load.sum(axis=1) + self.unmetered


@dataclass
class Feeder:
    p: FeederParams
    dts: list
    temp: np.ndarray        # (days,) actual daily max temperature, C
    temp_fc: np.ndarray     # (days,) noon forecast for the same day
    solar: np.ndarray = None    # (T,) kW from the substation solar plant
    extra: dict = field(default_factory=dict)

    @property
    def T(self):
        return self.p.days * STEPS_PER_DAY


def _heat_k(short, h, shape):
    if shape == "curved":
        return HEAT_PER_C[short] * h * h / 3.0          # same as linear at 3 C above base
    return HEAT_PER_C[short] * h


def build_feeder(p: FeederParams) -> Feeder:
    if p.heat_shape not in ("linear", "curved"):
        raise ValueError("heat_shape must be linear or curved")
    if p.audit not in ("none", "feeder", "dt"):
        raise ValueError("audit must be none, feeder or dt")
    if p.train_days < FC.LAG + 1 or p.days <= p.train_days:
        raise ValueError("need at least 8 training days and one test day")
    if p.release not in ("staged", "instant"):
        raise ValueError("release must be staged or instant")
    rng = np.random.default_rng(p.seed)
    days = p.days + 1                     # one extra day so the last evening's release can run past midnight
    # weather: hot season with some heat-wave days
    z = rng.normal(size=days)
    if p.weather_persist > 0:             # heat that carries over from day to day (AR(1)), same spread
        for d in range(1, days):
            z[d] = p.weather_persist * z[d - 1] + np.sqrt(1 - p.weather_persist ** 2) * z[d]
    temp = 34.0 + 2.0 * z
    heat = rng.random(days) < 0.25
    temp[heat] += rng.uniform(3, 6, heat.sum())
    temp_fc = temp + rng.normal(0, p.temp_fc_error, days)
    dayidx = np.repeat(np.arange(days), STEPS_PER_DAY)
    h = np.clip(temp[dayidx] - 33.0, 0, None)
    dts = []
    for i in range(p.n_dt):
        sc = build(seed=100 + i, days=days, solar_source="simulated", evening_cap_kw=999)
        area, mix = MIXES[i % len(MIXES)]
        tiers, crits, cols = [], [], []
        for g, grp in enumerate(sc.groups):
            short = grp["tier"].split()[0]
            n = max(1, int(round(grp["n_hh"] * mix[short])))
            per_home = sc.dem[:, g] / grp["n_hh"] * (1 + _heat_k(short, h, p.heat_shape))
            size = rng.lognormal(-0.5 * p.home_spread ** 2, p.home_spread, n)
            noise = rng.lognormal(-0.5 * p.step_noise ** 2, p.step_noise, (sc.T, n))
            cols.append(per_home[:, None] * size[None, :] * noise)
            tiers += [grp["tier"]] * n
            crits += [sc.crit[g]] * n
        load = np.concatenate(cols, axis=1)
        H = load.shape[1]
        covered = rng.random(H) < p.coverage
        unm = p.unmetered_frac * load.sum(axis=1) * rng.lognormal(-0.02, 0.2, sc.T)
        exempt = np.random.default_rng(p.seed * 1000 + i).random(H) < p.exempt_frac
        enrolled = (np.ones(H, bool) if p.budget_frac is not None or p.enrol_frac >= 1
                    else np.random.default_rng(p.seed * 2000 + i).random(H) < p.enrol_frac)
        dts.append(Transformer(i, area, np.array(tiers), np.array(crits), load, covered, unm, exempt, enrolled))
    f = Feeder(p, dts, temp, temp_fc)
    # ratings: typical evening peak over the training days times a margin
    for d in dts:
        pk = FC.evening_peaks(d.true_load(), p.days)[:p.train_days]
        d.rating_kw = float(np.median(pk) * rng.uniform(*p.rating_margin))
    ref = float(np.median(FC.evening_peaks(sum(d.true_load() for d in dts), p.days)[:p.train_days]))
    csv = find_solar_csv()
    if p.solar_frac > 0 and not csv:
        raise FileNotFoundError("solar_nashik_pvgis.csv not found (data/ folder); set solar_frac=0 to run without solar")
    if p.solar_frac > 0:
        per_kwp = load_public_solar(csv, days, start=p.solar_start)
        f.extra["solar_label"] = f"PVGIS hourly, Nashik, from {p.solar_start} (real weather), {os.path.basename(csv)}"
    else:
        per_kwp = np.zeros(days * STEPS_PER_DAY)
        f.extra["solar_label"] = "no solar"
    f.solar = p.solar_frac * ref * per_kwp
    f.extra["solar_kwp"] = p.solar_frac * ref
    return f


# --------------------------------------------------------------------- caps
def expected_draw(L, lifeline, c):
    """kW homes are expected to draw under limits max(c, lifeline) (homes keep under)."""
    return np.minimum(L, np.maximum(c, lifeline))


def home_floors(f, dt, d, fc):
    """Allowance each home keeps on evening d (kW, covered homes). Only meter data is used."""
    p = f.p
    H = dt.load.shape[1]
    if p.floor_rule == "equal":
        return np.full(H, float(p.lifeline_kw))
    if p.floor_rule != "own_history":
        raise ValueError("floor_rule must be equal or own_history")
    e = d if fc.get("frozen_from") is None else min(d, fc["frozen_from"])
    rows = np.concatenate([np.arange(x * STEPS_PER_DAY + EVE0, x * STEPS_PER_DAY + EVE1) for x in range(e - FC.LAG, e)])
    m = FC.metered(dt)[rows]
    return np.quantile(m, p.floor_q, axis=0)


def caps_for_budget(L, lifeline, budget, iters=30):
    """Per-home limits for one transformer and one block of steps.
    L: (k, H) forecast kW per step and home; budget: (k,) kW per step.
    One allowance c for every home on top of the equal lifeline, the largest that fits the
    budget in every step of the block. If even the lifelines do not fit, the lifeline is
    scaled down by the same share for everyone. Returns (H,) kW or None if no limit is needed."""
    L = np.atleast_2d(L)
    budget = np.atleast_1d(budget)
    if np.all(L.sum(axis=1) <= budget):
        return None
    fits = lambda lim: np.all(np.minimum(L, lim[None, :]).sum(axis=1) <= budget)
    base = np.broadcast_to(np.asarray(lifeline, float), (L.shape[1],)).copy()
    if not fits(base):
        lo, hi = 0.0, 1.0
        for _ in range(iters):
            mid = 0.5 * (lo + hi)
            lo, hi = (mid, hi) if fits(mid * base) else (lo, mid)
        return lo * base
    lo, hi = 0.0, float(L.max())
    for _ in range(iters):
        mid = 0.5 * (lo + hi)
        lo, hi = (mid, hi) if fits(np.maximum(mid, base)) else (lo, mid)
    return np.maximum(lo, base)


def meter_step(L, b, cap, state, rng, response, dark_frac, spike=1.0):
    """One 15-minute step of real meters under per-home limits `cap`.
    state: dict of per-home arrays 'compliant' (bool) and 'locked' (steps of lockout left).
    spike: highest draw inside the 15 minutes as a multiple of the 15-minute mean (start-up
    of fridges, coolers and pumps); a real limiter acts on that, not on the mean.
    Returns served kW, basic kW served, dark minutes, trips (count)."""
    comp, locked = state["compliant"], state["locked"]
    served = np.where(L > cap, np.minimum(L, cap), L)
    # a compliant home keeps its draw under the cap by switching heavy load off; it still
    # trips if its basic load alone is above the cap
    over = np.where(comp, b * spike > cap, L * spike > cap)
    is_locked = locked > 0
    trip = over & ~is_locked
    responds = trip & (comp | (rng.random(L.shape) < response))
    fails = trip & ~responds
    # basic served: under the cap the home keeps basic first
    basic = np.minimum(b, served)
    dark = np.zeros_like(L)
    # responding trip: dark for the reconnect delay, then under the cap
    served = np.where(responds, served * (1 - dark_frac), served)
    basic = np.where(responds, basic * (1 - dark_frac), basic)
    dark = np.where(responds, dark_frac * 15.0, dark)
    # failing trip or lockout: dark the whole step
    out = fails | is_locked
    served = np.where(out, 0.0, served)
    basic = np.where(out, 0.0, basic)
    dark = np.where(out, 15.0, dark)
    trips = np.where(fails, 3, trip.astype(int))           # three tries, then lockout
    comp |= responds
    state["locked"] = np.where(fails, 1, np.maximum(locked - 1, 0))
    return served, basic, dark, trips


# ------------------------------------------------------------------ simulate
def solar_series(f):
    """Actual output of the substation solar plant, kW, for every step (incl. the extra day)."""
    return f.solar


def thermal(load_kw, rating_kw, amb_c, x=0.8, y=1.6, R=6.0, top_rise=35.0, hs_grad=13.0, tau_o=180.0):
    """IEC 60076-7 style hot-spot model at 15-minute steps for one transformer.
    Ratings and rises follow IS 1180 (top oil 35 K, winding 40 K): at rated load and the 50 C
    design ambient the hot spot is 98 C. Returns hot-spot C per step and ageing in equivalent
    hours (relative ageing V = 2^((hot spot - 98)/6))."""
    K = load_kw / rating_kw
    d_oil = top_rise * ((1 + R * K ** 2) / (1 + R)) ** x
    th_o = amb_c[0] + d_oil[0]
    hs = np.zeros_like(K)
    a = 1 - np.exp(-15.0 / tau_o)
    for j in range(len(K)):
        th_o += (amb_c[j] + d_oil[j] - th_o) * a
        hs[j] = th_o + hs_grad * K[j] ** y
    ageing_h = float((2.0 ** ((hs - 98.0) / 6.0)).sum() * 0.25)
    return hs, ageing_h


# Losses and voltage of one transformer's LV network, fitted by scripts/fit_lv.py from the 3-phase load
# flow of lv_check.py (assumed network: 100 kVA, three 400 m overhead feeders, phases 40/33/27 %, pf 0.95),
# scaled to each transformer's rating. Modelled, not measured.
_LV_LOSS = (4.822e-04, -8.719e-03, 3.652e-01)        # kW of losses at P kW on the 100 kVA network
_LV_VMIN = (-8.520e-07, -7.055e-04, 1.043e+00)       # lowest LV voltage, pu, at P kW
_LV_BASE_KW = 95.0                                    # 100 kVA at pf 0.95


def lv_losses_and_voltage(load_kw: np.ndarray, rating_kw: float):
    """(losses kW, lowest voltage pu) per step for one transformer and its LV lines."""
    x = np.asarray(load_kw) / rating_kw * _LV_BASE_KW
    loss = np.polyval(_LV_LOSS, x) * rating_kw / _LV_BASE_KW
    loss = np.where(np.asarray(load_kw) > 1e-6, loss, 0.0)      # a switched-off transformer has no losses
    v = np.polyval(_LV_VMIN, x)
    return loss, v


def _waterfill(short_kw: np.ndarray, target_kw_steps: float, cap_kw: float) -> np.ndarray:
    """Battery discharge plan: in proportion to the forecast shortfall, at most cap_kw, adding up to
    target_kw_steps (kW x steps). Uses less if the forecast shortfall is smaller than the battery."""
    full = np.minimum(short_kw, cap_kw)
    if full.sum() <= target_kw_steps or target_kw_steps <= 0:
        return full if target_kw_steps > 0 else np.zeros_like(short_kw)
    lo, hi = 0.0, 1.0
    for _ in range(50):
        mid = 0.5 * (lo + hi)
        lo, hi = (mid, hi) if np.minimum(mid * short_kw, cap_kw).sum() < target_kw_steps else (lo, mid)
    return np.minimum(hi * short_kw, cap_kw)


def simulate(f: Feeder, policy: str, fc: dict | None = None) -> dict:
    """Run the test days from 15:00 to 01:00 under one policy. The shortage window is
    15:00-23:00: the feeder gets a fixed grid allocation plus whatever the substation solar
    plant produces. After 23:00 the shortage ends, limits are lifted (all at once, or step by
    step from the forecast for FeederFlex) and part of the deferred load comes back.
    fc: forecasts from forecast.make_forecasts (computed once and shared between policies)."""
    if policy not in POLICIES:
        raise ValueError(policy)
    p = f.p
    rng = np.random.default_rng(p.seed + 99)
    fc = fc or FC.make_forecasts(f)
    n = len(f.dts)
    H = [d.load.shape[1] for d in f.dts]
    ratings = np.array([dt.rating_kw for dt in f.dts])
    ref_peak = fc["feeder_ref_peak"]
    grid_kw = None if p.budget_frac is None else p.budget_frac * ref_peak
    block = max(1, p.cut_minutes // 15)
    cblock = max(1, p.cap_minutes // 15)
    test_days = list(range(p.train_days, p.days))
    nd = len(test_days)
    W, R_ = SIM1 - SIM0, REL1 - SIM1                    # steps in shortage window, release window
    unmet_basic = [np.zeros(h) for h in H]
    dark_min = [np.zeros(h) for h in H]
    trips = [np.zeros(h) for h in H]
    changes = [np.zeros(h) for h in H]
    dark_by_hour = np.zeros((SIM1 - SIM0) // 4)
    deferred_tot = 0.0
    rebound_tot = 0.0
    waiting_tot = 0.0
    dt_load = np.zeros((n, nd * W))
    dt_load_after = np.zeros((n, nd * R_))
    feeder_served, feeder_budget, feeder_after = [], [], []
    solar_used = 0.0
    solar_all = 0.0
    hot_peak = np.zeros(n)
    ageing_h = 0.0
    loss_kwh = 0.0
    loss_energy_kwh = 0.0
    v_low = 1.1
    v_low_min = 0.0
    st_in = st_out = 0.0
    st_charge_prof = np.zeros(SIM0 - 24)               # average kW charging 06:00-15:00
    st_out_prof = np.zeros(W)                          # average kW discharging 15:00-23:00
    dtb_used = 0.0
    dem_all = sum(dt.true_load() for dt in f.dts)
    st_p = p.storage_kwh / max(p.storage_hours, 0.25)
    dtb_p = p.dt_storage_kwh / 2.5
    if p.dt_storage_kwh > 0:
        over_train = np.array([(FC.evening_peaks(dt.true_load(), p.days)[:p.train_days] > dt.rating_kw).sum()
                               for dt in f.dts])
        k_ = n if p.dt_storage_n <= 0 else min(p.dt_storage_n, n)
        has_dtb = np.zeros(n, bool)
        has_dtb[np.argsort(-over_train, kind="stable")[:k_]] = True
    else:
        has_dtb = np.zeros(n, bool)
    sol = f.solar
    ptr = 0
    col = 0
    cola = 0
    capping = policy in ("per_dt", "feeder")
    for d in test_days:
        base = d * STEPS_PER_DAY
        floors = [home_floors(f, dt, d, fc) for dt in f.dts] if capping else None
        off = np.zeros(n, bool)
        state = [dict(compliant=np.zeros(h, bool), locked=np.zeros(h, int)) for h in H]
        caps = [np.full(h, np.inf) for h in H]
        prev = [np.full(h, np.inf) for h in H]
        defer_home = [np.zeros(h) for h in H]
        # noon solar forecast: yesterday's output at the same step; re-scaled every hour
        # from the last hour's actual output (both are things a DISCOM sees)
        sol_fc = sol[base - STEPS_PER_DAY:base].copy()
        scale = 1.0
        # shared battery: charged 06:00-15:00 only from solar the feeder does not need, then planned at
        # noon against the forecast evening shortfall (the controller knows its own battery)
        plan = np.zeros(W)
        if p.storage_kwh > 0 and grid_kw is not None:
            ch = slice(base + 24, base + SIM0)
            surplus = np.maximum(sol[ch] - np.maximum(dem_all[ch] - grid_kw, 0), 0)
            e_in = min(p.storage_kwh, float(np.minimum(surplus, st_p).sum() * DT))
            short = np.maximum(fc["peak_factor"] * fc["dt_step"][:, base + SIM0:base + SIM1].sum(axis=0)
                               - (grid_kw + sol_fc[SIM0:SIM1]), 0)
            plan = _waterfill(short, e_in * p.storage_eff / DT, st_p)
            chk = np.minimum(surplus, st_p)
            st_charge_prof += chk * (e_in / max(float(chk.sum() * DT), 1e-9))
            st_out_prof += plan
            st_in += e_in
            st_out += float(plan.sum() * DT)
        dtb_soc = np.where(has_dtb, p.dt_storage_kwh, 0.0)   # recharged 09:00-15:00 from solar hours
        loads_day = [np.zeros(W + R_) for _ in range(n)]
        shifting = policy == "feeder" and p.shift_frac > 0 and grid_kw is not None
        if shifting:     # energy each home moves out of the evening into 15:00-18:00 (kWh)
            ev = slice(base + EVE0, base + EVE1)
            moved = [p.shift_frac * (dt.load[ev] * (1 - dt.crit)[None, :]).sum(axis=0) * DT for dt in f.dts]
        for k in range(SIM0, SIM1):
            t = base + k
            if (k - SIM0) % 4 == 0 and k > SIM0 and p.intraday:
                a_ = sol[t - 4:t].sum()
                f_ = sol_fc[k - 4:k].sum()
                scale = float(np.clip(a_ / f_, 0, 2)) if f_ > 1e-6 else 1.0
            bud_fc = lambda kk: (None if grid_kw is None else grid_kw + scale * sol_fc[np.array(kk) - base]
                                 + plan[np.array(kk) - base - SIM0])
            if policy == "rotate" and grid_kw is not None and (k - SIM0) % block == 0:
                kk = list(range(t, min(t + block, base + SIM1)))
                need = fc["dt_step"][:, kk]
                bmin = bud_fc(kk)
                off[:] = False
                j = ptr
                while (need[~off].sum(axis=0) > bmin).any() and off.sum() < n:
                    off[j % n] = True
                    j += 1
                ptr = j % n if off.any() else ptr
            if p.cap_minutes == 0:          # two limits: afternoon 15:00-18:00 and evening 18:00-23:00
                new_block = k in (SIM0, EVE0)
                blk_end = base + (EVE0 if k < EVE0 else SIM1)
            else:
                new_block = (k - SIM0) % cblock == 0
                blk_end = min(t + cblock, base + SIM1)
            if capping and new_block:
                kk = list(range(t, blk_end))
                Fdt = fc["dt_step"][:, kk]
                Uns = fc["dt_unlimited_step"][:, kk] + np.array([
                    (fc["home_step"][i][kk] * ~f.dts[i].limitable[None, :]).sum(axis=1) for i in range(n)])
                s = np.full(Fdt.shape, np.inf)
                if grid_kw is not None:
                    budget = bud_fc(kk)[None, :]
                    if policy == "per_dt":
                        s = budget * Fdt / np.maximum(Fdt.sum(axis=0, keepdims=True), 1e-9)
                    else:
                        need = np.array([(np.minimum(fc["home_step"][i][kk], floors[i][None, :])
                                          * f.dts[i].limitable[None, :]).sum(axis=1) for i in range(n)]) + Uns
                        tot = need.sum(axis=0, keepdims=True)
                        rest = np.maximum(Fdt - need, 0)
                        s = np.where(budget >= tot,
                                     need + (budget - tot) * rest / np.maximum(rest.sum(axis=0, keepdims=True), 1e-9),
                                     need * budget / np.maximum(tot, 1e-9))
                if policy == "feeder":
                    # the same test as the noon warning: the forecast times its peak factor must stay
                    # under (1 - e) x rating, so the warned transformers are the ones that get limits
                    s = np.minimum(s, ratings[:, None] * (1 - fc["train_error"]) / fc["peak_factor"])
                for i, dt in enumerate(f.dts):
                    lim = dt.limitable
                    c = caps_for_budget(fc["home_step"][i][kk][:, lim], floors[i][lim], s[i] - Uns[i])
                    cap = np.full(H[i], np.inf)
                    if c is not None:
                        cap[lim] = c
                    caps[i] = cap
            tot = 0.0
            for i, dt in enumerate(f.dts):
                L = dt.load[t]
                b = L * dt.crit
                if shifting:
                    if EVE0 <= k < EVE1:
                        L = L - p.shift_frac * L * (1 - dt.crit)
                    elif k < EVE0:
                        L = L + moved[i] / ((EVE0 - SIM0) * DT)
                unm = dt.unmetered[t]
                tr = 0
                if policy == "rotate" and off[i]:
                    served, basic = np.zeros_like(L), np.zeros_like(L)
                    dm = np.where(L > 1e-9, 15.0, 0.0)
                    unm = 0.0
                elif capping and np.isfinite(caps[i]).any():
                    # a home that kept under its old limit may be over a lower new one: it can trip again
                    state[i]["compliant"] &= ~(caps[i] < prev[i] - 1e-9)
                    served, basic, dm, tr = meter_step(L, b, caps[i], state[i], rng, p.response, p.reconnect_min / 15,
                                                        spike=1.0 if p.peak_ratio <= 1 else p.peak_ratio * rng.lognormal(0, 0.15, L.shape))
                else:
                    served, basic, dm = L, b, np.zeros_like(L)
                if capping:
                    changes[i] += (caps[i] != prev[i]) & np.isfinite(caps[i])
                    prev[i] = caps[i].copy()
                unmet_basic[i] += (b - basic) * DT
                flex_def = np.maximum(L - served - (b - basic), 0) * DT
                defer_home[i] += flex_def
                deferred_tot += float(flex_def.sum())
                dark_min[i] += dm
                dark_by_hour[(k - SIM0) // 4] += float(dm.sum())
                trips[i] += tr
                dt_load[i, col] = served.sum() + unm
                if has_dtb[i] and k >= EVE0 and dtb_soc[i] > 0:
                    # the transformer's own battery shaves its load to 95% of rating (it has its own meter)
                    x = min(max(dt_load[i, col] - 0.95 * ratings[i], 0.0), dtb_p, dtb_soc[i] / DT)
                    dt_load[i, col] -= x
                    dtb_soc[i] -= x * DT
                    dtb_used += x * DT
                loads_day[i][k - SIM0] = dt_load[i, col]
                tot += dt_load[i, col]
            bud_act = None if grid_kw is None else grid_kw + sol[t] + plan[k - SIM0]
            feeder_served.append(tot)
            feeder_budget.append(np.nan if bud_act is None else bud_act)
            solar_used += min(sol[t], tot) * DT
            solar_all += sol[t] * DT
            col += 1
        # ---- after 23:00: the shortage ends and part of the deferred load comes back.
        # "instant": every limit lifts at 23:00 and the returning load arrives over the next hour
        # (heavy appliances switched back on). "staged" (FeederFlex): every 15 minutes limits are
        # raised only as far as the transformer's forecast load leaves room under its rating;
        # returning load waits its turn. The actual load can still go over if the forecast is low.
        staged = policy == "feeder" and p.release == "staged"
        nq = max(1, int(round(p.rebound_hours * 4)))
        rb_w = np.arange(nq, 0, -1, dtype=float)
        rb_w /= rb_w.sum()                               # returning energy, front-loaded over rebound_hours
        want = np.zeros((n, R_ + nq))                    # kW of returning load wanted per DT and step
        for i in range(n):
            e = p.return_frac * float(defer_home[i].sum())
            rebound_tot += e
            for q in range(nq):
                want[i, q] += e * rb_w[q] / DT
        carry = np.zeros(n)
        for r in range(R_):
            t = base + SIM1 + r
            tot = 0.0
            for i, dt in enumerate(f.dts):
                basek = dt.load[t].sum() + dt.unmetered[t]
                q = want[i, r] + carry[i]
                if staged:
                    # the controller does not see the live load: it uses the noon forecast of this
                    # transformer at this step (as for the evening limits), so it can still be wrong
                    room = max(ratings[i] * (1 - fc["train_error"])
                               - fc["peak_factor"] * fc["dt_step"][i, t] * (1 + p.release_margin), 0.0)
                    got = min(q, room)
                else:
                    got = q
                carry[i] = q - got
                dt_load_after[i, cola] = basek + got
                loads_day[i][W + r] = dt_load_after[i, cola]
                tot += dt_load_after[i, cola]
            feeder_after.append(tot)
            cola += 1
        waiting_tot += float(carry.sum()) * DT
        # transformer heating over 15:00-01:00; ambient falls about 1 C an hour from the day's maximum
        amb = f.temp[d] - np.arange(W + R_) * 0.25
        for i in range(n):
            hs, ah = thermal(loads_day[i], ratings[i], amb)
            hot_peak[i] = max(hot_peak[i], hs.max())
            ageing_h += ah
            lk, vv = lv_losses_and_voltage(loads_day[i], ratings[i])
            loss_kwh += float(lk.sum() * DT)
            loss_energy_kwh += float(loads_day[i].sum() * DT)
            on = loads_day[i] > 1e-6
            if on.any():
                v_low = min(v_low, float(vv[on].min()))
            v_low_min += float(((vv < 0.94) & on).sum() * 15)
    fs = np.array(feeder_served)
    fb = np.array(feeder_budget)
    out = _report(f, policy, unmet_basic, dark_min, trips, changes, dt_load, fs, fb, nd)
    over_after = dt_load_after > ratings[:, None]
    out.update(
        dark_by_hour_min=[float(x / sum(H) / nd) for x in dark_by_hour],
        hours=[f"{(SIM0 // 4) + j:02d}:00" for j in range(len(dark_by_hour))],
        deferred_flex_kwh_per_evening=float(deferred_tot / nd),
        rebound_kwh_per_evening=float(rebound_tot / nd),
        after23=dict(
            release="staged" if (policy == "feeder" and p.release == "staged") else "all at once",
            still_waiting_kwh_at_01=float(waiting_tot / nd),
            feeder_peak_pct=float(np.max(feeder_after) / ref_peak * 100),
            dt_overload_min=float(over_after.sum() * 15 / nd),
            dt_peak_load_pct=float((dt_load_after / ratings[:, None]).max() * 100),
            ),
        solar=dict(used_kwh_per_evening=float(solar_used / nd), produced_kwh_per_evening=float(solar_all / nd)),
        thermal=dict(peak_hot_spot_c=float(hot_peak.max()), dts_over_98c=int((hot_peak > 98).sum()),
                     ageing_eq_hours_per_evening=float(ageing_h / nd)),
        lv=dict(losses_kwh_per_evening=float(loss_kwh / nd),
                losses_pct_of_energy=float(100 * loss_kwh / max(loss_energy_kwh, 1e-9)),
                lowest_voltage_pu=float(v_low), minutes_below_094_pu=float(v_low_min / nd),
                note="modelled: assumed LV network fitted from a 3-phase load flow, 15:00-01:00, all transformers"),
        storage=dict(substation_kwh=p.storage_kwh, charged_from_solar_kwh_per_evening=float(st_in / nd),
                     discharged_kwh_per_evening=float(st_out / nd),
                     transformer_batteries=int(has_dtb.sum()), transformer_battery_kwh=p.dt_storage_kwh,
                     transformer_battery_used_kwh_per_evening=float(dtb_used / nd),
                     charge_kw_0600_1500=[float(x / nd) for x in st_charge_prof],
                     discharge_kw_1500_2300=[float(x / nd) for x in st_out_prof]),
    )
    return out


def _report(f, policy, unmet_basic, dark_min, trips, changes, dt_load, feeder_served, feeder_budget, n_days):
    eve = np.zeros(f.dts[0].load.shape[0], bool)          # basic load is counted in minutes of the
    for d in range(f.p.train_days, f.p.days):             # tier's mean basic draw over 18:00-23:00
        eve[d * STEPS_PER_DAY + EVE0:d * STEPS_PER_DAY + EVE1] = True
    tiers = {}
    for tier in TIER_NAMES:
        hh = kwh = basic_kw = dark = tr = chg = 0.0
        for i, dt in enumerate(f.dts):
            m = dt.tier == tier
            hh += m.sum()
            kwh += unmet_basic[i][m].sum()
            dark += dark_min[i][m].sum()
            tr += trips[i][m].sum()
            chg += changes[i][m].sum()
            basic_kw += (dt.load[eve][:, m] * dt.crit[m]).sum() / eve.sum()
        if hh == 0:
            tiers[tier] = dict(homes=0, dark_min=0.0, total_dark_min=0.0, trips_per_evening=0.0,
                               limit_changes_per_evening=0.0)
            continue
        mean_basic = basic_kw / hh
        tiers[tier] = dict(
            homes=int(hh),
            dark_min=float(kwh / hh / mean_basic * 60 / n_days),
            total_dark_min=float(dark / hh / n_days),
            trips_per_evening=float(tr / hh / n_days),
            limit_changes_per_evening=float(chg / hh / n_days),
        )
    all_dark = np.concatenate(dark_min) / n_days
    exempt = np.concatenate([dt.exempt for dt in f.dts])
    ratings = np.array([dt.rating_kw for dt in f.dts])
    over = dt_load > ratings[:, None]
    severe = dt_load > 1.2 * ratings[:, None]
    areas = {}
    for name, _ in MIXES:
        ids = [i for i, dt in enumerate(f.dts) if dt.area == name]
        hh = sum(len(f.dts[i].tier) for i in ids)
        areas[name] = dict(
            transformers=len(ids),
            total_dark_min=float(sum(dark_min[i].sum() for i in ids) / hh / n_days) if hh else 0.0)
    has_b = np.isfinite(feeder_budget)
    viol = float(np.maximum(feeder_served[has_b] - feeder_budget[has_b], 0).sum() * DT) if has_b.any() else 0.0
    per_tx = [dict(idx=i, dark_min=float(dark_min[i].mean() / n_days),
                   overload_min=float(over[i].sum() * 15 / n_days),
                   peak_load_pct=float(dt_load[i].max() / ratings[i] * 100))
              for i in range(len(f.dts))]
    return dict(policy=policy, tiers=tiers, areas=areas, transformers=per_tx,
                worst_home_dark_min=float(all_dark.max()),
                homes_dark_over_30_min_pct=float((all_dark > 30).mean() * 100),
                exempt_homes=int(exempt.sum()),
                exempt_homes_dark_min=float(all_dark[exempt].mean()) if exempt.any() else 0.0,
                dt_overload_min=float(over.sum() * 15 / n_days),
                dt_severe_overload_min=float(severe.sum() * 15 / n_days),
                dt_peak_load_pct=float((dt_load / ratings[:, None]).max() * 100),
                budget_kw=None if not has_b.any() else float(np.nanmin(feeder_budget)),
                budget_over_kwh=viol,
                feeder_served_kwh=float(feeder_served.sum() * DT),
                evenings=n_days)


POLICY_LABEL = {
    "none": "No control",
    "rotate": "Rotating transformer cuts (today)",
    "per_dt": "Meter limits, budget split per transformer",
    "feeder": "FeederFlex: feeder-wide fair sharing",
}


def compare(p: FeederParams | None = None, policies=None) -> dict:
    p = p or FeederParams()
    f = build_feeder(p)
    fc_warn = FC.make_forecasts(f)                       # rolling history: valid when evenings are not limited
    # during a shortage the last week's meters show limited, not true, demand, so the
    # controller forecasts from the last unconstrained week before the shortage
    fc = FC.make_forecasts(f, frozen_from=p.train_days) if p.budget_frac is not None else fc_warn
    pols = policies or (("rotate", "per_dt", "feeder") if p.budget_frac is not None else ("none", "feeder"))
    out = {pol: simulate(f, pol, fc) for pol in pols}
    if "feeder" in out and p.release == "staged" and p.budget_frac is not None:
        from dataclasses import replace
        f.p = replace(p, release="instant")
        out["feeder"]["after23_if_instant"] = simulate(f, "feeder", fc)["after23"]
        f.p = p
    test = range(p.train_days, p.days)
    dem = sum(dt.true_load() for dt in f.dts)
    prof = lambda x: [float(np.mean([x[d * STEPS_PER_DAY + k] for d in test])) for k in range(24, REL1)]
    profile = dict(start="06:00", step_min=15, demand_kw=prof(dem), solar_kw=prof(f.solar),
                   grid_kw=None if p.budget_frac is None else p.budget_frac * fc["feeder_ref_peak"])
    src = out.get("feeder") or next(iter(out.values()))
    if p.storage_kwh > 0 and p.budget_frac is not None:
        z = [0.0] * (REL1 - 24)
        chg, dis = list(z), list(z)
        for j, v in enumerate(src["storage"]["charge_kw_0600_1500"]):
            chg[j] = v
        for j, v in enumerate(src["storage"]["discharge_kw_1500_2300"]):
            dis[SIM0 - 24 + j] = v
        profile.update(battery_charge_kw=chg, battery_discharge_kw=dis)
    sol_day = f.solar[:p.days * STEPS_PER_DAY].reshape(p.days, STEPS_PER_DAY)
    return dict(params=dict(p.__dict__), labels=POLICY_LABEL, synthetic=True,
                solar=dict(label=f.extra["solar_label"], plant_kwp=round(f.extra["solar_kwp"]),
                           daily_kwh=[round(float(x) * DT) for x in sol_day[p.train_days:].sum(axis=1)]),
                profile=profile,
                homes=int(sum(len(d.tier) for d in f.dts)),
                transformers=[dict(idx=d.idx, area=d.area, homes=int(len(d.tier)), rating_kw=round(d.rating_kw, 1))
                              for d in f.dts],
                policies=out, warning=FC.evaluate_warning(f, fc_warn))
