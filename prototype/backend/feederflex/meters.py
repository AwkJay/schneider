"""Meter sources. The controller only talks to this interface, so real CT-clamp
or smart-meter feeds can replace the simulation without touching the optimiser."""
from __future__ import annotations

from abc import ABC, abstractmethod

import numpy as np

from .scenario import Scenario


class MeterSource(ABC):
    """Reads present values and gives a forecast window."""

    kind: str = "abstract"

    @abstractmethod
    def read(self, t: int) -> dict:
        """Actual values at step t: demand (G,), solar (kW), grid_cap (kW)."""

    @abstractmethod
    def forecast(self, t0: int, t1: int) -> dict:
        """Forecast for steps [t0, t1): demand (n,G), solar (n,), grid_cap (n,)."""


class SimulatedMeters(MeterSource):
    """Synthetic households. Forecast is exact by default.

    With forecast_noise s > 0, each re-forecast gets one load bias N(0, s) shared by
    the whole window, an independent error N(0, s/2) per step and group, and one
    solar bias N(0, s). The EV hub schedule is assumed known (drivers book a slot)."""

    kind = "simulated"

    def __init__(self, sc: Scenario, forecast_noise: float = 0.0, seed: int = 7):
        self.sc = sc
        self.noise = forecast_noise
        self.rng = np.random.default_rng(seed)

    def read(self, t: int) -> dict:
        return dict(demand=self.sc.dem[t], solar=float(self.sc.solar[t]),
                    grid_cap=float(self.sc.gridcap[t]))

    def forecast(self, t0: int, t1: int) -> dict:
        d, s = self.sc.dem[t0:t1].copy(), self.sc.solar[t0:t1].copy()
        if self.noise > 0:
            d = d * (1.0 + self.rng.normal(0, self.noise)
                     + self.rng.normal(0, self.noise / 2, d.shape))
            s = s * max(1.0 + self.rng.normal(0, self.noise), 0.0)
        return dict(demand=np.clip(d, 0, None), solar=s, grid_cap=self.sc.gridcap[t0:t1])


class CsvReplayMeters(MeterSource):
    """Replays recorded meter data. Stub for the field trial.

    Expected csv (one row per 15-min step): columns g0..g{G-1} (kW per household
    group, from the CT clamps / meters), solar_kw, grid_cap_kw. Forecast is
    persistence (same time yesterday) once 24 h of data exist, else the last
    reading. Not tested against real hardware.
    """

    kind = "csv_replay"

    def __init__(self, path: str, n_groups: int):
        import pandas as pd

        df = pd.read_csv(path)
        self.dem = df[[f"g{i}" for i in range(n_groups)]].to_numpy(float)
        self.solar = df["solar_kw"].to_numpy(float)
        self.cap = df["grid_cap_kw"].to_numpy(float)

    def read(self, t: int) -> dict:
        return dict(demand=self.dem[t], solar=float(self.solar[t]),
                    grid_cap=float(self.cap[t]))

    def forecast(self, t0: int, t1: int) -> dict:
        n = t1 - t0
        idx = np.arange(t0, t1)
        src = np.where(idx - 96 >= 0, idx - 96, max(t0 - 1, 0))
        src = np.minimum(src, t0 - 1 if t0 > 0 else 0)
        return dict(demand=self.dem[src], solar=self.solar[src], grid_cap=self.cap[np.minimum(idx, len(self.cap) - 1)])
