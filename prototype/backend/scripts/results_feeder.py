"""Feeder layer results: rotating transformer cuts vs meter limits (per transformer vs
feeder-wide), under imperfect limits, and the noon overload warning on unseen days.
Run: PYTHONPATH=. python scripts/results_feeder.py > ../docs/feeder_results.txt
All homes, loads, weather and ratings are synthetic."""
from __future__ import annotations

from feederflex import feeder as F

T = ("T1 poorest", "T2 low", "T3 middle", "T4 upper")
A = ("poorer area", "mixed area", "richer area")


def _avg(r, k):
    n = sum(r["tiers"][t]["homes"] for t in T)
    return sum(r["tiers"][t][k] * r["tiers"][t]["homes"] for t in T) / n


def row(name, r):
    t = r["tiers"]
    return (f"{name:34s} " + " ".join(f"{t[k]['total_dark_min']:5.1f}" for k in T) + " |"
            + " ".join(f"{t[k]['dark_min']:5.1f}" for k in T) + " |"
            + " ".join(f"{r['areas'][a]['total_dark_min']:5.1f}" for a in A) + " |"
            + f"{_avg(r, 'trips_per_evening'):5.2f} {_avg(r, 'limit_changes_per_evening'):4.1f} |"
            + f"{r['worst_home_dark_min']:5.0f} {r['homes_dark_over_30_min_pct']:5.1f} |"
            + f"{r['dt_overload_min']:6.1f} {r['dt_peak_load_pct']:5.0f} {r['budget_over_kwh'] / r['evenings']:6.1f} |"
            + f"{r['solar']['used_kwh_per_evening']:5.0f} | {r['after23']['feeder_peak_pct']:4.0f} {r['after23']['dt_overload_min']:6.1f}"
            + f" | {r['thermal']['peak_hot_spot_c']:4.0f} | {r['exempt_homes_dark_min']:4.0f}")


HDR = (f"{'case / policy':34s} " + " ".join(f"{k[:2]:>5s}" for k in T) + " |"
       + " ".join(f"{k[:2]:>5s}" for k in T) + " |" + " ".join(f"{a[:5]:>5s}" for a in A)
       + " |trips  chg |worst  >30% |DT-ovl  pk%  over |solar | 23+pk  23+ovl | hot | med")
NOTE = """columns, all per evening, 14 test evenings; the shortage window is 15:00-23:00 (grid allocation plus the
substation solar plant), then 23:00-01:00 when limits are lifted and deferred load comes back:
  dark minutes per home by tier | basic load lost, in minutes of that tier's mean basic load over 18:00-23:00
  (the controller never sees what is basic; it is only used to score) | dark minutes by area | meter trips per
  home, limit changes per home | worst single home's dark minutes, % of homes dark more than 30 min |
  transformer-minutes above rating 15:00-23:00 (all 20 DTs), highest DT load as % of rating, kWh above the
  supply | solar kWh used by the feeder 15:00-23:00 | after 23:00: feeder peak as % of the typical evening
  peak, transformer-minutes above rating | highest transformer hot spot, C | dark minutes of homes on the
  medical-device register"""


def block(title, cases):
    print(f"\n## {title}\n{HDR}")
    for label, kw in cases:
        r = F.compare(F.FeederParams(**kw))
        for pol, res in r["policies"].items():
            print(row(f"{label} {pol}", res))


def warn_line(label, w):
    m, y, yw, n = w["model"], w["yesterday"], w["yesterday_weather"], w["no_weather"]
    return (f"{label:30s} overloads {w['overloads']:3d}/{w['transformer_evenings']} | FeederFlex {m['caught']:2d} caught"
            f" {m['false_alarms']:3d} false | yesterday>bar {y['caught']:2d}/{y['false_alarms']:3d} | yesterday x weather"
            f" {yw['caught']:2d}/{yw['false_alarms']:3d} | meters no weather {n['caught']:2d}/{n['false_alarms']:3d} |"
            f" peak error {w['peak_error_pct_median']:.1f}% | overload median {w['overload_size_pct_median']:.1f}%,"
            f" max {w['peak_load_pct_max'] - 100:.0f}% above rating")


def money(r_none, r_feed):
    from feederflex import economics as E
    n_dt = len(r_none["transformers"])
    saved = (r_none["thermal"]["ageing_eq_hours_per_evening"] - r_feed["thermal"]["ageing_eq_hours_per_evening"])
    v = E.feeder_value(n_dt=n_dt, ageing_eq_hours_avoided_per_dt_year=max(saved, 0) * 60 / n_dt)
    print("\n## What the warning is worth in rupees, one feeder of 20 transformers (100 kVA), per year")
    print(f"  Failures a year at Maharashtra's 8.85%: {v['failures_per_feeder_year']}; cost per failure Rs"
          f" {v['cost_per_failure_rs']['low']:,} to {v['cost_per_failure_rs']['high']:,} (80% repaired, 20% replaced)")
    print(f"  All failures together: Rs {v['failure_cost_per_feeder_year_rs']['low']:,} to"
          f" {v['failure_cost_per_feeder_year_rs']['high']:,} a year")
    for row in v["saving_per_feeder_per_year_rs"]:
        print(f"  If {int(row['overload_share'] * 100)}% of failures are overload-driven and half of those are prevented:"
              f" Rs {row['low']:,} to {row['high']:,} a year")
    print(f"  Insulation ageing saved by FeederFlex in the simulation (no shortage, 60 hot evenings a year):"
          f" {saved:.2f} equivalent hours per evening for all 20 DTs, worth Rs {v['ageing_saving_per_feeder_year_rs']:,}"
          f" a year at Rs {v['ageing_cost_rs_per_equivalent_hour']} per hour of a 25-year life")
    print(f"  For scale: the meter contractor's fee for the feeder's {r_none.get('homes', 3100)} meters is Rs"
          f" {v['meter_contractor_fee_per_feeder_year_rs']['low']:,} to {v['meter_contractor_fee_per_feeder_year_rs']['high']:,} a year")
    import numpy as np
    for pre, lab in ((70.0, "after 8 hours at 70%"), (150.0, "if it had been at 150% for hours already")):
        ld = np.concatenate([np.full(32, pre), np.full(12, 150.0)])
        hs, _ = F.thermal(ld, 100.0, np.full(44, 38.0))
        a150 = float((2.0 ** ((hs[32:] - 98.0) / 6.0)).sum() * 0.25)
        print(f"  One 100 kVA DT at 150% for 3 hours at 38 C, {lab}: hot spot {hs[32:].max():.0f} C, {a150:.1f} equivalent"
              f" hours of life used (Rs {a150 * v['ageing_cost_rs_per_equivalent_hour']:.0f}).")


if __name__ == "__main__":
    r = F.compare(F.FeederParams())
    print(f"# FeederFlex feeder layer (synthetic): {len(r['transformers'])} transformers, {r['homes']} homes,"
          f" 14 training days + 14 test evenings\n{NOTE}")
    print(f"Solar: {r['solar']['label']}, plant {r['solar']['plant_kwp']} kWp at the substation.")
    print("\nDefaults: equal 300 W lifeline for every home, two limits per evening (15:00-18:00 and 18:00-23:00),"
          " 8 in 10 tripped homes then keep under their limit until their limit drops, 2 min automatic reconnect, otherwise three tries and a 30 min lockout; 1% of homes on a"
          " medical-device register are never limited; after 23:00 FeederFlex raises limits in steps from the noon"
          " forecast (plus a 20% margin) so transformers stay under rating, and 60% of deferred flexible energy comes back over 2 hours; during a shortage the"
          " forecast uses the last week before the shortage; load the home meters miss is corrected with one ratio from"
          " the 11 kV feeder meter at the substation.")
    block("Shortage depth (power the feeder gets, as share of its typical evening peak)",
          [(f"budget {int(b * 100)}%", dict(budget_frac=b)) for b in (0.8, 0.6, 0.45)])
    block("Solar: the feeder's plant covers the afternoon; the shortage is after sunset", [
        ("no solar plant, budget 60%", dict(solar_frac=0.0)),
        ("plant 2x, budget 60%", dict(solar_frac=2.0)),
        ("homes move 20% of heavy use to 15-18h", dict(shift_frac=0.2)),
        ("June clouds, budget 45%", dict(budget_frac=0.45, solar_start="2020-06-01")),
        ("June clouds, no hourly re-forecast", dict(budget_frac=0.45, solar_start="2020-06-01", intraday=False)),
    ])
    block("After 23:00: lifting all limits at once against a staged release, budget 60%", [
        ("staged release", {}),
        ("all limits lift at 23:00", dict(release="instant")),
        ("staged, all deferred load returns", dict(return_frac=1.0)),
        ("all lift at 23:00, rebound in 1 h", dict(release="instant", rebound_hours=1.0)),
        ("staged, rebound in 1 h", dict(rebound_hours=1.0)),
    ])
    block("How each home's allowance is set, budget 60%", [
        ("equal 300 W lifeline", {}),
        ("equal 500 W lifeline", dict(lifeline_kw=0.5)),
        ("own history (25th pct)", dict(floor_rule="own_history", floor_q=0.25)),
    ])
    block("Imperfect limits, longer cuts and missing data, budget 60%", [
        ("half of homes comply", dict(response=0.5)),
        ("5 min reconnect", dict(reconnect_min=5)),
        ("15 min reconnect", dict(reconnect_min=15)),
        ("limits change every hour", dict(cap_minutes=60)),
        ("2-hour cut blocks", dict(cut_minutes=120)),
        ("homes more unequal", dict(home_spread=0.8)),
        ("noisier load", dict(step_noise=0.5)),
        ("75% meters, no correction", dict(coverage=0.75, audit="none")),
        ("75% meters, feeder meter", dict(coverage=0.75)),
        ("75% meters, DT audit", dict(coverage=0.75, audit="dt")),
        ("10% unmetered, no correction", dict(unmetered_frac=0.1, audit="none")),
        ("10% unmetered, feeder meter", dict(unmetered_frac=0.1)),
        ("10% unmetered, DT audit", dict(unmetered_frac=0.1, audit="dt")),
        ("curved heat effect", dict(heat_shape="curved")),
        ("short peaks inside 15 min x1.3", dict(peak_ratio=1.3)),
        ("short peaks inside 15 min x1.6", dict(peak_ratio=1.6)),
    ])
    block("Other random feeders, budget 60%", [(f"seed {s}", dict(seed=s)) for s in (8, 9, 10)])
    print("\n## After 23:00 on six feeders, budget 60%: transformer-minutes above rating 23:00-01:00")
    for sd in (7, 8, 9, 10, 11, 12):
        x = F.compare(F.FeederParams(budget_frac=0.6, seed=sd))["policies"]
        y = F.compare(F.FeederParams(budget_frac=0.6, seed=sd, release_margin=0.0), policies=("feeder",))["policies"]
        print(f"  seed {sd}: rotating cuts end {x['rotate']['after23']['dt_overload_min']:.1f}, all limits lift at once"
              f" {x['feeder']['after23_if_instant']['dt_overload_min']:.1f}, staged {x['feeder']['after23']['dt_overload_min']:.1f}"
              f" (no safety margin: {y['feeder']['after23']['dt_overload_min']:.1f}), kWh still waiting at 01:00"
              f" {x['feeder']['after23']['still_waiting_kwh_at_01']:.0f}")
    print("  The staged release adds a 20% margin to the noon forecast before giving room (chosen on seeds 7 to 10).")
    rn = F.compare(F.FeederParams(budget_frac=None))
    print("\n## No shortage: only transformer overloads (the warning sets the limits)\n" + HDR)
    for pol, res in rn["policies"].items():
        print(row(f"no budget {pol}", res))
    block("No shortage, other cases", [
        ("no budget, curved heat", dict(budget_frac=None, heat_shape="curved")),
        ("no budget, 75% meters", dict(budget_frac=None, coverage=0.75)),
        ("no budget, 75% meters, DT audit", dict(budget_frac=None, coverage=0.75, audit="dt")),
        ("no budget, 10% unmetered", dict(budget_frac=None, unmetered_frac=0.1)),
        ("no budget, 10% unmet., DT audit", dict(budget_frac=None, unmetered_frac=0.1, audit="dt")),
        ("heavily loaded DTs (0.85-1.0)", dict(budget_frac=None, rating_margin=(0.85, 1.0))),
        ("overloaded DTs (0.7-0.9)", dict(budget_frac=None, rating_margin=(0.7, 0.9))),
        ("opt-in contract, half of homes", dict(budget_frac=None, enrol_frac=0.5)),
        ("opt-in contract, 1 in 4 homes", dict(budget_frac=None, enrol_frac=0.25)),
        ("opt-in contract, 1 in 10 homes", dict(budget_frac=None, enrol_frac=0.1)),
    ])
    print("  Heavily loaded / overloaded: transformer ratings set at 0.85-1.0 or 0.7-0.9 times the typical evening peak"
          " (instead of 1.0-1.2), so overloads are frequent and larger.")
    for label, m in (("heavily loaded", (0.85, 1.0)), ("overloaded", (0.7, 0.9))):
        x = F.compare(F.FeederParams(budget_frac=None, rating_margin=m))
        a, b = (x["policies"][k]["thermal"]["ageing_eq_hours_per_evening"] for k in ("none", "feeder"))
        w = x["warning"]
        print(f"  {label}: warning caught {w['model']['caught']} of {w['overloads']} ({w['model']['false_alarms']} false);"
              f" insulation ageing {a:.1f} -> {b:.1f} equivalent hours per evening for all 20 DTs")
    print("\n## Noon overload warning (12:00 for 18:00-23:00), scored on the 14 test days only. caught/false alarms")
    keys = ("model", "yesterday", "yesterday_weather", "no_weather")
    tot = {k: dict(caught=0, false_alarms=0, missed=0) for k in keys}
    n_over = n_ev = 0
    for label, kw in [("feeder seed 7", {}), *[(f"feeder seed {s}", dict(seed=s)) for s in (8, 9, 10, 11, 12)],
                      ("seed 7, weather forecast +-2.5C", dict(temp_fc_error=2.5)),
                      ("seed 7, curved heat effect", dict(heat_shape="curved")),
                      ("seed 7, 75% meters", dict(coverage=0.75)),
                      ("seed 7, 75% meters, DT audit", dict(coverage=0.75, audit="dt")),
                      ("seed 7, 10% unmetered", dict(unmetered_frac=0.1)),
                      ("seed 7, 10% unmetered, DT audit", dict(unmetered_frac=0.1, audit="dt"))]:
        w = F.compare(F.FeederParams(budget_frac=None, **kw), policies=("none",))["warning"]
        print(warn_line(label, w))
        if label.startswith("feeder seed"):
            n_over += w["overloads"]
            n_ev += w["transformer_evenings"]
            for k in keys:
                for m in tot[k]:
                    tot[k][m] += w[k][m]
    print(f"\nSix feeders together: {n_over} overloaded transformer-evenings out of {n_ev}")
    for k, name in (("model", "FeederFlex warning"), ("yesterday", "yesterday over the bar"),
                    ("yesterday_weather", "yesterday x weather"), ("no_weather", "meters, no weather")):
        c, fa, mi = tot[k]["caught"], tot[k]["false_alarms"], tot[k]["missed"]
        print(f"  {name:22s} caught {c:3d} ({c / max(n_over, 1):.0%}), false alarms {fa:3d}, missed {mi:3d},"
              f" right when it warns {c / max(c + fa, 1):.0%}")
    tp = {k: dict(caught=0, false_alarms=0, missed=0) for k in keys}
    n_p = 0
    for sd in (7, 8, 9, 10, 11, 12):
        w = F.compare(F.FeederParams(budget_frac=None, seed=sd, weather_persist=0.7), policies=("none",))["warning"]
        n_p += w["overloads"]
        for k in keys:
            for m in tp[k]:
                tp[k][m] += w[k][m]
    print(f"  With hot spells that last days (weather persistence 0.7), six feeders, {n_p} overloads:")
    for k, name in (("model", "FeederFlex warning"), ("yesterday", "yesterday over the bar"),
                    ("yesterday_weather", "yesterday x weather"), ("no_weather", "meters, no weather")):
        c, fa = tp[k]["caught"], tp[k]["false_alarms"]
        print(f"    {name:22s} caught {c:3d} ({c / max(n_p, 1):.0%}), false alarms {fa:3d}")
    print("  A meter on the transformer itself sees every overload, but only as it happens; this warning comes at"
          " 12:00, 6 hours before the evening peak. The overloads here are mild; failures are not modelled.")
    print("\n## No shortage, six feeders: transformer-minutes above rating per evening, no control -> FeederFlex")
    for sd in (7, 8, 9, 10, 11, 12):
        x = F.compare(F.FeederParams(budget_frac=None, seed=sd))["policies"]
        print(f"  seed {sd}: {x['none']['dt_overload_min']:.1f} -> {x['feeder']['dt_overload_min']:.1f}, highest DT"
              f" load {x['none']['dt_peak_load_pct']:.0f}% -> {x['feeder']['dt_peak_load_pct']:.0f}%")
    rn["policies"]["none"]["homes"] = rn["homes"]
    money(rn["policies"]["none"], rn["policies"]["feeder"])

    print("\n## Shared solar battery at the substation (charged 06:00-15:00 only from solar above what the homes use then,"
          " 2-hour, 90% round trip, discharged from the noon forecast). Dark minutes per home per evening")
    print("  The battery-only line is rotating cuts plus the battery; FeederFlex line is fair sharing plus the battery.")
    from feederflex import economics as E
    for b in (0.8, 0.6, 0.45):
        for e in (0, 500, 1000, 2000):
            x = F.compare(F.FeederParams(budget_frac=b, storage_kwh=e), policies=("rotate", "feeder"))["policies"]
            ro, ff = x["rotate"], x["feeder"]
            print(f"  power {int(b * 100)}%, battery {e:4d} kWh: battery only {_avg(ro, 'total_dark_min'):5.1f},"
                  f" battery + FeederFlex {_avg(ff, 'total_dark_min'):5.1f} (trips {_avg(ff, 'trips_per_evening'):.2f},"
                  f" homes dark >30 min {ff['homes_dark_over_30_min_pct']:.1f}%), battery gives back"
                  f" {ff['storage']['discharged_kwh_per_evening']:.0f} kWh of {ff['storage']['charged_from_solar_kwh_per_evening']:.0f} kWh charged")
    for e in (500, 1000, 2000):
        c = E.storage_cost(e)
        print(f"  cost of {e} kWh: Rs {c['capex_rs']['low'] / 1e7:.2f}-{c['capex_rs']['high'] / 1e7:.2f} crore, Rs"
              f" {c['net_per_home_per_month_rs']['low']}-{c['net_per_home_per_month_rs']['high']} per home a month after"
              f" what moving solar into the evening earns ({c['gross_per_home_per_month_rs']['low']}-"
              f"{c['gross_per_home_per_month_rs']['high']} before)")
    for e in (500, 1000):
        x = F.compare(F.FeederParams(budget_frac=0.6, storage_kwh=e, storage_hours=4), policies=("rotate", "feeder"))["policies"]
        print(f"  same at 60% but a 4-hour battery ({e} kWh, half the power): battery only {_avg(x['rotate'], 'total_dark_min'):.1f},"
              f" battery + FeederFlex {_avg(x['feeder'], 'total_dark_min'):.1f}")
    x = F.compare(F.FeederParams(budget_frac=0.6, storage_kwh=500, solar_start="2020-06-01"), policies=("rotate", "feeder"))["policies"]
    print(f"  same at 60% in cloudy June, 500 kWh: battery only {_avg(x['rotate'], 'total_dark_min'):.1f}, battery + FeederFlex"
          f" {_avg(x['feeder'], 'total_dark_min'):.1f} (only {x['feeder']['storage']['charged_from_solar_kwh_per_evening']:.0f} kWh a day to charge from)")
    print("  Battery size is set by the power short, not by homes: at 80% a 500 kWh 2-hour battery with plain rotating"
          " cuts is already near zero, so fair sharing adds little there. Fair sharing matters when the battery is"
          " smaller than the shortage (60% and 45%), and the battery does nothing for transformer overloads on hot evenings.")

    print("\n## Batteries at the most-warned transformers, hot evening (no shortage), 20 kWh each, used only above 95% of rating")
    for label, m in (("typical transformers", (1.0, 1.2)), ("older, heavily loaded", (0.85, 1.0))):
        for e, nn in ((0, 0), (20, 5), (20, 0)):
            x = F.compare(F.FeederParams(budget_frac=None, rating_margin=m, dt_storage_kwh=e, dt_storage_n=nn))["policies"]
            no, ff = x["none"], x["feeder"]
            where = "none" if e == 0 else (f"on {nn} transformers" if nn else "on all 20")
            print(f"  {label}, battery {where}: overload min battery only {no['dt_overload_min']:.1f},"
                  f" battery + FeederFlex {ff['dt_overload_min']:.1f}; lowest voltage {no['lv']['lowest_voltage_pu']:.3f}"
                  f" -> {ff['lv']['lowest_voltage_pu']:.3f} pu")
    print("  A 20 kWh transformer battery costs about Rs 3 lakh, twice a new 100 kVA transformer (Rs 1.44 lakh), so"
          " for overload alone the warning plus limits is cheaper; transformer batteries pay only where a"
          " transformer cannot be replaced soon.")

    print("\n## Wire losses and voltage on all 20 transformers and their low-voltage lines, 15:00-01:00 (modelled)")
    print("  Fitted from the 3-phase load flow in lv_check.py (100 kVA, three 400 m overhead feeders, phases 40/33/27%),"
          " scaled to each transformer's rating; not measured.")
    for label, kw in (("hot evening, typical", dict(budget_frac=None)),
                      ("hot evening, older transformers", dict(budget_frac=None, rating_margin=(0.85, 1.0))),
                      ("power 60%", dict(budget_frac=0.6)), ("power 60% + 1 MWh battery", dict(budget_frac=0.6, storage_kwh=1000))):
        x = F.compare(F.FeederParams(**kw))["policies"]
        print(f"  {label}: " + "; ".join(
            f"{k} {v['lv']['losses_kwh_per_evening']:.0f} kWh ({v['lv']['losses_pct_of_energy']:.2f}%), lowest"
            f" {v['lv']['lowest_voltage_pu']:.3f} pu, {v['lv']['minutes_below_094_pu']:.1f} min below 0.94"
            for k, v in x.items()))
    print("  Losses rise with energy delivered: serving more homes in a shortage means more losses, not fewer. Peak"
          " shaving lowers loss per kWh only slightly here (I squared R at about 2.5%). A substation battery does not"
          " cut transformer or low-voltage losses; only load lowered at the transformer does.")
