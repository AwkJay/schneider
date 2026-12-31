# FeederFlex prototype: results

All numbers below come from the code in this repo. Nothing is typed in by hand. Each table has the command that prints it. Commands are run from `prototype/backend` with `../.venv/bin/python`.

## Method

- One simulated feeder with 150 houses in 4 tiers (T1 poorest to T4 upper), 12 house groups, seed 42.
- 60 kWp solar and one shared 20 kWh / 10 kW battery.
- Solar is either simulated (default) or real PVGIS hourly data for Nashik 2020 (EU JRC PVGIS, 1443 kWh/kWp/yr). Load is always simulated.
- 7 days, 15-minute steps (672 steps). The controller is a rolling MPC: 24 h look-ahead, re-solved every 6 h, LP solved with HiGHS.
- The DISCOM evening limit applies from 18:00 to 23:00. It caps what the feeder can import.
- Four policies: `none` (no battery), `greedy`, `profit` (battery serves the highest-paying load first) and `fair` (every house keeps at least 95% of its basic load each day).
- Minutes dark = unmet basic-load energy divided by the tier's mean basic evening draw per household, averaged per evening.
- ENS = energy not served (basic plus flexible), kWh over the week.
- SAIFI-style interruptions = number of runs, over the 7 days, where a house group gets under half its basic load.

## Where the calibrated limit comes from

Prayas ESMI measured about 18 minutes of average evening (5 to 11 pm) outage in rural Maharashtra (source in `docs/EVIDENCE.md`, row 1; data from 2016 to 2019).

We search for the evening limit at which the no-battery case gives 18 minutes dark per evening for the average household, with everything else unchanged. Bisection with the real engine gives **40.7 kW** (40.653 before rounding; no battery then gives 17.9 minutes).

```
cd backend && ../.venv/bin/python scripts/calibrate_esmi.py
```

This takes about 10 s. The same number is stored as `CALIBRATED_CAP_KW` in `feederflex/engine.py` and checked by a test.

## Calibrated case (40.7 kW, simulated solar)

Minutes dark per evening, 7-day average:

| policy | T1 | T2 | T3 | T4 | ENS kWh | SAIFI T1 | SAIFI T4 |
|---|---|---|---|---|---|---|---|
| none | 18 | 18 | 18 | 18 | 75 | 0 | 0 |
| greedy | 0 | 0 | 0 | 0 | 1 | 0 | 0 |
| profit | 0 | 0 | 0 | 0 | 1 | 0 | 0 |
| fair | 0 | 0 | 0 | 0 | 1 | 0 | 0 |

```
../.venv/bin/python scripts/results_tables.py --cap 40.7
```

What this says: at a typical rural evening limit the 20 kWh battery covers the whole shortfall for any policy. Profit and fair give the same result here, so the profit-vs-fair gap is 0 minutes. SAIFI is 0 because the no-battery cuts are shallow (about 18 minutes spread over the evening, never under half of the basic load). The fair rule only matters when scarcity is deep, see the stress test. Without the battery, all 7 evenings are affected for T1.

## Stress test (14 kW, simulated solar)

| policy | T1 | T2 | T3 | T4 | ENS kWh | SAIFI T1 | SAIFI T4 |
|---|---|---|---|---|---|---|---|
| none | 178 | 178 | 178 | 178 | 735 | 7 | 7 |
| greedy | 125 | 101 | 63 | 9 | 614 | 7 | 0 |
| profit | 263 | 0 | 0 | 0 | 614 | 7 | 0 |
| fair | 35 | 37 | 38 | 33 | 614 | 21 | 19 |

```
../.venv/bin/python scripts/results_tables.py --cap 14
```

- Profit-first dispatch gives the poorest tier 263 minutes dark, which is worse than no battery (178). The fair rule brings that to 35, and T4 pays with 33 instead of 0.
- ENS is the same (614 kWh) for all three battery policies. The fair rule changes who gets the light, not how much is lost.
- The fair rule raises the interruption count (21 against 7 for T1): shorter but more frequent cuts. Whether households like that is not known.
- At 14 kW the mean evening demand is about 35 kW, so the limit is about 40% of it. This is a hard case, chosen to show the effect.

## Cap sweep (simulated solar)

Minutes dark per evening for T1, and ENS:

| limit kW | none | profit | fair | ENS none (kWh) | ENS fair (kWh) |
|---|---|---|---|---|---|
| 14 | 178 | 263 | 35 | 735 | 614 |
| 20 | 133 | 75 | 0 | 548 | 428 |
| 25 | 98 | 34 | 0 | 404 | 284 |
| 30 | 67 | 0 | 0 | 276 | 156 |
| 40 | 20 | 0 | 0 | 85 | 1 |
| 50 | 0 | 0 | 0 | 3 | 0 |

```
../.venv/bin/python scripts/results_tables.py --sweep       # about 35 s
```

The same data is cached in `feederflex/sweep_cache.json` (regenerate with `../.venv/bin/python -m feederflex.precompute`). T4 stays at 0 for the profit policy at every limit, so the poorest tier carries all of the shortfall. Only the fair rule spreads it.

## PVGIS solar (Nashik 2020), same cases

Stress test, 14 kW:

| policy | T1 | T2 | T3 | T4 | ENS kWh | SAIFI T1 | SAIFI T4 |
|---|---|---|---|---|---|---|---|
| none | 177 | 177 | 178 | 178 | 744 | 7 | 7 |
| greedy | 124 | 100 | 62 | 9 | 612 | 7 | 0 |
| profit | 263 | 0 | 0 | 0 | 612 | 7 | 0 |
| fair | 41 | 35 | 32 | 39 | 612 | 23 | 24 |

Calibrated case, 40.7 kW: none 18 on every tier with ENS 88 kWh; the three battery policies give 0 on every tier with ENS 1 kWh.

```
../.venv/bin/python scripts/results_tables.py --cap 14   --solar public
../.venv/bin/python scripts/results_tables.py --cap 40.7 --solar public
```

The results are close to the simulated-solar ones. The fair rule differs by up to 9 minutes between tiers (41 for T1, 32 for T3) because the LP has many equal-cost answers above the 95% floor, so a few minutes between tiers is tie-breaking and not a finding. Evening solar is zero, so the solar source changes little.

## Solve times

Mean time of one LP solve for the fair and profit policies on this laptop: 40 to 62 ms (about 44 ms typical). A full 7-day run is about 5 to 6 s including setup. The Phase 1 claim of about 0.34 s per solve is therefore met with a wide margin on this machine. A Raspberry Pi will be slower and has not been tested.

The solve time is printed in the last column of the Compare table in the app and in the `solve_ms_mean` field of `GET /api/compare`.

## Reproduce everything

```
cd prototype && ./run.sh                                  # app on http://localhost:8000
cd backend
../.venv/bin/python scripts/calibrate_esmi.py             # calibrated limit and 4-policy table
../.venv/bin/python scripts/results_tables.py --cap 14    # stress test
../.venv/bin/python scripts/results_tables.py --sweep     # cap sweep
../.venv/bin/python scripts/results_tables.py --cap 14 --solar public
../.venv/bin/python -m pytest                             # asserts these numbers
```

## Limits

- The load is simulated (4 tiers, 12 archetypes). It is calibrated, not measured from real meters.
- The 18 minute target is a rural Maharashtra average from Prayas ESMI (voltage data, 2016 to 2019). It is an average over many locations, not a measurement on one feeder. Mapping it to a kW limit assumes the outage comes only from a fixed evening import limit, which is a simplification.
- The forecast is perfect. The controller sees the true demand and solar for the next 24 h. Real forecasts have errors, and results will be worse.
- Delayed flexible load is counted as unserved. No rebound later in the night is modelled, so ENS is an upper bound on lost energy.
- Above the 95% floor the LP has many equal answers, so tier differences of a few minutes are tie-breaking.
- Interruption counts (SAIFI-style) come from our own definition. We do not quote MSEDCL SAIFI or SAIDI.
- Single seed (42). No Monte-Carlo run, so no confidence intervals.


## Update, 28 Dec 2026: EV hub, smart-meter caps, honest floor, forecast error

What changed in the code:

- **EV hub (optional, off by default).** 15 e-rickshaws plug in between 18:00 and 22:00 (random per vehicle) and leave at 06:00, 6 kWh each at the wall, 1.2 kW chargers; plus a 20 kWh/day swap rack whose packs come back between 08:00 and 20:00. Every vehicle must be charged by 06:00 (a hard completion target in the LP). Unmanaged hubs charge on plug-in. Profit-first sells charging at plug-in at a premium; the fair rule gets no premium and a small push away from 17:00-24:00. All hub numbers are assumptions (energy per vehicle: PTI 2019 Delhi figure of 7-10 units/day, we use 6).
- **Wiring.** `meter_cap` (default): each home has a smart meter whose load cap the controller sets, so each home group can be served separately and basic load is protected before heavy appliances. `hub_only`: only the hub chargers and the T3/T4 heavy-appliance spurs can be switched; any further shortfall is shed by the feeder with the same share for every home.
- **Honest 95% floor.** Every finished group-day is recorded. Days below 95% are counted, logged and sent to the home as a notice. The household screen no longer rounds 94.6% up to 95%.
- **Battery.** A cost of Rs 0.10/kWh on charge and discharge stops the LP from charging and discharging in the same step (was 33 of 96 steps per plan, now 0).
- **Forecast error.** `forecast_noise` gives each re-forecast a shared load bias, a per-step error and a solar bias. The controller now corrects the plan in real time: flexible load first, then less charging, extra battery, EV charging, and basic load last.
- **Sustainability.** Solar used, CO2 avoided (solar used times the CEA grid factor 0.716 kg/kWh, FY2022-23), EV kWh in the 18:00-23:00 peak and in 09:00-17:00.
- **App.** Opens on the 20 kW shortage preset. Five presets, a live "being delayed now" notice, and the public-solar sweep is no longer served from the simulated-solar cache.
- **Tests.** The failing fair-rule test now checks properties (spread, energy served, far below profit-first) instead of exact minutes. 36 tests pass.

The original headline numbers are unchanged: 14 kW gives 178 (none), 263 (profit) and 32 to 39 (fair) minutes for T1 to T4; 20 kW gives 133, 75 and 0.

New: the 95% promise is not always kept at 14 kW. The fair rule keeps it on 82 of 84 group-days; the worst day is 88.8%. The app and the log now say so.

```
cd backend && ../.venv/bin/python scripts/results_ev.py      # about 4 minutes
```

### No hub, 14 kW and 20 kW (the original feeder, re-run)

| case | T1 | T2 | T3 | T4 | ENS kWh | promise kept (group-days) | worst day % | EV kWh 18-23 h | EV kWh 9-17 h | worst vehicle ready % | solar used % |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 14.0 kW none | 178 | 178 | 178 | 178 | 735 | 0/84 | 77.6 | - | - | - | 54 |
| 14.0 kW greedy | 125 | 101 | 63 | 9 | 614 | 21/84 | 83.7 | - | - | - | 54 |
| 14.0 kW profit | 263 | 0 | 0 | 0 | 614 | 63/84 | 66.0 | - | - | - | 59 |
| 14.0 kW fair | 32 | 37 | 39 | 35 | 614 | 82/84 | 88.8 | - | - | - | 59 |
| 20.0 kW none | 133 | 133 | 133 | 133 | 548 | 0/84 | 82.9 | - | - | - | 54 |
| 20.0 kW greedy | 75 | 47 | 14 | 0 | 428 | 47/84 | 89.6 | - | - | - | 54 |
| 20.0 kW profit | 75 | 0 | 0 | 0 | 428 | 77/84 | 68.6 | - | - | - | 59 |
| 20.0 kW fair | 0 | 0 | 0 | 0 | 428 | 84/84 | 100.0 | - | - | - | 59 |

### EV hub preset, smart-meter caps, 25 kW

| case | T1 | T2 | T3 | T4 | ENS kWh | promise kept (group-days) | worst day % | EV kWh 18-23 h | EV kWh 9-17 h | worst vehicle ready % | solar used % |
|---|---|---|---|---|---|---|---|---|---|---|---|
| none | 142 | 142 | 142 | 142 | 586 | 0/84 | 81.9 | 206 | 93 | 100 | 57 |
| greedy | 86 | 60 | 23 | 0 | 466 | 42/84 | 88.4 | 206 | 93 | 100 | 57 |
| profit | 229 | 4 | 0 | 0 | 598 | 63/84 | 68.0 | 338 | 94 | 100 | 63 |
| fair | 0 | 0 | 0 | 0 | 284 | 84/84 | 100.0 | 0 | 98 | 100 | 63 |

### Same hub, switches at hub and heavy appliances only, 25 kW

| case | T1 | T2 | T3 | T4 | ENS kWh | promise kept (group-days) | worst day % | EV kWh 18-23 h | EV kWh 9-17 h | worst vehicle ready % | solar used % |
|---|---|---|---|---|---|---|---|---|---|---|---|
| none | 72 | 71 | 72 | 72 | 586 | 0/84 | 90.3 | 206 | 93 | 100 | 57 |
| greedy | 52 | 52 | 52 | 51 | 466 | 0/84 | 92.7 | 206 | 93 | 100 | 57 |
| profit | 20 | 20 | 20 | 20 | 450 | 84/84 | 96.3 | 190 | 94 | 100 | 63 |
| fair | 0 | 0 | 0 | 0 | 284 | 84/84 | 100.0 | 0 | 101 | 100 | 63 |

### Smart-meter caps against switches at hub and heavy appliances only

| case | T1 | T2 | T3 | T4 | ENS kWh | promise kept (group-days) | worst day % | EV kWh 18-23 h | EV kWh 9-17 h | worst vehicle ready % | solar used % |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 14 kW profit meter_cap | 263 | 0 | 0 | 0 | 614 | 63/84 | 66.0 | - | - | - | 59 |
| 14 kW profit hub_only | 73 | 73 | 72 | 72 | 614 | 0/84 | 89.8 | - | - | - | 59 |
| 14 kW fair meter_cap | 32 | 37 | 39 | 35 | 614 | 82/84 | 88.8 | - | - | - | 59 |
| 14 kW fair hub_only | 73 | 73 | 72 | 72 | 614 | 0/84 | 89.7 | - | - | - | 59 |
| 20 kW + hub profit meter_cap | 258 | 68 | 0 | 0 | 688 | 52/84 | 66.0 | 276 | 94 | 100 | 63 |
| 20 kW + hub profit hub_only | 65 | 65 | 64 | 64 | 586 | 0/84 | 91.0 | 174 | 94 | 100 | 63 |
| 20 kW + hub fair meter_cap | 0 | 0 | 0 | 0 | 428 | 84/84 | 100.0 | 0 | 98 | 100 | 63 |
| 20 kW + hub fair hub_only | 13 | 13 | 13 | 13 | 428 | 84/84 | 96.9 | 0 | 101 | 100 | 63 |

### Hub with no shared battery (smart charging and meter caps only)

| case | T1 | T2 | T3 | T4 | ENS kWh | promise kept (group-days) | worst day % | EV kWh 18-23 h | EV kWh 9-17 h | worst vehicle ready % | solar used % |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 25 kW none | 142 | 142 | 142 | 142 | 586 | 0/84 | 81.9 | 206 | 93 | 100 | 57 |
| 25 kW profit | 238 | 90 | 0 | 0 | 665 | 44/84 | 68.0 | 285 | 94 | 100 | 58 |
| 25 kW fair | 3 | 2 | 3 | 2 | 404 | 84/84 | 97.4 | 0 | 92 | 100 | 58 |
| 30 kW none | 115 | 115 | 115 | 115 | 476 | 0/84 | 85.1 | 240 | 93 | 100 | 57 |
| 30 kW profit | 210 | 30 | 0 | 0 | 573 | 55/84 | 69.9 | 338 | 94 | 100 | 58 |
| 30 kW fair | 0 | 0 | 0 | 0 | 276 | 84/84 | 100.0 | 0 | 93 | 100 | 58 |

### Limit sweep with the hub, smart-meter caps

| case | T1 | T2 | T3 | T4 | ENS kWh | promise kept (group-days) | worst day % | EV kWh 18-23 h | EV kWh 9-17 h | worst vehicle ready % | solar used % |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 20 kW none | 170 | 170 | 171 | 171 | 704 | 0/84 | 78.6 | 170 | 93 | 100 | 57 |
| 20 kW profit | 258 | 68 | 0 | 0 | 688 | 52/84 | 66.0 | 276 | 94 | 100 | 63 |
| 20 kW fair | 0 | 0 | 0 | 0 | 428 | 84/84 | 100.0 | 0 | 98 | 100 | 63 |
| 30 kW none | 115 | 115 | 115 | 115 | 476 | 0/84 | 85.1 | 240 | 93 | 100 | 57 |
| 30 kW profit | 169 | 0 | 0 | 0 | 487 | 66/84 | 70.0 | 372 | 94 | 100 | 63 |
| 30 kW fair | 0 | 0 | 0 | 0 | 156 | 84/84 | 100.0 | 0 | 95 | 100 | 63 |
| 40.7 kW none | 65 | 65 | 65 | 65 | 269 | 0/84 | 91.2 | 309 | 93 | 100 | 57 |
| 40.7 kW profit | 14 | 0 | 0 | 0 | 239 | 81/84 | 84.0 | 400 | 94 | 100 | 63 |
| 40.7 kW fair | 0 | 0 | 0 | 0 | 1 | 84/84 | 100.0 | 0 | 93 | 100 | 63 |

### Forecast error (fair rule), one noise seed each

| case | T1 | T2 | T3 | T4 | ENS kWh | promise kept (group-days) | worst day % | EV kWh 18-23 h | EV kWh 9-17 h | worst vehicle ready % | solar used % |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 20 kW, error 0% | 0 | 0 | 0 | 0 | 428 | 84/84 | 100.0 | - | - | - | 59 |
| 20 kW, error 5% | 2 | 2 | 2 | 2 | 448 | 84/84 | 98.7 | - | - | - | 58 |
| 20 kW, error 10% | 4 | 8 | 4 | 4 | 466 | 83/84 | 92.0 | - | - | - | 58 |
| 20 kW, error 20% | 12 | 12 | 13 | 17 | 497 | 77/84 | 88.9 | - | - | - | 58 |
| 25 kW + hub, error 0% | 0 | 0 | 0 | 0 | 284 | 84/84 | 100.0 | 0 | 98 | 100 | 63 |
| 25 kW + hub, error 5% | 0 | 0 | 0 | 0 | 307 | 84/84 | 100.0 | 0 | 95 | 100 | 62 |
| 25 kW + hub, error 10% | 0 | 0 | 0 | 0 | 328 | 84/84 | 100.0 | 0 | 97 | 100 | 62 |
| 25 kW + hub, error 20% | 1 | 1 | 1 | 2 | 365 | 84/84 | 96.5 | 0 | 98 | 100 | 62 |

Sustainability, hub preset, fair rule, 7 days: solar used 1438 of 2293 kWh (63%), CO2 avoided 1030 kg at 0.716 kg/kWh.

Hub economics (assumptions): capex Rs 1,034,000 (Rs 6,893 per home), cost Rs 25,914/month, hub fee Rs 2.0/kWh on 3,300 kWh/month = Rs 6,600/month, covers 25%. Gap shared by 150 homes: Rs 129/home/month.
Without the shared battery: capex Rs 473,000, cost Rs 14,751/month, covers 45%, gap Rs 54/home/month.

### What the new tables say

- **The hub makes the evening limit real, and smart charging is most of the fix.** At 25 kW with the hub, the poorest tier is dark 142 minutes with no control and 229 with profit-first (which sells the evening headroom to paying drivers). The fair rule gives 0 for every tier, moves all EV charging out of 18:00-23:00 (338 kWh to 0 over the week) and every vehicle still leaves charged.
- **Smart-meter caps matter when scarcity is deep.** With switches only at the hub and heavy appliances, darkness is shared equally whatever the policy. At 14 kW (no hub) the fair rule gives 73 minutes for everyone without meter caps, and 32 to 39 with them; at 20 kW with the hub, 13 against 0.
- **The same lever can be misused.** With meter caps, profit-first can target the poorest homes (263 or 258 minutes). This is the case for a published fairness rule: once smart meters give the DISCOM a per-home lever, someone has to decide who gets capped.
- **With the hub, the shared battery is optional.** With no battery at 25 kW the fair rule still gives 2 to 3 minutes, and at 30 kW 0.
- **Forecast error.** With 10% error the fair rule stays within the limit; at 20 kW (no hub) dark minutes rise from 0 to 4 to 8 and one group-day falls to 92%. With the hub the result holds up to 20% error (1 to 2 minutes).
- **Sustainability.** Over the week the fair rule uses 63% of the solar against 57% for the unmanaged hub. The CO2 figure counts all solar used, not only the extra.
- **Economics (assumptions).** A Rs 2/kWh service fee on hub charging covers about a quarter of battery plus controller costs, or about 45% without the battery. Hub fees alone do not bring the household fee to zero under these assumptions.

### Still not modelled

- Single seed, single feeder. No LV power flow, voltage or phase imbalance (a pandapower LV check is the next step). Rebound after a delay is not modelled. EV energy per vehicle and the hub fee are assumptions. Whether a given smart meter can set a load cap remotely must be checked with the DISCOM.


## Update 2, 28-29 Dec 2026

What changed:

- **The 229-minute headline rested on one assumption.** Profit-first values charging at plug-in at Rs 200/kWh (`ev_premium_rs`). At Rs 0 or 50 it gives 34 minutes. The headline is now against no control (142 to 0 with the hub, 178 to 32 without). Profit-first stays only as the misuse case, with the premium sweep below.
- **EV deadlines outranked basic load.** The cost of a vehicle not being ready was Rs 3000/kWh, above basic load (Rs 120). It is now Rs 100: above flexible home load, below basic load. A test checks that no EV charges in the evening while any home is short of basic load.
- **The real-time correction never gave spare room back.** When the forecast was too high, the controller now serves basic load first, then flexible load. With 20% forecast error at 20 kW, the poorest tier now gets 3 minutes instead of 12.
- **The fail-safe was not fair.** When the controller is down, the shortfall is now shared equally by every home (the app and the log say so). Under hub_only wiring, no control and greedy no longer favour any tier.
- **The daily 95% total used true demand.** It now uses metered demand so far plus the forecast for the rest of the day.
- **CO2 was gross.** The app labels it "CO2 from solar used (gross)". Compare shows the extra against no control: 120 kWh and 86 kg a week in the hub case. Solar export is not modelled.
- **Costs.** Updated with sources where found (EVIDENCE.md rows 16 to 19). The default hub case now has no battery and assumes an existing charging hub is upgraded. The household app shows no new fee in the hub case.
- **Voltage and phase balance.** New `scripts/lv_check.py` (pandapower, assumed network): see below.
- **Tests.** 40 pass.

### No hub, 14 kW and 20 kW (the original feeder, re-run)

| case | T1 | T2 | T3 | T4 | ENS kWh | promise kept (group-days) | worst day % | EV kWh 18-23 h | EV kWh 9-17 h | worst vehicle ready % | solar used % |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 14.0 kW none | 178 | 178 | 178 | 178 | 735 | 0/84 | 77.6 | - | - | - | 54 |
| 14.0 kW greedy | 125 | 101 | 63 | 9 | 614 | 21/84 | 83.7 | - | - | - | 54 |
| 14.0 kW profit | 263 | 0 | 0 | 0 | 614 | 63/84 | 66.0 | - | - | - | 59 |
| 14.0 kW fair | 32 | 37 | 39 | 35 | 614 | 82/84 | 88.8 | - | - | - | 59 |
| 20.0 kW none | 133 | 133 | 133 | 133 | 548 | 0/84 | 82.9 | - | - | - | 54 |
| 20.0 kW greedy | 75 | 47 | 14 | 0 | 428 | 47/84 | 89.6 | - | - | - | 54 |
| 20.0 kW profit | 75 | 0 | 0 | 0 | 428 | 77/84 | 68.6 | - | - | - | 59 |
| 20.0 kW fair | 0 | 0 | 0 | 0 | 428 | 84/84 | 100.0 | - | - | - | 59 |

### EV hub preset, smart-meter caps, 25 kW

| case | T1 | T2 | T3 | T4 | ENS kWh | promise kept (group-days) | worst day % | EV kWh 18-23 h | EV kWh 9-17 h | worst vehicle ready % | solar used % |
|---|---|---|---|---|---|---|---|---|---|---|---|
| none | 142 | 142 | 142 | 142 | 586 | 0/84 | 81.9 | 206 | 93 | 100 | 57 |
| greedy | 86 | 60 | 23 | 0 | 466 | 42/84 | 88.4 | 206 | 93 | 100 | 57 |
| profit | 229 | 4 | 0 | 0 | 598 | 63/84 | 68.0 | 338 | 94 | 100 | 63 |
| fair | 0 | 0 | 0 | 0 | 284 | 84/84 | 100.0 | 0 | 98 | 100 | 63 |

### Same hub, switches at hub and heavy appliances only, 25 kW

| case | T1 | T2 | T3 | T4 | ENS kWh | promise kept (group-days) | worst day % | EV kWh 18-23 h | EV kWh 9-17 h | worst vehicle ready % | solar used % |
|---|---|---|---|---|---|---|---|---|---|---|---|
| none | 142 | 142 | 142 | 142 | 586 | 0/84 | 81.9 | 206 | 93 | 100 | 57 |
| greedy | 113 | 113 | 113 | 113 | 466 | 0/84 | 85.1 | 206 | 93 | 100 | 57 |
| profit | 20 | 20 | 20 | 20 | 450 | 84/84 | 96.3 | 190 | 94 | 100 | 63 |
| fair | 0 | 0 | 0 | 0 | 284 | 84/84 | 100.0 | 0 | 101 | 100 | 63 |

### Smart-meter caps against switches at hub and heavy appliances only

| case | T1 | T2 | T3 | T4 | ENS kWh | promise kept (group-days) | worst day % | EV kWh 18-23 h | EV kWh 9-17 h | worst vehicle ready % | solar used % |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 14 kW profit meter_cap | 263 | 0 | 0 | 0 | 614 | 63/84 | 66.0 | - | - | - | 59 |
| 14 kW profit hub_only | 73 | 73 | 72 | 72 | 614 | 0/84 | 89.8 | - | - | - | 59 |
| 14 kW fair meter_cap | 32 | 37 | 39 | 35 | 614 | 82/84 | 88.8 | - | - | - | 59 |
| 14 kW fair hub_only | 73 | 73 | 72 | 72 | 614 | 0/84 | 89.7 | - | - | - | 59 |
| 20 kW + hub profit meter_cap | 258 | 68 | 0 | 0 | 688 | 52/84 | 66.0 | 276 | 94 | 100 | 63 |
| 20 kW + hub profit hub_only | 65 | 65 | 64 | 64 | 586 | 0/84 | 91.0 | 174 | 94 | 100 | 63 |
| 20 kW + hub fair meter_cap | 0 | 0 | 0 | 0 | 428 | 84/84 | 100.0 | 0 | 98 | 100 | 63 |
| 20 kW + hub fair hub_only | 13 | 13 | 13 | 13 | 428 | 84/84 | 96.9 | 0 | 101 | 100 | 63 |

### Hub with no shared battery (smart charging and meter caps only)

| case | T1 | T2 | T3 | T4 | ENS kWh | promise kept (group-days) | worst day % | EV kWh 18-23 h | EV kWh 9-17 h | worst vehicle ready % | solar used % |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 25 kW none | 142 | 142 | 142 | 142 | 586 | 0/84 | 81.9 | 206 | 93 | 100 | 57 |
| 25 kW profit | 238 | 90 | 0 | 0 | 665 | 44/84 | 68.0 | 285 | 94 | 100 | 58 |
| 25 kW fair | 3 | 2 | 3 | 2 | 404 | 84/84 | 97.4 | 0 | 92 | 100 | 58 |
| 30 kW none | 115 | 115 | 115 | 115 | 476 | 0/84 | 85.1 | 240 | 93 | 100 | 57 |
| 30 kW profit | 210 | 30 | 0 | 0 | 573 | 55/84 | 69.9 | 338 | 94 | 100 | 58 |
| 30 kW fair | 0 | 0 | 0 | 0 | 276 | 84/84 | 100.0 | 0 | 93 | 100 | 58 |

### Limit sweep with the hub, smart-meter caps

| case | T1 | T2 | T3 | T4 | ENS kWh | promise kept (group-days) | worst day % | EV kWh 18-23 h | EV kWh 9-17 h | worst vehicle ready % | solar used % |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 20 kW none | 170 | 170 | 171 | 171 | 704 | 0/84 | 78.6 | 170 | 93 | 100 | 57 |
| 20 kW profit | 258 | 68 | 0 | 0 | 688 | 52/84 | 66.0 | 276 | 94 | 100 | 63 |
| 20 kW fair | 0 | 0 | 0 | 0 | 428 | 84/84 | 100.0 | 0 | 98 | 100 | 63 |
| 30 kW none | 115 | 115 | 115 | 115 | 476 | 0/84 | 85.1 | 240 | 93 | 100 | 57 |
| 30 kW profit | 169 | 0 | 0 | 0 | 487 | 66/84 | 70.0 | 372 | 94 | 100 | 63 |
| 30 kW fair | 0 | 0 | 0 | 0 | 156 | 84/84 | 100.0 | 0 | 95 | 100 | 63 |
| 40.7 kW none | 65 | 65 | 65 | 65 | 269 | 0/84 | 91.2 | 309 | 93 | 100 | 57 |
| 40.7 kW profit | 14 | 0 | 0 | 0 | 239 | 81/84 | 84.0 | 400 | 94 | 100 | 63 |
| 40.7 kW fair | 0 | 0 | 0 | 0 | 1 | 84/84 | 100.0 | 0 | 93 | 100 | 63 |

### Forecast error (fair rule), one noise seed each

| case | T1 | T2 | T3 | T4 | ENS kWh | promise kept (group-days) | worst day % | EV kWh 18-23 h | EV kWh 9-17 h | worst vehicle ready % | solar used % |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 20 kW, error 0% | 0 | 0 | 0 | 0 | 428 | 84/84 | 100.0 | - | - | - | 59 |
| 20 kW, error 5% | 2 | 2 | 2 | 2 | 430 | 84/84 | 98.7 | - | - | - | 58 |
| 20 kW, error 10% | 4 | 4 | 4 | 4 | 430 | 84/84 | 97.9 | - | - | - | 58 |
| 20 kW, error 20% | 3 | 4 | 4 | 4 | 430 | 84/84 | 98.3 | - | - | - | 58 |
| 25 kW + hub, error 0% | 0 | 0 | 0 | 0 | 284 | 84/84 | 100.0 | 0 | 98 | 100 | 63 |
| 25 kW + hub, error 5% | 0 | 0 | 0 | 0 | 289 | 84/84 | 100.0 | 0 | 95 | 100 | 62 |
| 25 kW + hub, error 10% | 0 | 0 | 0 | 0 | 293 | 84/84 | 100.0 | 0 | 97 | 100 | 62 |
| 25 kW + hub, error 20% | 0 | 0 | 0 | 0 | 291 | 84/84 | 100.0 | 0 | 97 | 100 | 62 |

### Profit-first depends on its EV premium (hub, 25 kW, T1 minutes dark)

| EV premium Rs/kWh | 0 | 50 | 100 | 200 |
|---|---|---|---|---|
| T1 minutes | 34 | 34 | 101 | 229 |

### Other random seeds (T1 minutes dark per evening)

| case | seed 42 | seed 1 | seed 2 | seed 3 | seed 4 |
|---|---|---|---|---|---|
| hub 25 kW, no control | 142 | 145 | 150 | 145 | 141 |
| hub 25 kW, fair rule | 0 | 0 | 0 | 0 | 0 |
| 14 kW, no control | 178 | 179 | 184 | 181 | 178 |
| 14 kW, fair rule | 32 | 34 | 42 | 39 | 34 |

What the controller adds, hub preset, 7 days: 120 kWh more solar used than no control, 86 kg CO2 (solar export not modelled).

Sustainability, hub preset, fair rule, 7 days: solar used 1438 of 2293 kWh (63%), CO2 avoided 1030 kg at 0.716 kg/kWh.

### Hub economics (mostly assumptions, see economics.py)

| case | capex Rs | cost Rs/month | fee Rs/kWh | hub fee + DF incentive Rs/month | covered % | break-even fee Rs/kWh | gap Rs/month per transformer |
|---|---|---|---|---|---|---|---|
| existing hub upgraded, no battery | 649,000 | 11,077 | 2 | 7,208 | 65 | 3.17 | 3,869 |
| existing hub upgraded, no battery | 649,000 | 11,077 | 3 | 10,508 | 95 | 3.17 | 569 |
| existing hub upgraded, 20 kWh battery | 1,364,000 | 25,734 | 2 | 7,208 | 28 | 7.61 | 18,526 |
| existing hub upgraded, 20 kWh battery | 1,364,000 | 25,734 | 3 | 10,508 | 41 | 7.61 | 15,226 |
| new hub (attendant, rent), no battery | 649,000 | 31,077 | 2 | 7,208 | 23 | 9.23 | 23,869 |
| new hub (attendant, rent), no battery | 649,000 | 31,077 | 3 | 10,508 | 34 | 9.23 | 20,569 |

### Low-voltage check (assumed network, `scripts/lv_check.py`)

Evening of day 6, 18:00-23:00, 20 steps. Network: see the docstring (assumed).
| case | lowest voltage (pu) | steps below 0.94 pu | worst unbalance (%) | worst-phase transformer loading (%) | evening losses (kWh) |
|---|---|---|---|---|---|
| no hub, every load as wanted, no limit | 1.002 | 0 of 20 | 0.5 | 69 | 4.1 |
| hub on one phase, unmanaged, no limit | 0.817 | 14 of 20 | 4.9 | 132 | 15.8 |
| hub spread on 3 phases, unmanaged, no limit | 0.972 | 0 of 20 | 0.5 | 84 | 7.6 |
| hub on one phase, fair rule at 25 kW | 1.019 | 0 of 20 | 0.3 | 35 | 2.6 |
| hub spread on 3 phases, fair rule at 25 kW | 1.019 | 0 of 20 | 0.3 | 35 | 2.6 |

What it says: an unmanaged hub on one phase at the end of a 400 m feeder takes the tail voltage to 0.82 pu (the CEA limit is 0.94) and loads that phase of a 100 kVA transformer to 132%. With the fair rule at 25 kW, EV charging leaves the evening, and the lowest voltage is 1.02 pu with 35% loading. Evening losses fall from 15.8 to 2.6 kWh, partly because less load is served in the evening. The network is assumed, not surveyed, and homes are spread evenly along the feeders.

### Still not modelled

Deferred pumps, geysers and ACs are counted as not served, not moved (only EV and swap-rack energy moves). The evening limit is known in advance. No export of solar. Per-home meter trips are not simulated: the cap is applied to each group of homes as a smooth limit.


## Update 3, 29 Dec 2026 (numbers superseded by Update 4): the whole feeder (fair sharing across 20 transformers, and a noon overload warning)

New code: `backend/feederflex/feeder.py`, `forecast.py`, `scripts/results_feeder.py`, `tests/test_feeder.py`, API `GET /api/feeder`, and the first tab in the app ("Whole feeder (DISCOM)"). Full tables: `docs/feeder_results.txt` (`cd backend && PYTHONPATH=. ../.venv/bin/python scripts/results_feeder.py`, about 45 s). What changed because of it is listed at the end.

**Set-up (all synthetic).** One 11 kV feeder with 20 transformers and 3,100 homes, one third each in poorer, mixed and richer areas. Each home is simulated on its own: the four tiers' load profiles from `scenario.py`, a lognormal home size (sigma 0.5), lognormal 15-minute noise (sigma 0.3) and a heat effect above 33 °C that is larger for richer homes (assumed). 28 hot-season days: 14 to fit the forecast, 14 test evenings (18:00 to 23:00) that are scored. Transformer rating = its typical evening peak on the training days times 1.0 to 1.2, in kW (a real rating is in kVA; power factor is not modelled).

**What the controller may use.** Only what a DISCOM has: each smart meter's past 15-minute total readings, the 11 kV feeder meter at the substation, the weather forecast, transformer ratings and the feeder budget. It does not know how much of a home's load is basic. That hidden share is used only to score the result, and a test checks that scrambling it does not change any limit sent. During a shortage the meters of limited evenings show limited demand, so the forecast uses the last week before the shortage.

**Policies, on the same evenings and the same feeder budget.**
- `rotate`: today's practice. Whole transformers are switched off in turn, in blocks of 1 hour (or 2), chosen from the noon forecast so the rest fits the budget. (MSEDCL sheds whole 11 kV feeders; rotating transformers inside one feeder is the closest fair comparison on one feeder.)
- `per_dt`: smart-meter limits on every home, with the feeder budget split between transformers in proportion to forecast load.
- `feeder` (FeederFlex): every home keeps the same lifeline of 300 W; the feeder budget goes to all lifelines first, then the rest is shared in proportion to forecast load; no transformer above its rating less the forecast error margin. If even the lifelines do not fit, every lifeline is cut by the same share.

**How a limit behaves (deliberately not generous).** Limits are fixed for one hour, so a meter gets a new limit up to 5 times per evening. A home that draws more than its limit trips. 8 in 10 tripped homes switch heavy load off: they are dark 5 minutes and keep under the limit for the rest of the evening. The others trip three times and lock out for 30 minutes (Eskom's rule), then try again. A home whose basic load alone is above its limit trips even when it cooperates. Rebound after 23:00 is not modelled; deferred flexible energy is reported instead.

### Rotating cuts against meter limits (budget 60% of the typical evening peak, seed 7)

| per home per evening | rotate | per_dt | FeederFlex |
|---|---|---|---|
| minutes fully dark, average | 76 | 15 | 13 |
| minutes fully dark, poorest / richest tier | 76 / 76 | 8 / 24 | 5 / 26 |
| basic load lost (minutes), poorest / richest tier | 90 / 90 | 30 / 59 | 20 / 66 |
| dark minutes, poorer / mixed / richer area | 76 / 76 / 76 | 20 / 13 / 12 | 10 / 13 / 17 |
| meter trips per home | 0 | 2.6 | 2.2 |
| homes dark more than 30 min / worst single home | 100% / 77 | 16% / 96 | 12% / 82 |
| transformer-minutes above rating, all 20 | 23 | 0 | 0 |

What it says, and what it does not:
- Most of the gain comes from using meter limits instead of switching whole transformers off. `per_dt` gets most of it, so it is its own line and is not credited to the feeder-wide layer. The feeder-wide layer adds protection for poorer areas (10 dark minutes instead of 20) and keeps every transformer under its rating.
- "Every home keeps its lights" is not what the model shows. Basic load lost falls by about 78% for the poorest homes (90 to 20 minutes) and 27% for the richest (90 to 66): with an equal 300 W lifeline, a richer home's fridge and fans can be above it. This is a choice for the regulator. Allowances from each home's own history (tested below) protect richer homes and hurt the poorest.
- About 12% of homes are still dark more than 30 minutes; these are homes that keep tripping their meter. The worst home (82 min) is slightly worse off than under rotation (77). Under a 15-minute reconnect the worst home reaches 239 minutes.
- At 80% (a milder, more common shortage) rotation leaves every home dark 24 minutes; FeederFlex 0.7 for the poorest and 12 for the richest, 0.6 trips per home.

| case (budget 60% unless shown) | rotate dark, all | FeederFlex dark, poorest / richest | FeederFlex basic lost, poorest / richest | trips |
|---|---|---|---|---|
| budget 80% | 24 | 0.7 / 12 | 4 / 25 | 0.6 |
| budget 45% | 120 | 15 / 45 | 52 / 116 | 5.0 |
| 500 W lifeline | 76 | 6 / 25 | 23 / 64 | 2.3 |
| allowance from own history | 76 | 18 / 14 | 50 / 16 | 3.5 |
| half of homes ignore limits after a trip | 76 | 8 / 46 | 27 / 87 | 3.1 |
| 15-minute reconnect after a trip | 76 | 10 / 63 | 36 / 118 | 2.2 |
| one limit for the whole evening | 76 | 5 / 29 | 22 / 73 | 2.5 |
| 2-hour cut blocks for rotate | 88 | 5 / 26 | 20 / 66 | 2.2 |
| 3 in 4 homes have a meter, feeder meter correction | 76 | 9 / 27 | 29 / 70 | 3.0 |
| 10% unmetered load or theft, feeder meter correction | 76 | 6 / 29 | 25 / 75 | 2.6 |
| curved heat effect in the data | 76 | 5 / 26 | 20 / 68 | 2.2 |
| seeds 8, 9, 10 | 79 to 83 | 5 to 6 / 27 to 29 | 20 to 24 / 67 to 80 | 2.4 to 2.7 |

- Missing meters and theft. Without any correction, 3 in 4 homes metered makes the feeder run 470 kWh per evening over budget (rotation 394), because nobody sees a quarter of the load. One ratio from the substation's 11 kV feeder meter (RDSS feeder meters) fixes the budget for both. A ratio per transformer (DT meter or energy audit) changes little more in these runs, because the missing load is spread evenly; with theft concentrated on some transformers it would matter.
- With a 15-minute reconnect a trip costs as much as a short cut and the richest homes lose more basic load than under rotation (118 against 90). The reconnect delay is a meter setting the DISCOM controls, so it must be short.
- Deferred flexible energy is about 880 kWh per evening at 60% (rotation defers 530 and loses more basic load). If much of it comes back at 23:00, the feeder needs a staged release of limits; not modelled.

**No shortage, only overloads.** With no control the 20 transformers add up to 40 overloaded minutes per evening. With limits only on transformers the noon forecast warns about, 3. Homes lose at most 0.4 dark minutes on average.

### Noon overload warning, scored on the 14 test days only

Forecast for each home and 15-minute step: the mean of the same step over the last 7 days, times a weather factor (1 + beta x heat today) / (1 + beta x mean heat of the last 7 days), heat being degrees above 33 °C. Beta is fitted on training days. A transformer is warned if its forecast evening peak is above (1 - e) x rating, e being the median forecast error on training days (about 3%). A test checks that changing test days does not change the fit.

| six feeders, 1,680 transformer-evenings, 138 overloads | caught | false alarms | missed | right when it warns |
|---|---|---|---|---|
| FeederFlex: meters + weather forecast | 98 (71%) | 63 | 40 | 61% |
| Yesterday's meter total was over the rating | 17 (12%) | 129 | 121 | 12% |
| Yesterday's meter total x weather factor | 92 (67%) | 164 | 46 | 36% |
| Meters only, no weather | 24 (17%) | 83 | 114 | 22% |

- The weather is what matters. A rule that scales yesterday by the same weather factor catches nearly as many overloads; FeederFlex's edge over it is fewer false alarms (63 against 164).
- The warning comes at 12:00 for 18:00 to 23:00, 6 hours ahead. A meter on the transformer itself sees every overload, but only as it happens, and about 97% of Indian transformers have no communicating meter (EVIDENCE.md row 22).
- The overloads are mild: median 2 to 5% above rating, at most 31%. "Minutes above rating" is not the same as failures; a hot-spot temperature model would be needed to claim fewer failures.
- It is circular in one way: the synthetic demand was built with a heat effect and the forecast assumes one. With a curved heat effect in the data, it caught 31 of 32 overloads but with 66 false alarms. With 3 in 4 homes metered: 13 of 15, 27 false alarms (15 with a per-transformer correction). It needs real 15-minute meter data and transformer ratings to validate.

### What changed next
- The controller no longer knows each home's basic share; every home gets an equal 300 W lifeline (or its own-history allowance, as a tested alternative).
- Trips are stricter: three tries and a 30-minute lockout for homes that do not cut load; basic load lost is counted for tripped homes.
- Limits change at most once an hour (about 4 per home per evening), not every 15 minutes.
- During a shortage, forecasts use the last unconstrained week.
- New cases: missing meters, unmetered load or theft, with and without a correction from the feeder or transformer meter; a curved heat effect; one limit per evening; reporting of the worst home, homes dark over 30 minutes and deferred energy.
- Fixed: a crash with 1 or 2 transformers; the API now accepts budgets of 40 to 100% only and caches on exact values.

### Still not modelled at feeder level
Cold-load pickup when a transformer comes back after a rotating cut (it would make rotate worse). Rebound of deferred load after 23:00. Phase imbalance inside each transformer (see the LV check for one transformer). Meter communication failures. Transformer temperature and ageing. The feeder budget is known at noon. Cost of the analytics and of sending limits. MERC approval for limiting homes' load (none found; EVIDENCE.md rows 16, 27, 28).

## Update 4, 29 Dec 2026: solar, after 23:00, transformer heat and rupees, the family's side

This update replaces the Update 3 headline numbers. Tables: `docs/feeder_results.txt` (`results.ps1` on Windows, or `cd backend && PYTHONPATH=. ../.venv/bin/python scripts/results_feeder.py`, about 3 minutes). Everything is simulated unless a line says otherwise.

**What changed in the model.**
- The window is 15:00 to 23:00, then 23:00 to 01:00 when limits are released. Scores are for 18:00 to 23:00.
- A substation solar plant (as in MSKVY 2.0, EVIDENCE row 42) with real hourly output from PVGIS for Nashik, 2020 (April from 15 April; "June" from 1 June for monsoon clouds), 1,055 kWp, about the feeder's typical evening peak. The feeder budget is grid power plus solar; the controller forecasts solar from yesterday and corrects it every hour. A missing solar file now stops the run instead of silently using zero.
- Two limits per home per evening: one for 15:00 to 18:00 and one for 18:00 to 23:00, so the noon message can name tonight's limit. A home that kept under its first limit can trip again when the second, lower one arrives (the first version wrongly let such homes off; with hourly limits that error hid a lot: hourly limits now give 14.8% of homes dark over 30 minutes, against 4.3% with two limits).
- Automatic reconnect after a trip is 2 minutes, so a cooperative trip is a "short interruption" under MERC's 2021 rules (3 minutes or less, EVIDENCE row 38). Three tries then a 30-minute lockout is unchanged; that lockout is a sustained interruption.
- 1% of homes are on a medical-device register and are never limited (as in Australia's life-support register; no Indian rule found, EVIDENCE row 40). Rotation cannot spare them because it switches the whole transformer.
- After 23:00, 60% of the deferred heavy energy comes back over the next 2 hours, most of it early (a 1-hour rebound, used in an earlier version, asked for more power in the first 15 minutes than all heavy appliances on the feeder ever draw, so it is kept only as a sensitivity). "Staged" release raises each transformer's limits every 15 minutes only as far as its noon forecast, plus a 20% safety margin, leaves room under its rating; it does not see the live load (the first version did, which a DISCOM cannot). "Instant" lifts all limits at 23:00.
- Optional: a limiter that acts on the highest draw inside the 15 minutes (motor start-up), and an opt-in contract where only enrolled homes are limited on a hot evening.
- A transformer heat model in the style of IEC 60076-7 with IS 1180 values (hot spot 98 C at rated load and 50 C ambient; ageing doubles every 6 C; EVIDENCE row 43).
- The noon warning multiplies its forecast by a peak factor fitted on the training days, and the limits now use the same test, so the transformers the warning flags are the ones that get limits (before, the limits used the forecast without the factor, so on some feeders a third of warned transformers got none).
- The "yesterday" rule is now judged against the same bar as the model, (1 - e) times the rating (before, it had to beat the full rating, which made it look worse than it is).

**Which case to lead with.** Deep feeder-wide shortages are now rare (EVIDENCE row 41), so the everyday case is a hot evening with enough power at the feeder and overloaded transformers. 80% of the typical peak is closer to a real short evening; 60% is a stress test.

**Hot evening, no shortage.** Overload minutes fall on every seed: 33 to 9 (seed 7), 85 to 14, 104 to 36, 65 to 33, 41 to 21, 25 to 5 (352 to 119 in all, 66% less). Homes are dark about 0.1 minutes and trip 0.01 times an evening, so a false alarm costs little. The noon warning caught 102 of 162 overloads (63%) on unseen days across six feeders, with 131 false alarms (right 44% of the time it warns). Judged against the same bar, yesterday's peak caught 50 (258 false), yesterday times the weather factor 88 (182 false), meters without weather 49 (121 false). With hot spells that last several days (day-to-day persistence 0.7), which is closer to real heat waves, the gap narrows: FeederFlex 141 of 191 with 147 false alarms, yesterday times weather 140 with 225, yesterday alone 107 with 264. So the honest claim is: about as many overloads caught as the best simple rule, with a third fewer false alarms, 6 hours ahead. If only some homes sign the opt-in contract, overload minutes on seed 7 fall less: 33 to 13 with half or 1 in 4 of the homes, 17 with 1 in 10. The default ratings (1.0 to 1.2 times each transformer's typical evening peak) make overloads mild (median 2 to 3% above rating). With older, more heavily loaded transformers (ratings 0.85 to 1.0 times the peak) 761 transformer-minutes above rating fall to 13, the warning catches 192 of 197 (59 false), and homes are dark about 2 minutes with 0.4 trips; at 0.7 to 0.9, 2,144 fall to 1, homes dark about 5 minutes with 1.2 trips. Weak points: the default weather forecast error (1.2 C) is optimistic; at 1.8 C the warning caught 86 of 162 on the six feeders (153 false alarms) and overload minutes fell only from 352 to 181, and at 2.5 C it caught only 4 of 17 on seed 7; and the heat effect was built into the synthetic data, so the real-data test matters.

**Short evening (seed 7).** At 80% of the typical evening peak: rotating cuts 25 minutes dark per home, FeederFlex 3.6. At 60% (stress test): rotation 78 minutes for every home, medical-register homes too; FeederFlex 9.5 on average (3.7 poorest, 17.0 richest), worst home 56. The lifelines do not all fit at 60%, so every one is cut by the same share: the limits sent are 232 to 269 W (about 260 W), and at 45% about 165 W, so "300 W" holds only on milder evenings. Other results at 60%: 4.3% of homes over 30 minutes, 2.8 trips per home, no transformer above rating, medical-register homes 0, about 3,500 home-hours of darkness avoided on the feeder. Basic load lost: 17 minutes (poorest) to 59 (richest), against 90 for everyone under rotation. At 45%: 16.9 against 120.

**Energy, not only darkness.** FeederFlex serves slightly less energy than rotation on a short evening (3,333 against 3,455 kWh at 60%; 3,992 against 4,159 at 80%), because one limit for 18:00 to 23:00 has to fit the peak hour and the shoulder hours go partly unused; more is moved to after 23:00 (983 kWh at 60%). It trades a little energy for far fewer dark minutes and no whole-transformer cuts.

**The two assumptions a pilot must measure first.** (1) How many tripped homes then keep under their limit: with half instead of 8 in 10, the richest homes are dark 39 minutes and 32% of homes over 30 minutes. (2) What the limiter sees: the model compares the limit with 15-minute averages, but a real limiter acts within seconds, so motor start-up (fridge, cooler, pump) trips it more often. If the highest draw inside the 15 minutes is 1.3 times the mean, trips rise from 2.8 to 4.6 per home and darkness to about 15 minutes; at 1.6 times, 6.4 trips and about 19 minutes (still far below rotation's 78). A limiter that averages over 60 seconds, which CEA's meter settings allow, would reduce this.

**Solar changes the afternoon, not the evening.** With no plant, the normal plant or twice the plant, evening darkness is identical, because the shortage is after sunset and there is no storage. Monsoon clouds in June change nothing at 45% either, and correcting the solar forecast every hour moves darkness by less than a minute. If homes move 20% of their heavy evening use into 15:00 to 18:00 (the noon message asks for this), 870 instead of 752 kWh of the plant's output is used on the feeder rather than flowing back up the 11 kV line, and darkness falls slightly. MSKVY plants are built for farm-load feeders, so a residential feeder plant is an assumption. A battery is what would carry solar into the evening (the one-transformer part of the app).

**After 23:00.** With deferred load coming back over 2 hours, lifting every FeederFlex limit at once leaves 61 to 125 transformer-minutes above rating on the six feeders (rotation's own after-cut rush: 0 to 4). The staged release keeps every transformer under rating on all six (0 minutes; 4 to 38 without the 20% margin, which was chosen on seeds 7 to 10), the feeder at about 98% of its typical evening peak, and nothing is still waiting at 01:00. If everything came back within 1 hour, lifting at once would give 383 minutes on seed 7 and the staged release still 0. The price is that some heavy appliances run later. This matters only on a short evening; on a hot evening without a shortage almost nothing is held back.

**Heat and rupees.** At the simulated loads the hottest transformer reaches 62 to 87 C in the normal cases (98 C only with the most overloaded transformers and no control), so insulation ageing is small: about 0.02 equivalent hours a hot evening saved for all 20 transformers, worth about Rs 1 a year. Even the overloaded case (ratings 0.7 to 0.9) only goes from 3.7 to 1.4 equivalent hours an evening. A 100 kVA transformer at 150% for 3 hours at 38 C after a day at 70% reaches 111 C and uses 5.6 equivalent hours (Rs 4); only if it had already been at 150% for hours does it reach 126 C and 72 hours (Rs 47). So the rupee case rests on avoided failures, and the share caused by overload is unknown (ICA calls overloading "one of the root causes" and gives no share). With Maharashtra's failure rate of 8.85% (1.77 failures a year on 20 transformers) and Rs 37,830 to 47,113 per failure (80% repaired, 20% replaced at MSEDCL's 2024-25 rate; EVIDENCE row 44):

| overload-driven share of failures | saving a year per feeder if half are prevented |
|---|---|
| 10% | Rs 3,348 to 4,170 |
| 25% | Rs 8,370 to 10,424 |
| 50% | Rs 16,740 to 20,848 |

This is small. For scale, the national programme already pays the meter contractor Rs 22 to 29 lakh a year for the feeder's 3,100 meters (Rs 60 to 79 per meter a month). The cost of FeederFlex itself (analytics, SMS, compensation) is not estimated. The obvious alternative is upgrading transformers (Rs 1.44 lakh for a 100 kVA unit): the warning log shows which transformers overload most often, so FeederFlex also helps pick which ones to upgrade first. The case is fairness and fewer whole-transformer cuts, not transformer savings.

**Real data.** I looked for open 15-minute Indian household data. The best is CEEW's Mathura and Bareilly smart-meter data (about 100 homes, 3-minute readings, 2019 to 2021, CC0; EVIDENCE row 46). The build machine's network blocked the download, so the warning has not been tested on it. `backend/scripts/realdata/run_all.py` downloads it with Open-Meteo temperatures (CC BY 4.0), groups real homes into made-up transformers of 10 homes, blanks out steps when the supply itself was off, adds a 1.2 C error to the noon temperature, and runs the same warning test. It was run once on simulated data in the same file format to check it works; those numbers are not results. Prayas eMARC (115 homes) has non-commercial terms and was not used.

**Rules and the route to a pilot (checked at source, EVIDENCE rows 36 to 41, 47 to 49).** MERC's 2024 demand-flexibility regulations have no sandbox and no direct load control; the draft regulations describe demand response as consumers "agreeing to modulate their load shapes through a contract with the licensee" (EVIDENCE row 39; the final text was not checked for that wording). The Ministry of Power's draft Rights of Consumers (Amendment) Rules of March 2026, reported to add a demand-response framework and a peak time-of-day rate for homes, were not checked here. So there are two routes, and they must not be mixed. For the everyday overload case: opt-in contracts, with an incentive (MERC already gives homes a daytime rebate of Rs 0.80 to 1.00 per kWh from 9 am to 5 pm, as reported for the March 2025 order), counted toward MSEDCL's demand-flexibility portfolio. For a declared shortage, where all homes would be limited instead of whole feeders cut: a MERC order under Section 23 of the Electricity Act, which lets the Commission regulate supply for "equitable distribution", used as an emergency power and not as pilot approval; such an order would also have to amend MERC's approved load-shedding protocol (feeders grouped A to G by loss levels) for the pilot feeder, since an equal lifeline cuts across loss-based priority. A 300 W lifeline is far below a home's sanctioned load, which is why the shortage case needs that order. The 2020 consumer rights rules do not define an interruption; MERC's 2021 rules count anything over 3 minutes as sustained, so a 2-minute reconnect is a short interruption, but the 30-minute lockout is a sustained one: the meter logs it and compensation under the rules is likely, which is a real cost (amounts not verified). Whether MSEDCL meters reconnect by themselves after a load-limit trip is not stated in its specification. Politics: MSEDCL dropped its prepaid billing plan in February 2025 after opposition and kept smart meters with time-of-day billing, so limits must be opt-in where possible, logged publicly, never used to collect dues, and come with a complaint route (MSEDCL helpline, then the Consumer Grievance Redressal Forum, then the Electricity Ombudsman). Open points: MERC's interruption definition refers to voltage at the supply terminals, so whether a meter trip counts is not settled; Reg 18.3 asks for a week's notice of scheduled outages, and a noon SMS gives six hours, which is a reason to treat limits as demand response and not as outages; the meter clause cited is from MSEDCL's 2020 prepaid meter specification, and the postpaid smart meters now going in were not checked; the daytime rebate already goes to every time-of-day home, so the opt-in incentive needs its own funding from the demand-flexibility programme; a medical register holds health data, so it needs consent under the DPDP Act 2023 and a yearly re-check. MSEDCL sheds load by whole 11 kV feeders, not by rotating transformers inside one feeder; rotating transformers is the closest comparison on one feeder. Deep feeder-wide shortages have become rare (peak shortfall 4.0% nationally in FY23, near zero in FY25; Maharashtra shed 2,357 MW in April 2022 and 0 in March 2025), so the common case is local transformer overload on hot evenings, and the shortage case is the emergency one.

**Still not modelled.** Phase imbalance and voltage. Power factor (ratings are in kW; at 0.9 a kVA rating would see more overloads). Meter communication failures and delays (CEA asks for load commands within 5 minutes for 95% of meters). Errors in which home sits on which transformer. How people actually respond to the noon message (the 20% shift is an assumption). Who keeps and audits the medical register. The Marathi text needs a native speaker's review. Whether a richer home's fridge above 300 W should be protected is a regulator's choice.

## Update 5, 30 Dec 2026: a shared solar battery, and wire losses and voltage

Why: fair limits share a shortage but add no energy, and the challenge asks for shared storage too. This update adds a battery at the substation that is charged only from solar the feeder does not need, and estimates wire losses and voltage on all 20 transformers. Everything here is simulated, on the same feeder and evenings as Update 4. Update 4's numbers do not change. Full tables: the last three sections of `docs/feeder_results.txt`.

**How the battery works.** 2-hour battery (500 kWh gives 250 kW), 90% round trip. It charges 06:00 to 15:00 only from the substation plant's solar above what the homes use at that time, never from the grid. At noon FeederFlex forecasts the evening shortfall (forecast demand minus grid allocation and solar) and plans the discharge in proportion to it, so the battery is spent where the gap is largest. The plan goes into the same budget the fair limits share. The battery-only line below is the same battery with today's rotating cuts, so it shows what fair sharing adds beyond storage.

| dark minutes per home per evening | no battery | 500 kWh | 1 MWh | 2 MWh |
|---|---|---|---|---|
| 80% power, battery + rotating cuts | 25.3 | 0.4 | 0.0 | 0.0 |
| 80% power, battery + FeederFlex | 3.6 | 0.2 | 0.1 | 0.1 |
| 60% power, battery + rotating cuts | 77.6 | 37.9 | 2.6 | 0.0 |
| 60% power, battery + FeederFlex | 9.5 | 3.6 | 0.3 | 0.1 |
| 45% power, battery + rotating cuts | 119.6 | 84.0 | 47.6 | 20.1 |
| 45% power, battery + FeederFlex | 16.9 | 9.0 | 4.5 | 2.0 |

What it says:
- On the common short evening (80%), a 500 kWh battery alone nearly ends the darkness (25 to 0.4 minutes). Fair sharing adds little there. Saying so plainly is part of the pitch.
- Fair sharing matters when the battery is smaller than the shortage. At 60% with 500 kWh: battery alone 38 minutes, battery plus FeederFlex 3.6 (trips per home 0.8, 0.3% of homes dark over 30 minutes). At 45% with 1 MWh: 48 against 4.5.
- With a battery as big as the shortage, both reach zero; FeederFlex is then slightly worse (0.1 minutes, 0.03 trips per home) because a few limits still bind.
- Cloudy days matter. In June there is only 281 kWh a day of spare solar for the 500 kWh battery: at 60%, battery alone 55 minutes, battery plus FeederFlex 5.9. In April the plant has about 1,425 kWh a day to spare, so a 2 MWh battery does not fill, and at 45% some darkness stays.
- Power matters as much as energy. A 4-hour battery of the same size (half the power) does worse: at 60%, 500 kWh gives 43 and 5.4 minutes, 1 MWh gives 19 and 2.8.
- The substation battery does nothing for transformer overloads on hot evenings, which are the common case. Those still need the noon warning and limits (33 to 9 overload minutes on seed 7).
- About half of the solar the battery stores in a 500 kWh case is used at 80% (251 of 500 kWh): the shortfall that evening is smaller than the battery.

**Cost (EVIDENCE rows 50 to 53).** Rs 11,900 to 16,500 per kWh built (IEEFA Dec 2026 all-in; Jaipur DISCOM distributed tender Aug 2026; plus 10% assumed for a 2-hour battery). 12-year life, 10% cost of capital, 2% upkeep a year and 300 cycles a year are assumptions. Earnings: stored solar (Rs 2.82 to 3.10 per kWh) replaces evening purchases (Rs 4 to 5).

| battery | cost to build | per home up front (3,100 homes) | per home a month, after earnings |
|---|---|---|---|
| 500 kWh | Rs 0.59 to 0.82 crore | Rs 1,919 to 2,661 | Rs 19 to 34 |
| 1 MWh | Rs 1.19 to 1.65 crore | about Rs 3,800 to 5,300 | Rs 38 to 67 |

The DISCOM would own or lease it and recover it in tariffs, as Delhi's regulator allowed for BSES Rajdhani's Kilokari and Shivalik batteries (about Rs 3 lakh per MW a month). Central viability gap funding (about Rs 18 lakh per MWh) is not counted; whether a feeder-sized battery qualifies is not known.

**Batteries at transformers (hot evening).** A 20 kWh battery at a transformer, used only above 95% of rating, cuts overloads: typical transformers 33 to 0 minutes with one on every transformer, 33 to 8.6 with one on the five most-warned. On older, heavily loaded transformers: 761 to 47 minutes with all 20 (FeederFlex alone 13). But a 20 kWh battery costs about Rs 3 lakh, twice a new 100 kVA transformer, so for overloads the warning plus limits is cheaper. Not in the main story.

**Wire losses and voltage (modelled).** Each transformer and its low-voltage lines use a curve fitted to the 3-phase load flow in `scripts/lv_check.py` (assumed 100 kVA network, three 400 m overhead lines, uneven phases), scaled to each transformer's rating (`scripts/fit_lv.py`). Losses 15:00 to 01:00 are 2.2% to 2.9% of energy delivered. On typical transformers no home goes below 0.94 pu. On older, heavily loaded transformers with no control the lowest voltage is 0.938 pu (1.1 minutes an evening below 0.94); with FeederFlex 0.966. Losses rise when more homes are served (60% with 1 MWh: 131 kWh against 101 without), so do not claim loss savings: the gain is voltage on overloaded transformers. A substation battery cannot cut transformer or low-voltage losses.

**Still not modelled.** Battery ageing, the battery failing on the evening it is needed, the battery's own space and protection, and any real loss or voltage measurement.

## Update 6, 31 Dec 2026: only some homes join, a slower meter, and what fair sharing adds

Run with `python scripts/results_optin.py` in `prototype/backend`. Same feeder model, all simulated. No headline number changes.

**Hot evening, only homes that joined get limits.** Minutes over rating, 20 transformers added up. The homes that join are picked at random.

| feeder (seed) | no limits | 1 in 4 homes joined | half joined | all homes |
|---|---|---|---|---|
| 7 (demo) | 33.2 | 12.9 | 12.9 | 8.6 |
| 8 | 84.6 | 28.9 | 22.5 | 13.9 |
| 9 | 103.9 | 54.6 | 50.4 | 36.4 |
| 10 | 65.4 | 42.9 | 36.4 | 33.2 |
| 11 | 40.7 | 27.9 | 25.7 | 21.4 |
| 12 | 24.6 | 5.4 | 5.4 | 5.4 |
| all six | 352.5 | 172.5 | 153.2 | 118.9 |

With 1 in 4 homes, overload time falls by about half (51%). This is for hot evenings only: in a declared shortage the model limits every home. A reward for joining is not modelled.

**Short evening, 60% supply, 500 kWh battery (seed 7).** Dark minutes per home. `per_dt` is a simple meter limit, split between transformers by forecast load.

| meter reconnects after | policy | all homes | poorer area | mixed area | richer area | worst home |
|---|---|---|---|---|---|---|
| 2 minutes | cuts in turn | 37.9 | 38.0 | 38.0 | 37.9 | 39 |
| 2 minutes | per_dt | 4.1 | 4.7 | 3.9 | 3.4 | 54 |
| 2 minutes | FeederFlex | 3.6 | 3.1 | 3.7 | 4.2 | 47 |
| 5 minutes | cuts in turn | 37.9 | 38.0 | 38.0 | 37.9 | 39 |
| 5 minutes | per_dt | 6.1 | 7.4 | 5.8 | 4.8 | 95 |
| 5 minutes | FeederFlex | 5.3 | 4.5 | 5.4 | 6.1 | 96 |

Most of the gain comes from limiting homes instead of cutting areas. Sharing across the whole feeder adds a little on average and mainly helps the poorer areas. The worst home is darker than with cuts in turn, because it keeps going over its limit.
