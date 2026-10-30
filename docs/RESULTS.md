# Feeder Flex prototype: results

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
