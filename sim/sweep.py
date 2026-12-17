"""When does the fairness rule actually matter? Sweep battery size."""
import numpy as np, scenario as S, dispatch as D
sc = S.build()
g = lambda r, t: [x for x in r["tiers"] if x["tier"].startswith(t)][0]["crit_served"]
print(f"{'battery':>8}{'capex':>9} |{'REVENUE-WEIGHTED':^26}|{'CROSS-SUBSIDY':^26}|{'T1 gain':>9}")
print(f"{'kWh':>8}{'Rs lakh':>9} |{'T1 %':>9}{'T4 %':>9}{'gap pp':>8}|{'T1 %':>9}{'T4 %':>9}{'gap pp':>8}|{'pp':>9}")
print("-"*90)
for kwh in [10,20,30,40,50,60,80,120,200]:
    S.set_battery(kwh)
    a, b = D.s_lp2(sc,"commercial"), D.s_lp2(sc,"crosssub")
    if b.get("infeasible"):
        print(f"{kwh:8d}{kwh*0.18:9.1f} |{g(a,'T1'):9.1f}{g(a,'T4'):9.1f}{g(a,'T4')-g(a,'T1'):8.1f}|"
              f"{'INFEASIBLE':^26}|{'—':>9}"); continue
    print(f"{kwh:8d}{kwh*0.18:9.1f} |{g(a,'T1'):9.1f}{g(a,'T4'):9.1f}{g(a,'T4')-g(a,'T1'):8.1f}|"
          f"{g(b,'T1'):9.1f}{g(b,'T4'):9.1f}{g(b,'T4')-g(b,'T1'):8.1f}|{g(b,'T1')-g(a,'T1'):+9.1f}")
