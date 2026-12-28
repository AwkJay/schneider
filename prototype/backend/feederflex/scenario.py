"""Feeder scenario: 150 households in 4 tiers, one shared battery.

Ported from sim_reference/scenario.py. The module-level globals of the reference
are replaced by a Scenario object so several runs can coexist in one process.
Random draws happen in the same order as the reference, so seed 42 gives the same
demand arrays.
"""
from __future__ import annotations

import glob
import os
from dataclasses import dataclass, field

import numpy as np

DT = 0.25                      # hours per step (15 min)
STEPS_PER_DAY = 96
ETA = 0.94                     # one-way battery efficiency
SOC_FLOOR = 0.10               # never discharge below 10 percent of entitlement

DAY_SOLAR = [1.00, 0.95, 0.62, 0.30, 0.55, 0.92, 1.00]
DAY_DEMAND = [1.00, 1.00, 1.02, 1.06, 1.04, 1.10, 1.08]

# name, households, kWh/day/household, critical (basic load) fraction
TIERS = [
    ("T1 poorest", 45, 1.6, 0.82),
    ("T2 low", 45, 2.6, 0.68),
    ("T3 middle", 40, 4.0, 0.50),
    ("T4 upper", 20, 7.5, 0.32),
]
TIER_NAMES = [t[0] for t in TIERS]
ARCHETYPES_PER_TIER = 3

EVENING_START, EVENING_END = 18.0, 23.0

DATA_DIR = os.environ.get(
    "FEEDERFLEX_DATA_DIR",
    os.path.join(os.path.dirname(__file__), "..", "..", "data"),
)


def find_solar_csv() -> str | None:
    files = sorted(glob.glob(os.path.join(DATA_DIR, "solar_nashik_*.csv")))
    return os.path.abspath(files[0]) if files else None


def load_public_solar(path: str, days: int, start: str = "2020-03-02") -> np.ndarray:
    """Per-kWp output (kW per kWp) at 15-min steps from an hourly PVGIS csv.

    Expects columns time_ist and pv_w_per_kwp (see data/fetch_solar.py).
    """
    import pandas as pd

    df = pd.read_csv(path, parse_dates=["time_ist"]).set_index("time_ist")
    col = "pv_w_per_kwp"
    s = df[col].astype(float)
    t0 = pd.Timestamp(start)
    idx = pd.date_range(t0, periods=days * 24, freq="h")
    hourly = s.reindex(idx).fillna(0.0).to_numpy() / 1000.0
    hours = np.arange(days * 24, dtype=float)
    fine = np.arange(days * STEPS_PER_DAY) * DT
    return np.clip(np.interp(fine, hours, hourly), 0.0, None)


# ---- e-rickshaw / 2W charging hub ------------------------------------------
# Every number here is an assumption. Energy per vehicle: about 7 to 10 units a
# day for a lead-acid e-rickshaw (PTI 2019, Delhi; dated). We use a lower 6 kWh at
# the wall per night as default. Charger power is at the wall (AC side).
EV_ARRIVE_H = (18.0, 22.0)     # drivers plug in between 18:00 and 22:00
EV_DEPART_H = 6.0              # and leave at 06:00
SWAP_RETURN_H = (8.0, 20.0)    # swap packs come back through the day
SOLAR_H = (9.0, 17.0)          # "solar hours" used in the EV metrics


@dataclass
class EVJob:
    """One aggregated charging job: all bays for one night, or the swap rack for one day.

    Energy delivered in [a, b) must reach `need`. Power at step t is at most p_max[t - a].
    Energy delivered up to and including step t is at most cum_max[t - a] (swap packs
    can only be charged once they are back). unmanaged[t - a] is the draw if every
    charger starts as soon as it can."""
    kind: str                  # "bays" or "swap"
    a: int
    b: int
    need: float                # kWh at the wall
    p_max: np.ndarray
    cum_max: np.ndarray
    unmanaged: np.ndarray
    open_end: bool = False     # the real deadline is after the end of the run


@dataclass
class EVHub:
    n_vehicles: int
    kwh_each: float
    charger_kw: float
    swap_kwh_day: float
    swap_kw: float
    jobs: list


def _ramp(T0: int, T1: int, a: int, b: int) -> np.ndarray:
    """Fraction (0..1) of a linear return between steps T0 and T1, evaluated on [a, b)."""
    t = np.arange(a, b)
    return np.clip((t - T0 + 1) / max(T1 - T0, 1), 0.0, 1.0)


def build_ev(seed: int, days: int, n: int, kwh_each: float, charger_kw: float,
             swap_kwh_day: float) -> EVHub | None:
    """Own random generator, so the household demand arrays never change."""
    if n <= 0 and swap_kwh_day <= 0:
        return None
    T = STEPS_PER_DAY * days
    rng = np.random.default_rng(seed + 1000)
    jobs = []
    s0, s1 = int(EV_ARRIVE_H[0] / DT), int(EV_ARRIVE_H[1] / DT)
    dep = int(EV_DEPART_H / DT)
    for d in range(days):
        if n <= 0:
            break
        base = d * STEPS_PER_DAY
        a = base + s0
        b_full = base + STEPS_PER_DAY + dep
        b = min(b_full, T)
        arr = base + rng.integers(s0, s1 + 1, size=n)
        steps_each = int(np.ceil(kwh_each / (charger_kw * DT)))
        p_max = np.zeros(b - a)
        unm = np.zeros(b - a)
        for x in arr:
            p_max[x - a:] += charger_kw
            e = kwh_each
            for t in range(x, min(x + steps_each, b)):
                k = min(charger_kw, e / DT)
                unm[t - a] += k
                e -= k * DT
        if b < b_full:      # last night runs past the end of the run: scale the need
            need = float(min(n * kwh_each, unm.sum() * DT))
        else:
            need = n * kwh_each
        jobs.append(EVJob("bays", a, b, need, p_max, np.full(b - a, np.inf), unm, b < b_full))
    if swap_kwh_day > 0:
        swap_kw = max(3.0, swap_kwh_day / 5.0)
        r0, r1 = int(SWAP_RETURN_H[0] / DT), int(SWAP_RETURN_H[1] / DT)
        for d in range(days):
            base = d * STEPS_PER_DAY
            a, b_full = base + dep, base + STEPS_PER_DAY + dep
            b = min(b_full, T)
            cum = swap_kwh_day * _ramp(base + r0, base + r1, a, b)
            unm, done = np.zeros(b - a), 0.0
            for k in range(b - a):
                x = min(swap_kw, max(cum[k] - done, 0.0) / DT)
                unm[k], done = x, done + x * DT
            need = float(min(swap_kwh_day, done)) if b < b_full else swap_kwh_day
            jobs.append(EVJob("swap", a, b, need, np.full(b - a, swap_kw), cum, unm, b < b_full))
    else:
        swap_kw = 0.0
    return EVHub(n, kwh_each, charger_kw, swap_kwh_day, swap_kw, jobs)


WIRINGS = ("meter_cap", "hub_only")
WIRING_LABEL = {
    "meter_cap": "Smart-meter cap per home",
    "hub_only": "Switches at hub and heavy appliances only",
}
# hub_only: the controller can only switch the hub chargers and the heavy-appliance
# spurs of the T3/T4 homes (geysers, ACs). Anything else is shed by the feeder as a
# whole, the same share for every home.
CONTROLLABLE_FLEX_TIERS = ("T3 middle", "T4 upper")


@dataclass
class Scenario:
    dem: np.ndarray            # (T, G) kW
    crit: np.ndarray           # (G,)
    solar: np.ndarray          # (T,) kW
    gridcap: np.ndarray        # (T,) kW
    groups: list
    days: int
    battery_kwh: float
    battery_kw: float
    solar_kwp: float
    evening_cap_kw: float
    solar_label: str = "simulated"
    solar_detail: str = ""
    hours: np.ndarray = field(default=None)
    ev: EVHub | None = None
    wiring: str = "meter_cap"

    @property
    def ctl_flex(self) -> np.ndarray:
        """(G,) True where the flexible load can be switched under the chosen wiring."""
        if self.wiring == "meter_cap":
            return np.ones(self.G, dtype=bool)
        return np.array([g["tier"] in CONTROLLABLE_FLEX_TIERS for g in self.groups])

    def ev_unmanaged(self) -> np.ndarray:
        """(T,) kW the hub would draw with no control at all."""
        out = np.zeros(self.T)
        if self.ev:
            for j in self.ev.jobs:
                out[j.a:j.b] += j.unmanaged
        return out

    @property
    def T(self) -> int:
        return self.dem.shape[0]

    @property
    def G(self) -> int:
        return self.dem.shape[1]

    @property
    def tod(self) -> np.ndarray:
        return (np.arange(self.T) * DT) % 24.0

    @property
    def eve(self) -> np.ndarray:
        tod = self.tod
        return (tod >= EVENING_START) & (tod < EVENING_END)

    @property
    def dc(self) -> np.ndarray:
        return self.dem * self.crit[None, :]

    @property
    def df(self) -> np.ndarray:
        return self.dem * (1 - self.crit[None, :])

    def entitlement(self) -> np.ndarray:
        """Pro-rata share of the battery per group (sums to 1)."""
        e = np.array([g["kwh_day"] for g in self.groups])
        return e / e.sum()

    def tier_index(self, tier: str) -> list[int]:
        return [i for i, g in enumerate(self.groups) if g["tier"] == tier]

    def tier_hh(self, tier: str) -> int:
        return sum(g["n_hh"] for g in self.groups if g["tier"] == tier)


def build(seed: int = 42, days: int = 7, battery_kwh: float = 20.0,
          battery_kw: float | None = None, solar_kwp: float = 60.0,
          evening_cap_kw: float = 14.0, solar_source: str = "auto",
          ev_vehicles: int = 0, ev_kwh_each: float = 6.0, ev_charger_kw: float = 1.2,
          swap_kwh_day: float = 0.0, wiring: str = "meter_cap") -> Scenario:
    """solar_source: 'simulated', 'public' or 'auto' (public if a csv exists)."""
    T = STEPS_PER_DAY * days
    hours = np.arange(T) * DT
    rng = np.random.default_rng(seed)
    tod = hours % 24.0
    dayidx = (hours // 24).astype(int)

    shape = (0.30
             + 0.95 * np.exp(-((tod - 21.0) ** 2) / 4.0)
             + 0.35 * np.exp(-((tod - 7.5) ** 2) / 3.0)
             + 0.20 * np.exp(-((tod - 13.0) ** 2) / 8.0))
    shape = shape * np.array([DAY_DEMAND[d % 7] for d in dayidx])

    groups, dem, crit = [], [], []
    for tname, n_hh, kwh_hh, cfrac in TIERS:
        per = n_hh // ARCHETYPES_PER_TIER
        counts = [per] * ARCHETYPES_PER_TIER
        counts[-1] += n_hh - per * ARCHETYPES_PER_TIER
        for a, n in enumerate(counts):
            jitter = 1.0 + rng.normal(0, 0.10)
            sh = shape * (1.0 + rng.normal(0, 0.06, T))
            sh = np.clip(sh, 0.05, None)
            daily = n * kwh_hh * jitter * days
            p = sh / (sh.sum() * DT) * daily
            groups.append(dict(tier=tname, arche=a, n_hh=n, kwh_day=daily,
                               kwh_hh_day=kwh_hh))
            dem.append(p)
            crit.append(cfrac)
    dem = np.array(dem).T
    crit = np.array(crit)

    csv = find_solar_csv()
    use_public = (solar_source == "public" or (solar_source == "auto" and csv)) and csv
    if use_public:
        per_kwp = load_public_solar(csv, days)
        solar = per_kwp * solar_kwp
        label, detail = "public data", os.path.basename(csv)
    else:
        solar = 60.0 * np.clip(np.sin((tod - 6.3) / 12.4 * np.pi), 0, None) ** 1.15
        solar = solar * np.array([DAY_SOLAR[d % 7] for d in dayidx])
        intra = np.ones(T)
        intra[(tod >= 14.0) & (tod < 16.0)] = 0.75
        solar = solar * intra * (solar_kwp / 60.0)
        label, detail = "simulated", "clear-sky shape with cloud multipliers"

    gridcap = np.full(T, 85.0)
    gridcap[(tod >= 7.0) & (tod < 9.5)] = 20.0
    gridcap[(tod >= EVENING_START) & (tod < EVENING_END)] = float(evening_cap_kw)

    kw = float(battery_kw) if battery_kw else max(10.0, 0.25 * float(battery_kwh))
    if wiring not in WIRINGS:
        raise ValueError(f"wiring must be one of {WIRINGS}")
    ev = build_ev(seed, days, int(ev_vehicles), float(ev_kwh_each), float(ev_charger_kw),
                  float(swap_kwh_day))
    return Scenario(dem=dem, crit=crit, solar=solar, gridcap=gridcap, groups=groups,
                    days=days, battery_kwh=float(battery_kwh), battery_kw=kw,
                    solar_kwp=float(solar_kwp), evening_cap_kw=float(evening_cap_kw),
                    solar_label=label, solar_detail=detail, hours=hours, ev=ev, wiring=wiring)
