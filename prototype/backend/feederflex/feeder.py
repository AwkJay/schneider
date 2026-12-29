"""Feeder layer: one 11 kV feeder with many distribution transformers (DTs).

FeederFlex at feeder level does two things:
1. PREDICT (forecast.py): from home smart-meter data and the weather forecast, it
   predicts each transformer's evening load at noon, and warns which ones will overload.
2. SHARE: when the DISCOM gives the feeder an evening budget below demand, or a
   transformer is predicted to overload, it sets a power cap on each home's smart meter
   so that basic load (lights, fan, phone, fridge) is served before heavy appliances,
   instead of switching whole transformers off in rotation.

Everything here is simulated. Homes are modelled one by one, so caps can fail the way
real meter load limiters fail: a home that draws more than its cap trips; most homes
then switch off the heavy appliance and reconnect, some stay dark for that 15 minutes.

Policies compared on the same evenings and the same feeder budget:
  rotate   today's practice: whole transformers switched off in rotation, in blocks
           of `cut_minutes`, chosen from the noon forecast so the feeder fits its budget
  per_dt   meter caps, each transformer gets a budget in proportion to its forecast load
  feeder   meter caps, the feeder budget goes to every home's basic load first, then
           flexible load in proportion; no transformer above its rating (FeederFlex)
  none     no budget enforced, nothing controlled (for overload-only cases)
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from . import forecast as FC
from .scenario import DT, STEPS_PER_DAY, TIER_NAMES, build

EVE0, EVE1 = 72, 92                  # 18:00-23:00 steps of a day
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
    home_spread: float = 0.5            # lognormal sigma of home size within a group
    step_noise: float = 0.3             # lognormal sigma of each home's 15-min load
    response: float = 0.8               # share of tripped homes that then keep under their cap
    reconnect_min: float = 5.0          # minutes a home is dark after its meter trips
    temp_fc_error: float = 1.2          # degrees C, noon weather forecast error
    rating_margin: tuple = (1.0, 1.2)   # DT rating as a multiple of its typical evening peak


@dataclass
class Transformer:
    idx: int
    area: str
    tier: np.ndarray        # (H,) tier name per home
    crit: np.ndarray        # (H,) basic share per home
    load: np.ndarray        # (T, H) kW actual demand per home (meter data)
    rating_kw: float = 0.0


@dataclass
class Feeder:
    p: FeederParams
    dts: list
    temp: np.ndarray        # (days,) actual daily max temperature, C
    temp_fc: np.ndarray     # (days,) noon forecast for the same day
    extra: dict = field(default_factory=dict)

    @property
    def T(self):
        return self.p.days * STEPS_PER_DAY


def build_feeder(p: FeederParams) -> Feeder:
    rng = np.random.default_rng(p.seed)
    days = p.days
    # weather: hot season with some heat-wave days
    temp = 34.0 + 2.0 * rng.normal(size=days)
    heat = rng.random(days) < 0.25
    temp[heat] += rng.uniform(3, 6, heat.sum())
    temp_fc = temp + rng.normal(0, p.temp_fc_error, days)
    dayidx = np.repeat(np.arange(days), STEPS_PER_DAY)
    dts = []
    for i in range(p.n_dt):
        sc = build(seed=100 + i, days=days, solar_source="simulated", evening_cap_kw=999)
        area, mix = MIXES[i % len(MIXES)]
        tiers, crits, cols = [], [], []
        for g, grp in enumerate(sc.groups):
            short = grp["tier"].split()[0]
            n = max(1, int(round(grp["n_hh"] * mix[short])))
            per_home = sc.dem[:, g] / grp["n_hh"]               # kW of an average home of this group
            k = HEAT_PER_C[short] * np.clip(temp[dayidx] - 33.0, 0, None)
            per_home = per_home * (1 + k)
            size = rng.lognormal(-0.5 * p.home_spread ** 2, p.home_spread, n)
            noise = rng.lognormal(-0.5 * p.step_noise ** 2, p.step_noise, (sc.T, n))
            cols.append(per_home[:, None] * size[None, :] * noise)
            tiers += [grp["tier"]] * n
            crits += [sc.crit[g]] * n
        load = np.concatenate(cols, axis=1)
        dts.append(Transformer(i, area, np.array(tiers), np.array(crits), load))
    f = Feeder(p, dts, temp, temp_fc)
    # ratings: typical evening peak over the training days times a margin
    for d in dts:
        pk = FC.evening_peaks(d.load.sum(axis=1), p.days)[:p.train_days]
        d.rating_kw = float(np.median(pk) * rng.uniform(*p.rating_margin))
    return f


# --------------------------------------------------------------------- caps
def basic_floor(dt, d, lag=7, q=0.9):
    """Each home's guaranteed allowance (kW) for evening d: its own 90th-percentile basic
    draw over the evenings of the last week. In a real roll-out this would be a fixed
    lifeline allowance agreed with the regulator (for example 300 to 500 W)."""
    rows = np.concatenate([np.arange(e * STEPS_PER_DAY + EVE0, e * STEPS_PER_DAY + EVE1)
                           for e in range(d - lag, d)])
    return np.quantile(dt.load[rows] * dt.crit[None, :], q, axis=0)


def home_caps(floor, c):
    """Per-home cap: the transformer-wide allowance c, never below the home's floor."""
    return np.maximum(c, floor)


def expected_served(L, floor, c):
    """kW a group of homes is expected to draw under allowance c (homes keep under cap)."""
    return np.minimum(L, home_caps(floor, c))


def cap_for_budget(L, floor, budget, iters=30):
    """Per-home caps (kW) for one transformer and step whose expected draw fits the
    budget: one allowance c for every home, never below its floor. If even the floors
    do not fit, every floor is scaled down by the same share. None if no cap is needed."""
    if L.sum() <= budget:
        return None
    if expected_served(L, floor, 0.0).sum() > budget:
        lo, hi = 0.0, 1.0
        for _ in range(iters):
            mid = 0.5 * (lo + hi)
            if np.minimum(L, mid * floor).sum() <= budget:
                lo = mid
            else:
                hi = mid
        return lo * floor
    lo, hi = 0.0, float(L.max())
    for _ in range(iters):
        mid = 0.5 * (lo + hi)
        if expected_served(L, floor, mid).sum() <= budget:
            lo = mid
        else:
            hi = mid
    return home_caps(floor, lo)


def meter_step(L, b, cap, compliant, rng, response, dark_frac):
    """One 15-minute step of real meters under per-home caps.
    A compliant home has switched its heavy appliance off and keeps under the cap.
    A home that goes over trips: dark for this step; afterwards a share `response`
    of tripped homes stay under the cap (become compliant), the rest try again.
    A trip costs `dark_frac` of the step (meter reconnect delay) with nothing served.
    Returns served kW, trip mask, and updates `compliant` in place."""
    over = L > cap
    trip = over & ~(compliant & (b <= cap))
    served = np.where(over, np.minimum(L, cap), L) * np.where(trip, 1 - dark_frac, 1.0)
    compliant |= trip & (rng.random(L.shape) < response)
    return served, trip


# ------------------------------------------------------------------ simulate
def simulate(f: Feeder, policy: str, fc: dict | None = None) -> dict:
    """Run the test days' evenings under one policy. fc: forecasts from
    forecast.make_forecasts (computed once and shared between policies)."""
    if policy not in POLICIES:
        raise ValueError(policy)
    p = f.p
    rng = np.random.default_rng(p.seed + 99)
    fc = fc or FC.make_forecasts(f)
    n = len(f.dts)
    H = [d.load.shape[1] for d in f.dts]
    ref_peak = fc["feeder_ref_peak"]
    budget = None if p.budget_frac is None else p.budget_frac * ref_peak
    block = max(1, p.cut_minutes // 15)
    test_days = range(p.train_days, p.days)
    # results
    unmet_basic = [np.zeros(h) for h in H]          # kWh
    dark_min = [np.zeros(h) for h in H]             # minutes with nothing served
    trips = [np.zeros(h) for h in H]
    dt_load = np.zeros((n, len(test_days) * (EVE1 - EVE0)))
    feeder_served = []
    ptr = 0
    col = 0
    for d in test_days:
        off = np.zeros(n, bool)
        compliant = [np.zeros(h, bool) for h in H]      # reset every evening
        floors = [basic_floor(dt, d) for dt in f.dts] if policy in ("per_dt", "feeder") else None
        for k in range(EVE0, EVE1):
            t = d * STEPS_PER_DAY + k
            Fdt = fc["dt_step"][:, t]                    # forecast kW per DT
            if policy == "rotate" and budget is not None and (k - EVE0) % block == 0:
                # choose transformers to switch off for this block from the forecast
                kk = range(t, min(t + block, d * STEPS_PER_DAY + EVE1))
                need = fc["dt_step"][:, list(kk)].max(axis=1)
                off[:] = False
                j = ptr
                while need[~off].sum() > budget and off.sum() < n:
                    off[j % n] = True
                    j += 1
                ptr = j % n
            # budget per DT for cap policies
            s = np.full(n, np.inf)
            if policy in ("per_dt", "feeder") and budget is not None:
                if policy == "per_dt":
                    s = budget * Fdt / Fdt.sum()
                else:
                    Bdt = fc["dt_basic_step"][:, t]
                    if budget >= Bdt.sum():
                        rest = np.maximum(Fdt - Bdt, 0)
                        s = Bdt + (budget - Bdt.sum()) * rest / max(rest.sum(), 1e-9)
                    else:
                        s = Bdt * budget / Bdt.sum()
            if policy == "feeder":
                # warned transformers are held a forecast-error margin below their rating
                rating = np.array([dt.rating_kw for dt in f.dts])
                s = np.minimum(s, rating * (1 - fc["train_error"]))
            tot = 0.0
            for i, dt in enumerate(f.dts):
                L = dt.load[t]
                b = L * dt.crit
                tr = None
                if policy == "rotate" and off[i]:
                    served = np.zeros_like(L)
                elif np.isfinite(s[i]):
                    Lh = fc["home_step"][i][t]
                    cap = cap_for_budget(Lh, floors[i], s[i])
                    if cap is None:
                        cap = np.full_like(L, np.inf)
                    served, tr = meter_step(L, b, cap, compliant[i], rng, p.response,
                                            p.reconnect_min / 15)
                    trips[i] += tr
                else:
                    served = L
                basic_served = np.minimum(served, b)
                unmet_basic[i] += (b - basic_served) * DT
                dark_min[i] += np.where((served <= 1e-9) & (L > 1e-9), 15.0, 0.0)
                if tr is not None:
                    dark_min[i] += np.where(served > 1e-9, tr * p.reconnect_min, 0.0)
                dt_load[i, col] = served.sum()
                tot += served.sum()
            feeder_served.append(tot)
            col += 1
    return _report(f, policy, unmet_basic, dark_min, trips, dt_load, np.array(feeder_served), budget,
                   len(test_days))


def _report(f, policy, unmet_basic, dark_min, trips, dt_load, feeder_served, budget, n_days):
    tiers = {}
    for tier in TIER_NAMES:
        hh = kwh = basic_kw = dark = tr = 0.0
        for i, dt in enumerate(f.dts):
            m = dt.tier == tier
            hh += m.sum()
            kwh += unmet_basic[i][m].sum()
            dark += dark_min[i][m].sum()
            tr += trips[i][m].sum()
            eve = np.zeros(f.T, bool)
            for d in range(f.p.train_days, f.p.days):
                eve[d * STEPS_PER_DAY + EVE0:d * STEPS_PER_DAY + EVE1] = True
            basic_kw += (dt.load[eve][:, m] * dt.crit[m]).sum() / eve.sum()
        mean_basic = basic_kw / hh
        tiers[tier] = dict(
            homes=int(hh),
            dark_min=float(kwh / hh / mean_basic * 60 / n_days),
            total_dark_min=float(dark / hh / n_days),
            trips_per_evening=float(tr / hh / n_days),
        )
    ratings = np.array([dt.rating_kw for dt in f.dts])
    over = dt_load > ratings[:, None]
    severe = dt_load > 1.2 * ratings[:, None]
    areas = {}
    for name, _ in MIXES:
        ids = [i for i, dt in enumerate(f.dts) if dt.area == name]
        hh = sum(len(f.dts[i].tier) for i in ids)
        areas[name] = dict(
            transformers=len(ids),
            total_dark_min=float(sum(dark_min[i].sum() for i in ids) / hh / n_days))
    viol = 0.0 if budget is None else float(np.maximum(feeder_served - budget, 0).sum() * DT)
    per_tx = [dict(idx=i, dark_min=float(dark_min[i].mean() / n_days),
                   overload_min=float(over[i].sum() * 15 / n_days),
                   peak_load_pct=float(dt_load[i].max() / ratings[i] * 100))
              for i in range(len(f.dts))]
    return dict(policy=policy, tiers=tiers, areas=areas, transformers=per_tx,
                dt_overload_min=float(over.sum() * 15 / n_days),
                dt_severe_overload_min=float(severe.sum() * 15 / n_days),
                budget_kw=budget, budget_over_kwh=viol,
                feeder_served_kwh=float(feeder_served.sum() * DT),
                evenings=n_days)


POLICY_LABEL = {
    "none": "No control",
    "rotate": "Rotating transformer cuts (today)",
    "per_dt": "Meter caps, budget split per transformer",
    "feeder": "FeederFlex: feeder-wide fair sharing",
}


def compare(p: FeederParams | None = None, policies=None) -> dict:
    p = p or FeederParams()
    f = build_feeder(p)
    fc = FC.make_forecasts(f)
    pols = policies or (("rotate", "per_dt", "feeder") if p.budget_frac is not None else ("none", "feeder"))
    out = {pol: simulate(f, pol, fc) for pol in pols}
    return dict(params=dict(p.__dict__), labels=POLICY_LABEL, synthetic=True, homes=int(sum(len(d.tier) for d in f.dts)),
                transformers=[dict(idx=d.idx, area=d.area, homes=int(len(d.tier)), rating_kw=round(d.rating_kw, 1))
                              for d in f.dts],
                policies=out, warning=FC.evaluate_warning(f, fc))
