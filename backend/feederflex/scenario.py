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
          evening_cap_kw: float = 14.0, solar_source: str = "auto") -> Scenario:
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
    return Scenario(dem=dem, crit=crit, solar=solar, gridcap=gridcap, groups=groups,
                    days=days, battery_kwh=float(battery_kwh), battery_kw=kw,
                    solar_kwp=float(solar_kwp), evening_cap_kw=float(evening_cap_kw),
                    solar_label=label, solar_detail=detail, hours=hours)
