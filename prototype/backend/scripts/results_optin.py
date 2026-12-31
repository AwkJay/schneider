"""Update 6: what if only some homes join, a slower meter, and what fair sharing adds on its own.

Run from prototype/backend:  python scripts/results_optin.py
Everything is simulated (same feeder model as results_feeder.py)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from feederflex import feeder as F  # noqa: E402

SEEDS = (7, 8, 9, 10, 11, 12)


def mean_dark(tiers):
    n = sum(t["homes"] for t in tiers.values())
    return sum(t["homes"] * t["total_dark_min"] for t in tiers.values()) / n


print("Hot evening, enough power: minutes transformers are over rating, 20 transformers added up")
print("seed | no limits | 1 in 4 homes joined | half joined | all homes")
total = [0.0] * 4
for s in SEEDS:
    row = []
    for share in (0.25, 0.5, 1.0):
        r = F.compare(F.FeederParams(seed=s, budget_frac=None, enrol_frac=share), policies=("none", "feeder"))["policies"]
        if not row:
            row.append(r["none"]["dt_overload_min"])
        row.append(r["feeder"]["dt_overload_min"])
    total = [a + b for a, b in zip(total, row)]
    print(f"{s:4d} | " + " | ".join(f"{x:5.1f}" for x in row))
print(" all | " + " | ".join(f"{x:5.1f}" for x in total))

print("\nShort evening, 60% supply, 500 kWh battery (seed 7): dark minutes per home")
print("meter reconnects after | policy | all homes | poorer area | mixed area | richer area | worst home")
for minutes in (2.0, 5.0):
    r = F.compare(F.FeederParams(budget_frac=0.6, storage_kwh=500, reconnect_min=minutes))["policies"]
    for name in ("rotate", "per_dt", "feeder"):
        p = r[name]
        areas = " | ".join(f"{p['areas'][a]['total_dark_min']:4.1f}" for a in ("poorer area", "mixed area", "richer area"))
        print(f"{minutes:.0f} min | {name:6s} | {mean_dark(p['tiers']):4.1f} | {areas} | {p['worst_home_dark_min']:.0f}")
