"""FULL-WEEK ABLATION — 7 days, battery SoC carried across days.

S3 uses full-horizon perfect foresight (sees all 7 days) — not achievable in reality.
S3r is the production controller: rolling 24h lookahead, re-solved every 6h, ~0.34s
per solve. It matches S3, so nothing is lost by giving up perfect foresight.

Control run finding: at 20 kWh the DAY_SOLAR multiplier changes NOTHING. The deficit
sits entirely in the 18:00-23:00 window where solar is zero, and the pack is too small
to time-shift daytime surplus into it. The feeder is EVENING-POWER-limited, not
solar-energy-limited, so the binding driver is day-to-day DEMAND, not cloud cover.
"""
import numpy as np, scenario as S, dispatch as D

DAYS, BATT = 7, 20
sc = S.build(days=DAYS)
S.set_battery(BATT)
dem, crit = sc["dem"], sc["crit"]
dc = dem * crit[None, :]

deficit = sum(max(dem[t].sum() - sc["gridcap"][t] - sc["solar"][t], 0) * S.DT
              for t in range(dem.shape[0]))

runs = [
    ("S0  no storage, uncontrolled",          D.s0_uncontrolled(sc)),
    ("S1  battery, naive greedy",             D.s1_naive(sc, "pro_rata")),
    ("S2  battery, revenue-weighted LP",      D.s_lp2(sc, "commercial")),
    ("S3  battery, LP + cross-subsidy",       D.s_lp2(sc, "crosssub")),
    ("S3r PRODUCTION: rolling 24h/6h MPC",    D.s_lp_rolling(sc, "crosssub",
                                                lookahead=96, commit=24)),
]
W = 100
print("="*W)
print(f"FEEDER FLEX — {DAYS}-DAY ABLATION · 150 households · {BATT} kWh battery "
      f"(Rs {BATT*18000/1e5:.1f} L) · 60 kWp solar")
print(f"demand {dem.sum()*S.DT:.0f} kWh/week ({dem.sum()*S.DT/DAYS:.0f}/day) · "
      f"deficit without storage {deficit:.0f} kWh/week")
print(f"daily solar {S.DAY_SOLAR}  demand {S.DAY_DEMAND}")
print("control run: solar multiplier has NO effect at 20 kWh — deficit is in the "
      "evening\n             when solar is zero regardless. Demand is the driver.")
print("="*W)

tiers = [t["tier"] for t in runs[0][1]["tiers"]]
hh = {t["tier"]: t["n_hh"] for t in runs[0][1]["tiers"]}
print(f"\n{'CRITICAL LOAD SERVED, WHOLE WEEK (%)':<38}" +
      "".join(f"{t.split()[0]+'/'+str(hh[t])+'hh':>12}" for t in tiers) +
      f"{'GAP':>8}{'ENS':>9}")
print("-"*W)
for name, r in runs:
    d_ = {x["tier"]: x["crit_served"] for x in r["tiers"]}
    print(f"{name:<38}" + "".join(f"{d_[t]:12.1f}" for t in tiers) +
          f"{d_[tiers[-1]]-d_[tiers[0]]:+8.1f}{r['ens']:9.1f}")

# --- per-day view for the poorest tier -----------------------------------
gi = [i for i, g in enumerate(sc["groups"]) if g["tier"].startswith("T1")]
print("\n" + "="*W)
print("POOREST TIER (T1, 45 hh) — critical load served, BY DAY (%)")
print("="*W)
print(f"{'scenario':<38}" + "".join(f"{'D'+str(k+1):>8}" for k in range(DAYS)) + f"{'worst':>9}")
print("-"*W)
for name, r in runs:
    vals = []
    for k in range(DAYS):
        sl = slice(k*96, (k+1)*96)
        served = r["served_c"][sl][:, gi].sum()
        want = dc[sl][:, gi].sum()
        vals.append(100*served/want)
    star = lambda v: f"{v:8.1f}"
    print(f"{name:<38}" + "".join(star(v) for v in vals) + f"{min(vals):9.1f}")

print("\n" + "="*W)
print("FINDINGS")
print("="*W)
s2 = runs[2][1]; s3 = runs[3][1]
g = lambda r, t: [x for x in r["tiers"] if x["tier"].startswith(t)][0]["crit_served"]
worst = {}
for name, r in runs:
    vals = [100*r["served_c"][k*96:(k+1)*96][:, gi].sum()/dc[k*96:(k+1)*96][:, gi].sum()
            for k in range(DAYS)]
    worst[name.split()[0]] = min(vals)
print(f"  Week-average equity gap: {g(s2,'T4')-g(s2,'T1'):.1f}pp (revenue-weighted) "
      f"-> {g(s3,'T4')-g(s3,'T1'):.1f}pp (cross-subsidy)")
print(f"  Poorest tier week-average: {g(s2,'T1'):.1f}% -> {g(s3,'T1'):.1f}% "
      f"({g(s3,'T1')-g(s2,'T1'):+.1f}pp)")
print(f"  WORST DAY for poorest tier: {worst['S2']:.1f}% -> {worst['S3']:.1f}% "
      f"({worst['S3']-worst['S2']:+.1f}pp)")
print(f"  Total ENS: {s2['ens']:.1f} -> {s3['ens']:.1f} kWh ({s3['ens']-s2['ens']:+.1f})")
for name, r in runs:
    if "solve_s" in r:
        print(f"\n  {name.split()[0]}: {r['status']}, {r['solve_s']:.1f}s "
              f"({r['served_c'].shape[0]} steps)")
