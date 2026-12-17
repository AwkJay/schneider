"""How severe must the DISCOM's evening feeder-import limit be before the
fairness rule matters — and is the headline result tuned to one number?

The scenario's evening 'intermittency gap' is a feeder import cap (14 kW by
default) that the community controller must honour: read it as the DISCOM's
demand-response signal during the evening renewable shortfall. This script
sweeps that cap and reports, for the poorest and richest tiers, minutes of
dark per evening under revenue-weighted dispatch (S2) and the cross-subsidy
floor (S3), at two pack sizes.  7 days, full-horizon LP (S3), same as run_week.
"""
import numpy as np, scenario as S, dispatch as D

DAYS = 7
CAPS = [14, 20, 25, 30, 40, 50]
PACKS = [20, 50]
tiers = ["T1 poorest", "T2 low", "T3 middle", "T4 upper"]


def minutes_dark(sc, r, tier):
    dc = sc["dem"] * sc["crit"][None, :]
    T = dc.shape[0]
    tod = (np.arange(T) * S.DT) % 24.0
    eve = (tod >= 18.0) & (tod < 23.0)
    idx = [i for i, g in enumerate(sc["groups"]) if g["tier"] == tier]
    nhh = sum(g["n_hh"] for g in sc["groups"] if g["tier"] == tier)
    kw_hh = dc[eve][:, idx].sum() / (eve.sum() * S.DT) / nhh
    want = dc[eve][:, idx].sum() * S.DT
    got = r["served_c"][eve][:, idx].sum() * S.DT
    return (want - got) / nhh / kw_hh / DAYS * 60.0


def crit_pct(r, tier):
    return [x for x in r["tiers"] if x["tier"] == tier][0]["crit_served"]


base = S.build(days=DAYS)
tod = S.HOURS % 24.0
eve = (tod >= 18.0) & (tod < 23.0)
d = base["dem"].sum(1)
print(f"evening demand: mean {d[eve].mean():.1f} kW, peak {d[eve].max():.1f} kW; "
      f"critical evening mean {(base['dem']*base['crit'][None,:]).sum(1)[eve].mean():.1f} kW")
print("cap = DISCOM evening feeder-import limit, 18:00-23:00, all 7 days\n")

for pack in PACKS:
    S.set_battery(pack)
    print(f"=== {pack} kWh pack ({pack*18000/1e5:.1f} L) ===")
    print(f"{'cap kW':>7}{'% of eve mean':>14} | {'S0 T1 min':>9} | "
          f"{'S2 T1 min':>9}{'S2 T4 min':>10}{'gap pp':>8} | "
          f"{'S3 T1 min':>9}{'S3 T4 min':>10}{'gap pp':>8} | {'ENS S2':>7}{'ENS S3':>7}")
    print("-" * 118)
    for cap in CAPS:
        sc = S.build(days=DAYS)
        sc["gridcap"] = sc["gridcap"].copy()
        sc["gridcap"][eve] = float(cap)
        s0 = D.s0_uncontrolled(sc)
        s2 = D.s_lp2(sc, "commercial")
        s3 = D.s_lp2(sc, "crosssub")
        if s3.get("infeasible"):
            print(f"{cap:7d}{100*cap/d[eve].mean():13.0f}% | {minutes_dark(sc,s0,tiers[0]):9.0f} | "
                  f"{minutes_dark(sc,s2,tiers[0]):9.0f}{minutes_dark(sc,s2,tiers[3]):10.0f}"
                  f"{crit_pct(s2,tiers[3])-crit_pct(s2,tiers[0]):8.1f} | {'INFEASIBLE':^28} |")
            continue
        print(f"{cap:7d}{100*cap/d[eve].mean():13.0f}% | {minutes_dark(sc,s0,tiers[0]):9.0f} | "
              f"{minutes_dark(sc,s2,tiers[0]):9.0f}{minutes_dark(sc,s2,tiers[3]):10.0f}"
              f"{crit_pct(s2,tiers[3])-crit_pct(s2,tiers[0]):8.1f} | "
              f"{minutes_dark(sc,s3,tiers[0]):9.0f}{minutes_dark(sc,s3,tiers[3]):10.0f}"
              f"{crit_pct(s3,tiers[3])-crit_pct(s3,tiers[0]):8.1f} | "
              f"{s2['ens']:7.0f}{s3['ens']:7.0f}")
    print()
