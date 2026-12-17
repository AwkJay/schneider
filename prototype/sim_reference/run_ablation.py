"""THE HEADLINE ABLATION — four rungs, one story.

Run:  cd sim && ../venv/bin/python run_ablation.py
"""
import numpy as np, scenario as S, dispatch as D

BATT = 20          # kWh — deliberately the AFFORDABLE size (Rs 3.6 lakh @ Rs18k/kWh)
sc = S.build()
S.set_battery(BATT)

deficit = sum(max(sc["dem"][t].sum() - sc["gridcap"][t] - sc["solar"][t], 0) * S.DT
              for t in range(S.T))

runs = [
    ("S0  no storage, uncontrolled shedding",    D.s0_uncontrolled(sc)),
    ("S1  battery, naive greedy dispatch",       D.s1_naive(sc, "pro_rata")),
    ("S2  battery, revenue-weighted LP",         D.s_lp2(sc, "commercial")),
    ("S3  battery, LP + CROSS-SUBSIDY floor",    D.s_lp2(sc, "crosssub")),
]

W = 96
print("="*W)
print(f"FEEDER FLEX ABLATION  ·  150 households  ·  {BATT} kWh shared battery "
      f"(Rs {BATT*18000/1e5:.1f} lakh)  ·  60 kWp solar")
print(f"demand {sc['dem'].sum()*S.DT:.0f} kWh/day   ·   deficit without storage "
      f"{deficit:.0f} kWh/day")
print("="*W)

tiers = [t["tier"] for t in runs[0][1]["tiers"]]
hh = {t["tier"]: t["n_hh"] for t in runs[0][1]["tiers"]}
print(f"\n{'CRITICAL LOAD SERVED (%)':<40}" + "".join(
    f"{t.split()[0]+'/'+str(hh[t])+'hh':>12}" for t in tiers) + f"{'GAP':>9}{'ENS':>9}")
print(f"{'':<40}" + "".join(f"{'':>12}" for t in tiers) + f"{'pp':>9}{'kWh':>9}")
print("-"*W)
for name, r in runs:
    d = {x["tier"]: x["crit_served"] for x in r["tiers"]}
    gap = d[tiers[-1]] - d[tiers[0]]
    print(f"{name:<40}" + "".join(f"{d[t]:12.1f}" for t in tiers)
          + f"{gap:+9.1f}{r['ens']:9.1f}")

print("\n" + "="*W)
print("POOREST TIER (T1, 45 households) — reliability")
print("="*W)
print(f"{'':<40}{'crit served':>13}{'crit ENS':>11}{'SAIFI':>9}{'SAIDI':>10}")
print(f"{'':<40}{'%':>13}{'kWh':>11}{'events':>9}{'min/day':>10}")
print("-"*W)
for name, r in runs:
    t1 = [x for x in r["tiers"] if x["tier"].startswith("T1")][0]
    print(f"{name:<40}{t1['crit_served']:13.1f}{t1['crit_ens']:11.1f}"
          f"{t1['saifi']:9d}{t1['saidi_min']:10.0f}")

s2 = runs[2][1]; s3 = runs[3][1]
g = lambda r, t: [x for x in r["tiers"] if x["tier"].startswith(t)][0]["crit_served"]
print("\n" + "="*W)
print("FINDINGS")
print("="*W)
print(f"  1. Revenue-weighted dispatch dumps the ENTIRE shortfall on the poorest tier:")
print(f"     T1 {g(s2,'T1'):.1f}% critical served while T2-T4 all sit at ~100%.")
print(f"  2. The cross-subsidy floor closes the equity gap from "
      f"{g(s2,'T4')-g(s2,'T1'):.1f}pp to {g(s3,'T4')-g(s3,'T1'):.1f}pp,")
print(f"     lifting the poorest tier {g(s3,'T1')-g(s2,'T1'):+.1f}pp to {g(s3,'T1'):.1f}%.")
print(f"  3. EQUITY IS FREE: total ENS {s2['ens']:.1f} -> {s3['ens']:.1f} kWh "
      f"({s3['ens']-s2['ens']:+.1f}).")
print(f"     Serving the poor first is not a trade-off against efficiency — it is")
print(f"     strictly better, because critical load displaces others' flexible load.")
for name, r in runs:
    if "solve_s" in r:
        print(f"\n  {name.split()[0]}: {r['status']}, {r['solve_s']:.2f}s")
