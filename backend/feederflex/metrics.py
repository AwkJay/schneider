"""Metrics from served-load arrays. Definitions follow sim_reference/human.py
and dispatch._metrics."""
from __future__ import annotations

import numpy as np

from .scenario import DT, TIER_NAMES, Scenario


# Units note. sim_reference/human.py divides the summed evening kW by
# (steps * 0.25) instead of steps, so its "mean basic draw per household" is 4x
# too large (T1 370 W instead of 92 W) and every "minutes of dark" figure it prints
# is 4x too small. The functions below return the corrected value. to_ref() gives
# the number on the Phase 1 / reference convention (corrected * DT).
def to_ref(d: dict) -> dict:
    return {k: v * DT for k, v in d.items()}


def _kw_hh(sc: Scenario, tier: str) -> float:
    """Mean basic evening draw per household in kW (full run)."""
    idx = sc.tier_index(tier)
    eve = sc.eve
    return sc.dc[eve][:, idx].sum() / eve.sum() / sc.tier_hh(tier)


def dark_minutes_total(sc: Scenario, served_c: np.ndarray, mask: np.ndarray) -> dict:
    """Minutes of dark per household, summed over steps in mask."""
    out = {}
    for tier in TIER_NAMES:
        idx = sc.tier_index(tier)
        want = sc.dc[mask][:, idx].sum() * DT
        got = served_c[mask][:, idx].sum() * DT
        out[tier] = (want - got) / sc.tier_hh(tier) / _kw_hh(sc, tier) * 60.0
    return out


def dark_minutes_per_evening(sc: Scenario, served_c: np.ndarray, upto: int | None = None) -> dict:
    """Average minutes dark per evening over the (elapsed) run."""
    upto = sc.T if upto is None else upto
    mask = sc.eve.copy()
    mask[upto:] = False
    n_eve = mask.sum() / 20.0          # 20 evening steps per day
    if n_eve <= 0:
        return {t: 0.0 for t in TIER_NAMES}
    tot = dark_minutes_total(sc, served_c, mask)
    return {t: v / n_eve for t, v in tot.items()}


def dark_minutes_day(sc: Scenario, served_c: np.ndarray, day: int, upto: int) -> dict:
    mask = sc.eve & ((np.arange(sc.T) // 96) == day)
    mask[upto:] = False
    return dark_minutes_total(sc, served_c, mask)


def worst_evening(sc: Scenario, served_c: np.ndarray, upto: int | None = None) -> dict:
    upto = sc.T if upto is None else upto
    days = (upto + 95) // 96
    out = {t: 0.0 for t in TIER_NAMES}
    for d in range(days):
        m = dark_minutes_day(sc, served_c, d, upto)
        for t in out:
            out[t] = max(out[t], m[t])
    return out


def interruptions(sc: Scenario, served_c: np.ndarray, upto: int | None = None) -> dict:
    """SAIFI-style: runs of steps where under half of a tier's basic load is met
    in at least one of its groups. Count per tier (events over the run)."""
    upto = sc.T if upto is None else upto
    dc = sc.dc[:upto]
    sv = served_c[:upto]
    out = {}
    for tier in TIER_NAMES:
        idx = sc.tier_index(tier)
        m = np.any(sv[:, idx] < 0.5 * dc[:, idx] - 1e-9, axis=1)
        edges = np.diff(np.concatenate(([0], m.astype(int), [0])))
        out[tier] = int((edges == 1).sum())
    return out


def crit_served_pct(sc: Scenario, served_c: np.ndarray, upto: int | None = None) -> dict:
    upto = sc.T if upto is None else upto
    out = {}
    for tier in TIER_NAMES:
        idx = sc.tier_index(tier)
        want = sc.dc[:upto][:, idx].sum()
        out[tier] = 100.0 * served_c[:upto][:, idx].sum() / want if want > 0 else 100.0
    return out


def ens(sc: Scenario, served_c: np.ndarray, served_f: np.ndarray, upto: int | None = None):
    """Energy not served (basic + flexible), basic only. kWh."""
    upto = sc.T if upto is None else upto
    tc = (sc.dc[:upto] - served_c[:upto]).sum() * DT
    tf = (sc.df[:upto] - served_f[:upto]).sum() * DT
    return float(tc + tf), float(tc)


def fairness_gap_pp(sc: Scenario, served_c: np.ndarray, upto: int | None = None) -> float:
    v = list(crit_served_pct(sc, served_c, upto).values())
    return max(v) - min(v)


def fairness_gap_min(dark: dict) -> float:
    v = list(dark.values())
    return max(v) - min(v)
