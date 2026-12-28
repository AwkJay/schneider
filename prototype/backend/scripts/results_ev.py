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
    m = run(Params(policy="fair", evening_cap_kw=EV_HUB_CAP_KW, **HUB)).summary()["sustainability"]
    print(f"\nSustainability, hub preset, fair rule, 7 days: solar used {m['solar_used_kwh']:.0f} of "
          f"{m['solar_kwh']:.0f} kWh ({m['solar_used_pct']:.0f}%), CO2 avoided {m['co2_avoided_kg']:.0f} kg "
          f"at {m['co2_factor_kg_per_kwh']} kg/kWh.")
    e = economics.hub_model()
    print(f"\nHub economics (assumptions): capex Rs {e['capex']:,.0f} (Rs {e['capex_per_home']:,.0f} per home), "
          f"cost Rs {e['cost_month']:,.0f}/month, hub fee Rs {e['fee_rs_per_kwh']}/kWh on {e['hub_kwh_month']:,.0f} "
          f"kWh/month = Rs {e['revenue_month']:,.0f}/month, covers {e['covered_pct']:.0f}%. "
          f"Gap shared by 150 homes: Rs {e['per_home_month_if_gap_shared']:.0f}/home/month.")
    e0 = economics.hub_model(battery_kwh=0.0)
    print(f"Without the shared battery: capex Rs {e0['capex']:,.0f}, cost Rs {e0['cost_month']:,.0f}/month, "
          f"covers {e0['covered_pct']:.0f}%, gap Rs {e0['per_home_month_if_gap_shared']:.0f}/home/month.")
