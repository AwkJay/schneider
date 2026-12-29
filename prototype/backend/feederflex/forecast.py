"""Noon forecast of each transformer's evening load from home smart-meter data, and the
overload warning built on it.

Inputs a DISCOM has without any sensor on the transformer:
- each home's 15-minute smart-meter readings up to yesterday (RDSS meters report daily),
- which homes sit on which transformer (from the consumer indexing),
- the transformer rating, and the day's temperature forecast.

Model (deliberately simple, so it can be explained and checked):
  forecast(home, step) = mean of the same step over the last 7 days x weather factor
  weather factor = (1 + beta x heat today) / (1 + beta x mean heat of the last 7 days)
  heat = degrees above 33 C of the day's maximum (a cooling-degree measure)
beta is fitted once, on the training days, pooled over all transformers.
Warning: the forecast evening peak (18:00-23:00) is within the typical forecast error
of the rating or above it, that is forecast > (1 - e) x rating, where e is the median
forecast error on the training days. Both beta and e come from training days only.

Baselines it is judged against, on days it was not fitted on:
  yesterday   warn if yesterday's evening peak was above the rating
  no weather  the same 7-day profile with no weather factor
All data here is synthetic (simulated homes and weather).
"""
from __future__ import annotations

import numpy as np

from .scenario import STEPS_PER_DAY

EVE0, EVE1 = 72, 92
LAG = 7


def evening_peaks(series: np.ndarray, days: int) -> np.ndarray:
    """(T,) kW -> (days,) max over 18:00-23:00."""
    return series[:days * STEPS_PER_DAY].reshape(days, STEPS_PER_DAY)[:, EVE0:EVE1].max(axis=1)


def _profile(load: np.ndarray, d: int) -> np.ndarray:
    """Mean of the last LAG days, same step, per home. load (T, H) -> (96, H)."""
    a = (d - LAG) * STEPS_PER_DAY
    return load[a:d * STEPS_PER_DAY].reshape(LAG, STEPS_PER_DAY, -1).mean(axis=0)


HEAT_BASE_C = 33.0


def _heat(t):
    return np.clip(np.asarray(t, float) - HEAT_BASE_C, 0, None)


def _factor(f, d, beta):
    return (1 + beta * _heat(f.temp_fc[d])) / (1 + beta * _heat(f.temp[d - LAG:d]).mean())


def fit_weather(f) -> tuple[float, float]:
    """Pooled beta (grid search, least squares on evening peaks) and the median relative
    error e of the resulting forecast, both on training days only."""
    days = range(LAG, f.p.train_days)
    prof = np.array([[_profile(dt.load, d).sum(axis=1)[EVE0:EVE1].max() for d in days] for dt in f.dts])
    act = np.array([evening_peaks(dt.load.sum(axis=1), f.p.days)[LAG:f.p.train_days] for dt in f.dts])
    best = None
    for beta in np.linspace(0, 0.15, 151):
        fcp = prof * np.array([_factor(f, d, beta) for d in days])[None, :]
        sse = float(((fcp - act) ** 2).sum())
        if best is None or sse < best[0]:
            best = (sse, beta, float(np.median(np.abs(fcp - act) / act)))
    return float(best[1]), best[2]


def make_forecasts(f) -> dict:
    p = f.p
    beta, err = fit_weather(f)
    T = f.T
    home_step = []
    for dt in f.dts:
        out = np.full(dt.load.shape, np.nan)
        for d in range(LAG, p.days):
            out[d * STEPS_PER_DAY:(d + 1) * STEPS_PER_DAY] = _profile(dt.load, d) * _factor(f, d, beta)
        home_step.append(out)
    dt_step = np.array([h.sum(axis=1) for h in home_step])
    dt_basic = np.array([(h * dt.crit[None, :]).sum(axis=1) for h, dt in zip(home_step, f.dts)])
    feeder = sum(dt.load.sum(axis=1) for dt in f.dts)
    ref = float(np.median(evening_peaks(feeder, p.days)[:p.train_days]))
    return dict(beta=beta, train_error=err, home_step=home_step, dt_step=dt_step, dt_basic_step=dt_basic,
                feeder_ref_peak=ref, T=T)


def _scores(warn: np.ndarray, actual: np.ndarray) -> dict:
    tp = int((warn & actual).sum())
    fp = int((warn & ~actual).sum())
    fn = int((~warn & actual).sum())
    return dict(caught=tp, false_alarms=fp, missed=fn,
                precision=tp / (tp + fp) if tp + fp else None,
                recall=tp / (tp + fn) if tp + fn else None)


def evaluate_warning(f, fc: dict) -> dict:
    """Score the warning on the test days only (beta and e were fitted before them)."""
    p = f.p
    test = np.arange(p.train_days, p.days)
    ratings = np.array([dt.rating_kw for dt in f.dts])
    thr = (1 - fc["train_error"]) * ratings[:, None]
    act = np.array([evening_peaks(dt.load.sum(axis=1), p.days) for dt in f.dts])      # (n, days)
    fcp = fc["dt_step"][:, :p.days * STEPS_PER_DAY].reshape(len(f.dts), p.days, STEPS_PER_DAY)[:, :, EVE0:EVE1].max(axis=2)
    nowx = np.array([[_profile(dt.load, d).sum(axis=1)[EVE0:EVE1].max() for d in test] for dt in f.dts])
    actual = act[:, test] > ratings[:, None]
    model = fcp[:, test] > thr
    yesterday = act[:, test - 1] > thr
    no_weather = nowx > thr
    err = np.abs(fcp[:, test] - act[:, test]) / act[:, test]
    over_pct = (act[:, test] / ratings[:, None] - 1)[actual] * 100
    d_last = p.days - 1
    tonight = [dict(idx=i, area=dt.area, rating_kw=round(dt.rating_kw, 1),
                    forecast_peak_kw=round(float(fcp[i, d_last]), 1),
                    actual_peak_kw=round(float(act[i, d_last]), 1),
                    warn=bool(fcp[i, d_last] > thr[i, 0]), overloaded=bool(act[i, d_last] > ratings[i]))
               for i, dt in enumerate(f.dts)]
    return dict(
        test_days=int(len(test)), transformer_evenings=int(actual.size), overloads=int(actual.sum()),
        overload_size_pct_median=float(np.median(over_pct)) if len(over_pct) else 0.0,
        model=_scores(model, actual), yesterday=_scores(yesterday, actual), no_weather=_scores(no_weather, actual),
        peak_error_pct_median=float(np.median(err) * 100),
        lead_time_h=6.0, weather_beta=fc["beta"], warn_margin_pct=fc["train_error"] * 100,
        last_day=dict(day=int(d_last + 1), temp_c=round(float(f.temp[d_last]), 1),
                      temp_fc_c=round(float(f.temp_fc[d_last]), 1), transformers=tonight),
        note="Synthetic homes and weather. Issued at 12:00 for 18:00-23:00, so 6 h ahead.")
