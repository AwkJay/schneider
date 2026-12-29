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


def _profile(load: np.ndarray, d: int, frozen_from: int | None = None) -> np.ndarray:
    """Mean of the LAG days before day d (or before `frozen_from` if that is earlier), same
    step, per home. load (T, H) -> (96, H)."""
    e = d if frozen_from is None else min(d, frozen_from)
    a = (e - LAG) * STEPS_PER_DAY
    return load[a:e * STEPS_PER_DAY].reshape(LAG, STEPS_PER_DAY, -1).mean(axis=0)


HEAT_BASE_C = 33.0


def _heat(t):
    return np.clip(np.asarray(t, float) - HEAT_BASE_C, 0, None)


def _factor(f, d, beta, frozen_from=None):
    e = d if frozen_from is None else min(d, frozen_from)
    return (1 + beta * _heat(f.temp_fc[d])) / (1 + beta * _heat(f.temp[e - LAG:e]).mean())


def metered(dt) -> np.ndarray:
    """What the smart meters record: (T, H) with zeros for homes without a working meter."""
    return dt.load * dt.covered[None, :]


def _eve_energy(series, days):
    return np.array([series[d * STEPS_PER_DAY + EVE0:d * STEPS_PER_DAY + EVE1].sum() for d in days])


def audit_ratios(f) -> np.ndarray:
    """Per DT: true evening energy over metered evening energy on the training days.
    'feeder': one ratio for all DTs from the substation feeder meter (RDSS feeder meters);
    'dt': one per DT, which needs a DT meter or an energy audit; 'none': 1.0."""
    days = np.arange(f.p.train_days)
    n = len(f.dts)
    if f.p.audit == "none":
        return np.ones(n)
    if f.p.audit == "feeder":
        tl = _eve_energy(sum(dt.true_load() for dt in f.dts), days)
        m = _eve_energy(sum(metered(dt).sum(axis=1) for dt in f.dts), days)
        return np.full(n, float(np.median(tl / np.maximum(m, 1e-9))))
    return np.array([float(np.median(_eve_energy(dt.true_load(), days) /
                                     np.maximum(_eve_energy(metered(dt).sum(axis=1), days), 1e-9))) for dt in f.dts])


def fit_weather(f) -> tuple[float, float]:
    """Pooled beta (grid search, least squares on evening peaks) and the median relative
    error e of the resulting forecast, both on training days only."""
    days = range(LAG, f.p.train_days)
    ratios = audit_ratios(f)
    prof = np.array([[_profile(metered(dt), d).sum(axis=1)[EVE0:EVE1].max() * r for d in days]
                     for dt, r in zip(f.dts, ratios)])
    act = np.array([evening_peaks(dt.true_load(), f.p.days)[LAG:f.p.train_days] for dt in f.dts])
    best = None
    for beta in np.linspace(0, 0.15, 151):
        fcp = prof * np.array([_factor(f, d, beta) for d in days])[None, :]
        g = float(np.median(act / fcp))           # a 7-day average is smoother than one evening: peak factor
        sse = float(((g * fcp - act) ** 2).sum())
        if best is None or sse < best[0]:
            best = (sse, beta, float(np.median(np.abs(g * fcp - act) / act)), g)
    return float(best[1]), best[2], best[3]


def make_forecasts(f, frozen_from: int | None = None) -> dict:
    """Noon forecasts for every home and step. frozen_from: during a shortage the meters
    of limited evenings show limited, not true, demand, so the history window stops at
    the first shortage day."""
    p = f.p
    beta, err, peak_g = fit_weather(f)
    home_step = []
    for dt in f.dts:
        m = metered(dt)
        out = np.zeros(dt.load.shape)
        for d in range(LAG, dt.load.shape[0] // STEPS_PER_DAY):    # includes the extra day after the last test day
            out[d * STEPS_PER_DAY:(d + 1) * STEPS_PER_DAY] = _profile(m, d, frozen_from) * _factor(f, d, beta, frozen_from)
        home_step.append(out)
    ratios = audit_ratios(f)
    metered_dt = np.array([h.sum(axis=1) for h in home_step])
    dt_step = metered_dt * ratios[:, None]
    feeder = sum(dt.true_load() for dt in f.dts)
    ref = float(np.median(evening_peaks(feeder, p.days)[:p.train_days]))
    return dict(beta=beta, train_error=err, peak_factor=peak_g, home_step=home_step, dt_step=dt_step,
                dt_unlimited_step=dt_step - metered_dt, audit_ratio=ratios,
                feeder_ref_peak=ref, frozen_from=frozen_from, T=f.T)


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
    act = np.array([evening_peaks(dt.true_load(), p.days) for dt in f.dts])            # (n, days)
    met = np.array([evening_peaks(metered(dt).sum(axis=1), p.days) * r for dt, r in zip(f.dts, fc["audit_ratio"])])
    fcp = fc["peak_factor"] * fc["dt_step"][:, :p.days * STEPS_PER_DAY].reshape(
        len(f.dts), p.days, STEPS_PER_DAY)[:, :, EVE0:EVE1].max(axis=2)
    nowx = np.array([[_profile(metered(dt), d).sum(axis=1)[EVE0:EVE1].max() * r * fc["peak_factor"] for d in test]
                     for dt, r in zip(f.dts, fc["audit_ratio"])])
    yw = met[:, test - 1] * np.array([_factor(f, d, fc["beta"]) for d in test])[None, :]
    actual = act[:, test] > ratings[:, None]
    model = fcp[:, test] > thr
    yesterday = met[:, test - 1] > thr                    # same bar as the model: (1 - e) x rating
    no_weather = nowx > thr
    yest_weather = yw > thr
    err = np.abs(fcp[:, test] - act[:, test]) / act[:, test]
    over_pct = (act[:, test] / ratings[:, None] - 1)[actual] * 100
    # the screen shows one evening: the test day with the hottest noon forecast
    d_last = int(test[np.argmax(np.asarray(f.temp_fc)[test])])
    tonight = [dict(idx=i, area=dt.area, rating_kw=round(dt.rating_kw, 1),
                    forecast_peak_kw=round(float(fcp[i, d_last]), 1),
                    actual_peak_kw=round(float(act[i, d_last]), 1),
                    warn=bool(fcp[i, d_last] > thr[i, 0]), overloaded=bool(act[i, d_last] > ratings[i]))
               for i, dt in enumerate(f.dts)]
    return dict(
        test_days=int(len(test)), transformer_evenings=int(actual.size), overloads=int(actual.sum()),
        overload_size_pct_median=float(np.median(over_pct)) if len(over_pct) else 0.0,
        model=_scores(model, actual), yesterday=_scores(yesterday, actual), no_weather=_scores(no_weather, actual),
        yesterday_weather=_scores(yest_weather, actual),
        peak_load_pct_max=float((act[:, test] / ratings[:, None]).max() * 100),
        peak_error_pct_median=float(np.median(err) * 100),
        lead_time_h=6.0, weather_beta=fc["beta"], warn_margin_pct=fc["train_error"] * 100,
        last_day=dict(day=int(d_last + 1), temp_c=round(float(f.temp[d_last]), 1),
                      temp_fc_c=round(float(f.temp_fc[d_last]), 1), transformers=tonight),
        note="Synthetic homes and weather. Issued at 12:00 for 18:00-23:00, so 6 h ahead.")
