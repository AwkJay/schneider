"""Feeder layer results: rotating transformer cuts vs meter caps (per transformer vs
feeder-wide), under imperfect caps, and the overload warning on unseen days.
Run: PYTHONPATH=. python scripts/results_feeder.py > ../../docs/feeder_results.txt
All homes, loads and weather are synthetic."""
from __future__ import annotations

from feederflex import feeder as F

T = ("T1 poorest", "T2 low", "T3 middle", "T4 upper")
A = ("poorer area", "mixed area", "richer area")


def row(name, r):
    t = r["tiers"]
    return (f"{name:28s} " + " ".join(f"{t[k]['dark_min']:6.1f}" for k in T) + " | "
            + " ".join(f"{t[k]['total_dark_min']:6.1f}" for k in T) + " | "
            + " ".join(f"{r['areas'][a]['total_dark_min']:6.1f}" for a in A) + " | "
            + f"{t['T1 poorest']['trips_per_evening']:5.2f} {t['T4 upper']['trips_per_evening']:5.2f} | "
            + f"{r['dt_overload_min']:6.1f} {r['budget_over_kwh'] / r['evenings']:6.1f}")


HDR = (f"{'case / policy':28s} " + " ".join(f"{k[:2]:>6s}" for k in T) + " | "
       + " ".join(f"{k[:2]:>6s}" for k in T) + " | " + " ".join(f"{a[:6]:>6s}" for a in A)
       + " | trips T1 T4 | DT-ovl  over")
NOTE = ("columns: basic load not served (minutes of a home's basic load per evening) by tier |"
        " minutes fully dark per evening by tier | dark minutes by area | meter trips per home per evening"
        " (T1, T4) | transformer-minutes above rating per evening (all 20 DTs) | kWh per evening above"
        " the feeder budget")


def block(title, cases):
    print(f"\n## {title}\n{HDR}")
    for label, kw in cases:
        r = F.compare(F.FeederParams(**kw))
        for pol, res in r["policies"].items():
            print(row(f"{label} {pol}", res))
    return r


def warn_line(label, w):
    m, y, n = w["model"], w["yesterday"], w["no_weather"]
    return (f"{label:24s} overloads {w['overloads']:3d}/{w['transformer_evenings']} | FeederFlex caught {m['caught']:2d}"
            f" false {m['false_alarms']:2d} missed {m['missed']:2d} | yesterday-rule caught {y['caught']:2d} false"
            f" {y['false_alarms']:2d} | no-weather caught {n['caught']:2d} false {n['false_alarms']:2d} | median peak"
            f" error {w['peak_error_pct_median']:.1f}% | median overload {w['overload_size_pct_median']:.1f}% above rating")


if __name__ == "__main__":
    r = F.compare(F.FeederParams())
    print(f"# FeederFlex feeder layer (synthetic): {len(r['transformers'])} transformers, {r['homes']} homes,"
          f" 14 training days + 14 test evenings (18:00-23:00)\n{NOTE}")
    block("Shortage depth (feeder budget as share of the typical feeder evening peak)",
          [(f"budget {int(b * 100)}%", dict(budget_frac=b)) for b in (0.8, 0.6, 0.45)])
    block("Imperfect caps and longer cuts, budget 60%", [
        ("half of homes comply", dict(response=0.5)),
        ("15 min reconnect", dict(reconnect_min=15)),
        ("homes more unequal", dict(home_spread=0.8)),
        ("noisier load", dict(step_noise=0.5)),
        ("2-hour cut blocks", dict(cut_minutes=120)),
    ])
    block("Other random feeders, budget 60%", [(f"seed {s}", dict(seed=s)) for s in (8, 9, 10)])
    block("No shortage: only transformer overloads (warning feeds the caps)", [("no budget", dict(budget_frac=None))])
    print("\n## Overload warning at 12:00 for 18:00-23:00, scored on the 14 test days only")
    tot = {k: dict(caught=0, false_alarms=0, missed=0) for k in ("model", "yesterday", "no_weather")}
    n_over = n_ev = 0
    for label, kw in [("feeder seed 7", {}), *[(f"feeder seed {s}", dict(seed=s)) for s in (8, 9, 10, 11, 12)],
                      ("seed 7, weather forecast +-2.5C", dict(temp_fc_error=2.5))]:
        w = F.compare(F.FeederParams(**kw), policies=("rotate",))["warning"]
        print(warn_line(label, w))
        if "2.5" not in label:
            n_over += w["overloads"]
            n_ev += w["transformer_evenings"]
            for k in tot:
                for m in tot[k]:
                    tot[k][m] += w[k][m]
    print(f"\nSix feeders together: {n_over} overloaded transformer-evenings out of {n_ev}")
    for k, name in (("model", "FeederFlex warning"), ("yesterday", "yesterday-rule"), ("no_weather", "no-weather rule")):
        c, fa, mi = tot[k]["caught"], tot[k]["false_alarms"], tot[k]["missed"]
        print(f"  {name:20s} caught {c:3d} ({c / max(n_over, 1):.0%}), false alarms {fa:3d}, missed {mi:3d},"
              f" right when it warns {c / max(c + fa, 1):.0%}")
    print("  A transformer meter alarm in real time catches every overload but with 0 hours of warning;"
          " this warning comes at 12:00, 6 hours before the evening peak.")
