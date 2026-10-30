"""Translate the ablation percentages into household-scale human units:
hours of dark per evening, not percent of critical load served."""
import numpy as np, scenario, dispatch

scenario.set_battery(20.0)
sc = scenario.build(seed=42, days=7)
dem, crit = sc["dem"], sc["crit"]
dc = dem * crit[None, :]
T = dc.shape[0]
tod = (np.arange(T) * 0.25) % 24.0
eve = (tod >= 18.0) & (tod < 23.0)            # window the deficit lives in
EVE_H = eve.sum() * 0.25 / 7                  # evening hours per day (=5)

runs = {
    "S0  no storage":              dispatch.s0_uncontrolled(sc),
    "S1  naive greedy":            dispatch.s1_naive(sc),
    "S2  revenue-weighted":        dispatch.s_lp2(sc, "commercial"),
    "S3r rolling cross-subsidy":   dispatch.s_lp_rolling(sc, "crosssub",
                                       lookahead=96, commit=24, floor_frac=0.95),
}
tiers = ["T1 poorest", "T2 low", "T3 middle", "T4 upper"]
idx   = {t: [i for i, g in enumerate(sc["groups"]) if g["tier"] == t] for t in tiers}
nhh   = {t: sum(g["n_hh"] for g in sc["groups"] if g["tier"] == t) for t in tiers}

# mean critical evening draw per household, in watts
pw = {t: dc[eve][:, idx[t]].sum() / (eve.sum() * 0.25) / nhh[t] * 1000 for t in tiers}
print("critical evening draw per household (W):",
      {t.split()[0]: round(pw[t]) for t in tiers})
print(f"evening window {EVE_H:.0f} h/day x 7 days = {EVE_H*7:.0f} h/week\n")

hdr = f"{'scenario':<28}" + "".join(f"{t.split()[0]:>11}" for t in tiers)
print("HOURS OF DARK PER EVENING (critical load unmet, 18:00-23:00, week mean)")
print(hdr); print("-" * len(hdr))
for name, r in runs.items():
    svc = r["served_c"]
    out = []
    for t in tiers:
        want = dc[eve][:, idx[t]].sum() * 0.25          # kWh over the week
        got  = svc[eve][:, idx[t]].sum() * 0.25
        kw_hh = pw[t] / 1000
        out.append((want - got) / nhh[t] / kw_hh / 7)   # hours per evening
    print(f"{name:<28}" + "".join(f"{v:>11.2f}" for v in out))

print("\nWORST SINGLE EVENING (hours of dark)")
print(hdr); print("-" * len(hdr))
for name, r in runs.items():
    svc = r["served_c"]; out = []
    for t in tiers:
        per_day = []
        for d in range(7):
            m = eve & ((np.arange(T) // 96) == d)
            want = dc[m][:, idx[t]].sum() * 0.25
            got  = svc[m][:, idx[t]].sum() * 0.25
            per_day.append((want - got) / nhh[t] / (pw[t] / 1000))
        out.append(max(per_day))
    print(f"{name:<28}" + "".join(f"{v:>11.2f}" for v in out))

print("\nWhat the better-off household gives up to pay for it")
df = dem * (1 - crit[None, :])
print(f"{'scenario':<28}" + "".join(f"{t.split()[0]+' flex':>13}" for t in tiers))
for name in ("S2  revenue-weighted", "S3r rolling cross-subsidy"):
    svf = runs[name]["served_f"]
    print(f"{name:<28}" + "".join(
        f"{svf[:,idx[t]].sum()/max(df[:,idx[t]].sum(),1e-9)*100:>12.1f}%" for t in tiers))

print("\nSAIDI / SAIFI per tier (the honest trade-off)")
print(f"{'scenario':<28}" + "".join(f"{t.split()[0]:>18}" for t in tiers))
for name, r in runs.items():
    row = {x["tier"]: x for x in r["tiers"]}
    print(f"{name:<28}" + "".join(
        f"{row[t]['saidi_min']:>10.0f}m /{row[t]['saifi']:>5.1f}" for t in tiers))
