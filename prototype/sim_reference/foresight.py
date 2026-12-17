"""How much foresight does the controller actually need? (6h commit, cross-subsidy)"""
import scenario as S, dispatch as D
sc = S.build(days=7)
g = lambda r,t: [x for x in r["tiers"] if x["tier"].startswith(t)][0]["crit_served"]
print(f"{'battery':>8} {'controller':<32}{'T1 crit%':>10}{'ENS kWh':>10}{'s/solve':>9}")
print("-"*72)
for kwh in (20, 60, 120):
    S.set_battery(kwh)
    f = D.s_lp2(sc,"crosssub")
    print(f"{kwh:8d} {'full horizon (7d, unrealistic)':<32}{g(f,'T1'):10.1f}{f['ens']:10.1f}{f['solve_s']:8.2f}s")
    for la in (192, 96, 48, 24, 12):
        r = D.s_lp_rolling(sc,"crosssub",lookahead=la,commit=24)
        print(f"{'':8} {'rolling %2dh lookahead'%(la//4):<32}{g(r,'T1'):10.1f}{r['ens']:10.1f}"
              f"{r['solve_s']/r['n_solves']:8.2f}s")
    print()
