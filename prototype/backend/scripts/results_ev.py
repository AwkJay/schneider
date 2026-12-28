"""Prints the EV hub, wiring, forecast-error and sustainability tables in docs/RESULTS.md.

  cd backend && ../.venv/bin/python scripts/results_ev.py      # about 4 minutes
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from feederflex import economics  # noqa: E402
from feederflex.engine import EV_HUB_CAP_KW, Params, run  # noqa: E402
from feederflex.scenario import TIER_NAMES  # noqa: E402

HUB = dict(ev_vehicles=15, swap_kwh_day=20.0)
HDR = ("| case | T1 | T2 | T3 | T4 | ENS kWh | promise kept (group-days) | worst day % "
       "| EV kWh 18-23 h | EV kWh 9-17 h | worst vehicle ready % | solar used % |")


def row(name: str, p: Params) -> str:
    m = run(p).summary()
    d, su, f = m["dark_min_avg_per_evening"], m["sustainability"], m["floor"]
    ev = lambda k: "-" if su[k] is None else f"{su[k]:.0f}"
    return (f"| {name} | " + " | ".join(f"{d[t]:.0f}" for t in TIER_NAMES)
            + f" | {m['ens_kwh']:.0f} | {f['group_days_met']}/{f['group_days']} | {f['worst_day_pct']:.1f}"
            + f" | {ev('ev_kwh_evening')} | {ev('ev_kwh_solar_hours')} | {ev('ev_need_met_worst_pct')}"
            + f" | {su['solar_used_pct']:.0f} |")


def table(title: str, cases):
    print(f"\n### {title}\n\n{HDR}\n|" + "---|" * 12)
    for name, p in cases:
        print(row(name, p), flush=True)


if __name__ == "__main__":
    pols = ("none", "greedy", "profit", "fair")
    table(f"No hub, {14} kW and 20 kW (the original feeder, re-run)",
          [(f"{c} kW {p}", Params(policy=p, evening_cap_kw=c)) for c in (14.0, 20.0) for p in pols])
    table(f"EV hub preset, smart-meter caps, {EV_HUB_CAP_KW:g} kW",
          [(p, Params(policy=p, evening_cap_kw=EV_HUB_CAP_KW, **HUB)) for p in pols])
    table(f"Same hub, switches at hub and heavy appliances only, {EV_HUB_CAP_KW:g} kW",
          [(p, Params(policy=p, evening_cap_kw=EV_HUB_CAP_KW, wiring="hub_only", **HUB)) for p in pols])
    table("Smart-meter caps against switches at hub and heavy appliances only",
          [(f"{c:g} kW{' + hub' if h else ''} {p} {w}", Params(policy=p, evening_cap_kw=c, wiring=w, **(HUB if h else {})))
           for c, h in ((14.0, False), (20.0, True)) for p in ("profit", "fair") for w in ("meter_cap", "hub_only")])
    table("Hub with no shared battery (smart charging and meter caps only)",
          [(f"{c:g} kW {p}", Params(policy=p, evening_cap_kw=c, battery_kwh=0.0, **HUB))
           for c in (25.0, 30.0) for p in ("none", "profit", "fair")])
    table("Limit sweep with the hub, smart-meter caps",
          [(f"{c:g} kW {p}", Params(policy=p, evening_cap_kw=c, **HUB))
           for c in (20.0, 30.0, 40.7) for p in ("none", "profit", "fair")])
    table("Forecast error (fair rule), one noise seed each",
          [(f"{c:g} kW{' + hub' if h else ''}, error {n:.0%}",
            Params(policy="fair", evening_cap_kw=c, forecast_noise=n, **(HUB if h else {})))
           for c, h in ((20.0, False), (EV_HUB_CAP_KW, True)) for n in (0.0, 0.05, 0.10, 0.20)])
    print("\n### Profit-first depends on its EV premium (hub, 25 kW, T1 minutes dark)\n")
    print("| EV premium Rs/kWh | 0 | 50 | 100 | 200 |\n|---|---|---|---|---|")
    vals = [run(Params(policy="profit", evening_cap_kw=EV_HUB_CAP_KW, ev_premium_rs=x, **HUB)).summary()
            ["dark_min_avg_per_evening"][TIER_NAMES[0]] for x in (0.0, 50.0, 100.0, 200.0)]
    print("| T1 minutes | " + " | ".join(f"{v:.0f}" for v in vals) + " |")
    print("\n### Other random seeds (T1 minutes dark per evening)\n")
    print("| case | " + " | ".join(f"seed {s_}" for s_ in (42, 1, 2, 3, 4)) + " |\n|---|---|---|---|---|---|")
    for name, kw in (("hub 25 kW, no control", dict(policy="none", evening_cap_kw=EV_HUB_CAP_KW, **HUB)),
                     ("hub 25 kW, fair rule", dict(policy="fair", evening_cap_kw=EV_HUB_CAP_KW, **HUB)),
                     ("14 kW, no control", dict(policy="none", evening_cap_kw=14.0)),
                     ("14 kW, fair rule", dict(policy="fair", evening_cap_kw=14.0))):
        v = [run(Params(seed=s_, **kw)).summary()["dark_min_avg_per_evening"][TIER_NAMES[0]] for s_ in (42, 1, 2, 3, 4)]
        print(f"| {name} | " + " | ".join(f"{x:.0f}" for x in v) + " |", flush=True)
    m0 = run(Params(policy="none", evening_cap_kw=EV_HUB_CAP_KW, **HUB)).summary()["sustainability"]
    m = run(Params(policy="fair", evening_cap_kw=EV_HUB_CAP_KW, **HUB)).summary()["sustainability"]
    extra = m["solar_used_kwh"] - m0["solar_used_kwh"]
    print(f"\nWhat the controller adds, hub preset, 7 days: {extra:.0f} kWh more solar used than no control, "
          f"{extra * m['co2_factor_kg_per_kwh']:.0f} kg CO2 (solar export not modelled).")
    print(f"\nSustainability, hub preset, fair rule, 7 days: solar used {m['solar_used_kwh']:.0f} of "
          f"{m['solar_kwh']:.0f} kWh ({m['solar_used_pct']:.0f}%), CO2 avoided {m['co2_avoided_kg']:.0f} kg "
          f"at {m['co2_factor_kg_per_kwh']} kg/kWh.")
    print("\n### Hub economics (mostly assumptions, see economics.py)\n")
    print("| case | capex Rs | cost Rs/month | fee Rs/kWh | hub fee + DF incentive Rs/month | covered % "
          "| break-even fee Rs/kWh | gap Rs/month per transformer |\n|---|---|---|---|---|---|---|---|")
    for name, kw in (("existing hub upgraded, no battery", dict(battery_kwh=0.0)),
                     ("existing hub upgraded, 20 kWh battery", dict(battery_kwh=20.0)),
                     ("new hub (attendant, rent), no battery", dict(battery_kwh=0.0, existing_hub=False))):
        for fee in (2.0, 3.0):
            e = economics.hub_model(fee_rs_per_kwh=fee, **kw)
            print(f"| {name} | {e['capex']:,.0f} | {e['cost_month']:,.0f} | {fee:g} | "
                  f"{e['revenue_month'] + e['df_incentive_month']:,.0f} | {e['covered_pct']:.0f} | "
                  f"{e['breakeven_fee_rs_per_kwh']:.2f} | {e['gap_month']:,.0f} |")
