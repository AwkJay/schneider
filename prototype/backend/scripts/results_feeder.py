"""Feeder layer results: rotating transformer cuts vs meter limits (per transformer vs
feeder-wide), under imperfect limits, and the noon overload warning on unseen days.
Run: PYTHONPATH=. python scripts/results_feeder.py > ../docs/feeder_results.txt
All homes, loads, weather and ratings are synthetic."""
from __future__ import annotations

from feederflex import feeder as F

T = ("T1 poorest", "T2 low", "T3 middle", "T4 upper")
A = ("poorer area", "mixed area", "richer area")


def _avg(r, k):
    n = sum(r["tiers"][t]["homes"] for t in T)
    return sum(r["tiers"][t][k] * r["tiers"][t]["homes"] for t in T) / n


def row(name, r):
    t = r["tiers"]
    return (f"{name:34s} " + " ".join(f"{t[k]['total_dark_min']:5.1f}" for k in T) + " |"
            + " ".join(f"{t[k]['dark_min']:5.1f}" for k in T) + " |"
            + " ".join(f"{r['areas'][a]['total_dark_min']:5.1f}" for a in A) + " |"
            + f"{_avg(r, 'trips_per_evening'):5.2f} {_avg(r, 'limit_changes_per_evening'):4.1f} |"
            + f"{r['worst_home_dark_min']:5.0f} {r['homes_dark_over_30_min_pct']:5.1f} |"
            + f"{r['dt_overload_min']:6.1f} {r['dt_peak_load_pct']:5.0f} {r['budget_over_kwh'] / r['evenings']:6.1f}"
            + f" {r['deferred_flex_kwh_per_evening']:5.0f}")


HDR = (f"{'case / policy':34s} " + " ".join(f"{k[:2]:>5s}" for k in T) + " |"
       + " ".join(f"{k[:2]:>5s}" for k in T) + " |" + " ".join(f"{a[:5]:>5s}" for a in A)
       + " |trips  chg |worst  >30% |DT-ovl  pk%  over defer")
NOTE = """columns, all per evening (18:00-23:00), 14 test evenings:
  dark minutes per home by tier | basic load lost, in minutes of that tier's mean basic load (the controller
  never sees what is basic; it is only used to score) | dark minutes by area | meter trips per home, limit
  changes per home | worst single home's dark minutes, % of homes dark more than 30 min | transformer-minutes
  above rating (all 20 DTs), highest DT load as % of rating, kWh above the feeder budget, flexible kWh deferred"""


def block(title, cases):
    print(f"\n## {title}\n{HDR}")
    for label, kw in cases:
        r = F.compare(F.FeederParams(**kw))
        for pol, res in r["policies"].items():
            print(row(f"{label} {pol}", res))


def warn_line(label, w):
    m, y, yw, n = w["model"], w["yesterday"], w["yesterday_weather"], w["no_weather"]
    return (f"{label:30s} overloads {w['overloads']:3d}/{w['transformer_evenings']} | FeederFlex {m['caught']:2d} caught"
            f" {m['false_alarms']:3d} false | yesterday>rating {y['caught']:2d}/{y['false_alarms']:3d} | yesterday x weather"
            f" {yw['caught']:2d}/{yw['false_alarms']:3d} | meters no weather {n['caught']:2d}/{n['false_alarms']:3d} |"
            f" peak error {w['peak_error_pct_median']:.1f}% | overload median {w['overload_size_pct_median']:.1f}%,"
            f" max {w['peak_load_pct_max'] - 100:.0f}% above rating")


if __name__ == "__main__":
    r = F.compare(F.FeederParams())
    print(f"# FeederFlex feeder layer (synthetic): {len(r['transformers'])} transformers, {r['homes']} homes,"
          f" 14 training days + 14 test evenings\n{NOTE}")
    print("\nDefaults: equal 300 W lifeline for every home, limits fixed for 1 hour, 8 in 10 tripped homes then keep"
          " under their limit, 5 min reconnect, otherwise three tries and a 30 min lockout; during a shortage the"
          " forecast uses the last week before the shortage; load the home meters miss is corrected with one ratio from"
          " the 11 kV feeder meter at the substation.")
    block("Shortage depth (power the feeder gets, as share of its typical evening peak)",
          [(f"budget {int(b * 100)}%", dict(budget_frac=b)) for b in (0.8, 0.6, 0.45)])
    block("How each home's allowance is set, budget 60%", [
        ("equal 300 W lifeline", {}),
        ("equal 500 W lifeline", dict(lifeline_kw=0.5)),
        ("own history (25th pct)", dict(floor_rule="own_history", floor_q=0.25)),
    ])
    block("Imperfect limits, longer cuts and missing data, budget 60%", [
        ("half of homes comply", dict(response=0.5)),
        ("15 min reconnect", dict(reconnect_min=15)),
        ("one limit for the evening", dict(cap_minutes=300)),
        ("2-hour cut blocks", dict(cut_minutes=120)),
        ("homes more unequal", dict(home_spread=0.8)),
        ("noisier load", dict(step_noise=0.5)),
        ("75% meters, no correction", dict(coverage=0.75, audit="none")),
        ("75% meters, feeder meter", dict(coverage=0.75)),
        ("75% meters, DT audit", dict(coverage=0.75, audit="dt")),
        ("10% unmetered, no correction", dict(unmetered_frac=0.1, audit="none")),
        ("10% unmetered, feeder meter", dict(unmetered_frac=0.1)),
        ("10% unmetered, DT audit", dict(unmetered_frac=0.1, audit="dt")),
        ("curved heat effect", dict(heat_shape="curved")),
    ])
    block("Other random feeders, budget 60%", [(f"seed {s}", dict(seed=s)) for s in (8, 9, 10)])
    block("No shortage: only transformer overloads (the warning sets the limits)", [
        ("no budget", dict(budget_frac=None)),
        ("no budget, curved heat", dict(budget_frac=None, heat_shape="curved")),
        ("no budget, 75% meters", dict(budget_frac=None, coverage=0.75)),
        ("no budget, 75% meters, DT audit", dict(budget_frac=None, coverage=0.75, audit="dt")),
        ("no budget, 10% unmetered", dict(budget_frac=None, unmetered_frac=0.1)),
        ("no budget, 10% unmet., DT audit", dict(budget_frac=None, unmetered_frac=0.1, audit="dt")),
    ])
    print("\n## Noon overload warning (12:00 for 18:00-23:00), scored on the 14 test days only. caught/false alarms")
    keys = ("model", "yesterday", "yesterday_weather", "no_weather")
    tot = {k: dict(caught=0, false_alarms=0, missed=0) for k in keys}
    n_over = n_ev = 0
    for label, kw in [("feeder seed 7", {}), *[(f"feeder seed {s}", dict(seed=s)) for s in (8, 9, 10, 11, 12)],
                      ("seed 7, weather forecast +-2.5C", dict(temp_fc_error=2.5)),
                      ("seed 7, curved heat effect", dict(heat_shape="curved")),
                      ("seed 7, 75% meters", dict(coverage=0.75)),
                      ("seed 7, 75% meters, DT audit", dict(coverage=0.75, audit="dt")),
                      ("seed 7, 10% unmetered", dict(unmetered_frac=0.1)),
                      ("seed 7, 10% unmetered, DT audit", dict(unmetered_frac=0.1, audit="dt"))]:
        w = F.compare(F.FeederParams(budget_frac=None, **kw), policies=("none",))["warning"]
        print(warn_line(label, w))
        if label.startswith("feeder seed"):
            n_over += w["overloads"]
            n_ev += w["transformer_evenings"]
            for k in keys:
                for m in tot[k]:
                    tot[k][m] += w[k][m]
    print(f"\nSix feeders together: {n_over} overloaded transformer-evenings out of {n_ev}")
    for k, name in (("model", "FeederFlex warning"), ("yesterday", "yesterday over rating"),
                    ("yesterday_weather", "yesterday x weather"), ("no_weather", "meters, no weather")):
        c, fa, mi = tot[k]["caught"], tot[k]["false_alarms"], tot[k]["missed"]
        print(f"  {name:22s} caught {c:3d} ({c / max(n_over, 1):.0%}), false alarms {fa:3d}, missed {mi:3d},"
              f" right when it warns {c / max(c + fa, 1):.0%}")
    print("  A meter on the transformer itself sees every overload, but only as it happens; this warning comes at"
          " 12:00, 6 hours before the evening peak. The overloads here are mild; failures are not modelled.")
