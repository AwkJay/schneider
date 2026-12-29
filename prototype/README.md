# FeederFlex prototype

**The story in one line.** On hot evenings, after solar has stopped, Indian distribution transformers overload, and in the rarer evenings when a feeder is short the DISCOM switches whole transformers off in turn, so every home on them loses lights and fans too. FeederFlex uses the smart meters India is already installing to do two things instead: at noon it predicts which transformers will overload tonight and asks homes to run heavy appliances in the afternoon, and in the evening it sets a limit on each home's meter so every home's limit includes the same lifeline, 300 W when the feeder can afford it (lights, fans, phone charging), and heavy appliances wait. It does not promise that no home goes dark: a home that goes over its limit trips for 2 minutes, and a richer home's fridge and fans can be above 300 W.

The app opens on **Whole feeder (DISCOM)**: 20 transformers, 3,100 simulated homes, today's rotating cuts against FeederFlex, the noon warning for each transformer, and how often that warning was right on days it was not fitted on (`docs/RESULTS.md`, Update 3). The other tabs zoom into one transformer with 150 homes, where a co-op battery, solar and an optional e-rickshaw hub can be added.

The one-transformer part: a live optimiser, a REST API and a web dashboard. 150 simulated homes on one transformer in 4 tiers, one shared 20 kWh / 10 kW battery, 60 kWp solar, and a DISCOM evening import limit (40.7 kW by default, 14 kW as a stress test).

In that co-op battery scenario (not the whole-feeder FeederFlex), the controller keeps feeder import under the evening limit, runs the shared battery, and delays flexible loads (pumps, geysers, ACs). Fair rule: every house gets at least 95% of its basic load (lights, fan, phone charging, fridge) every day when the feeder allows; days where it can't are counted and reported. Homes are controlled through a load cap on their smart meter, never below the basic load unless the feeder itself is short. If the controller fails, the caps are lifted. An optional e-rickshaw charging hub can be added; its charging is moved out of the evening peak and every vehicle is ready by 06:00.

## Run

```
./run.sh            # Linux/macOS: creates .venv, builds the frontend if needed, serves http://localhost:8000
```

On Windows (PowerShell): `powershell -ExecutionPolicy Bypass -File run.ps1`, or double-click `run.bat`. Tests: `powershell -ExecutionPolicy Bypass -File test.ps1`. A handover note for the next person (or Claude Code) is in `../HANDOVER.md`.

Or with Docker: `docker build -t feederflex . && docker run -p 8000:8000 feederflex`.

Tests: `cd backend && ../.venv/bin/python -m pytest` (all tests, about 3 minutes). Frontend dev: `cd frontend && npm run dev` (proxies /api to port 8000).

## Architecture

```
backend/feederflex/
  scenario.py    150 homes, demand, solar (simulated or PVGIS csv), grid limit  (ported from sim_reference)
  meters.py      MeterSource interface: SimulatedMeters now, CsvReplayMeters stub for CT-clamp / meter data
  dispatch.py    policies none / greedy / profit / fair; LP window solved with HiGHS (via PuLP)
  controller.py  rolling MPC: 24 h horizon, re-forecast and re-solve every 6 h, 15-min steps
  engine.py      steps the controller, keeps the log, per-house notices, fault mode
  metrics.py     dark minutes per tier, ENS, fairness gap, interruptions, import vs limit
  economics.py   fee Rs50 + Rs3.97/unit, per-tier monthly bill with PM Surya Ghar CFA case
  compare.py     all-policy comparison and evening-limit sweep (sweep_cache.json is precomputed)
  feeder.py      whole feeder: 20 transformers, home-by-home meter limits (equal lifeline, trips, lockout), rotating cuts
  forecast.py    noon forecast of each transformer's evening peak from home meter data and weather; overload warning
  api.py         FastAPI app, also serves frontend/dist
frontend/        Vite + React + TypeScript + Recharts: Whole feeder, One transformer, Co-op operator, Household app (English/Marathi), Compare
```

API: `GET /api/feeder?budget_pct=60`, `POST /api/sim/start`, `GET /api/sim/state`, `POST /api/sim/step?n=`, `POST /api/sim/fault`, `GET /api/compare`, `GET /api/capsweep`, `GET /api/household/{id}`, `GET /api/economics`, `GET /api/meta`.

Fail-safe: `POST /api/sim/fault {"active": true}` takes the controller down. The basic circuits are never switched by it. Flexible loads run unmanaged and the battery follows a local greedy rule. Because the DISCOM limit is then not managed, basic-load dark minutes appear in the evening. This is the honest cost of a controller failure in the co-op battery scenario. In the whole-feeder FeederFlex the meter limits themselves do trip homes; that cost is counted in the results.

## Reproduced numbers

### Whole feeder (synthetic, 20 transformers, 3,100 homes, 14 test evenings)

The common case is a hot evening with enough power at the feeder but overloaded transformers. The noon warning caught 102 of 162 overloads (63%) on unseen days across six simulated feeders, with 131 false alarms. The best simple rule (yesterday's peak scaled by the weather) caught 88 with 182 false alarms; with hot spells that last several days it catches about as many as FeederFlex (140 against 141), so the edge is a third fewer false alarms, 6 hours ahead. Limits on warned transformers cut the minutes above rating on every seed (352 to 119 over six feeders, 66% less; 33 to 9 on seed 7), while homes are dark about 0.1 minutes an evening. If only half of homes sign the opt-in contract, seed 7 falls to 13 instead of 9. With older, heavily loaded transformers the warning caught 192 of 197 and overload minutes fell from 761 to 13.

The rarer case is a short feeder. At 80% of the typical evening peak (seed 7), rotating transformer cuts leave every home dark 25 minutes; FeederFlex 3.6. As a stress test at 60%: rotation 78 minutes for every home; FeederFlex, with two limits per home (15:00 to 18:00 and 18:00 to 23:00), each including an equal lifeline (300 W when it fits; at 60% every lifeline is cut to about 260 W, at 45% to about 165 W), 9.5 minutes on average (poorest homes 4, richest 17), the 26 homes on a medical-device register never dark (77 minutes under rotation), and about 3,500 home-hours of darkness avoided on the feeder per evening. Basic load lost falls from 90 minutes to 17 for the poorest homes and to 59 for the richest. The cost is about 2.8 meter trips per home per evening (2-minute automatic reconnect), and 4.3% of homes are still dark more than 30 minutes. Two assumptions matter most and a pilot must measure them: if only half of tripped homes keep under their limit, 32% of homes are dark over 30 minutes; if the limiter reacts to motor start-up (1.3 times the 15-minute mean), trips rise to 4.6. After 23:00, lifting every limit at once would leave transformers 61 to 125 minutes above rating on six feeders; the staged release, which uses only the noon forecast plus a 20% margin, keeps them all under rating.

A shared battery at the substation, charged only from spare solar between 06:00 and 15:00 and spent where the noon forecast shows the gap, adds the energy fair sharing cannot. At 80% power a 500 kWh battery with plain rotating cuts already brings darkness down from 25 to 0.4 minutes, so fair sharing adds little there. When the battery is smaller than the shortage, fair sharing matters: at 60% with 500 kWh, battery alone 38 minutes, battery plus FeederFlex 3.6; at 45% with 1 MWh, 48 against 4.5. A 500 kWh battery costs about Rs 0.59 to 0.82 crore, Rs 19 to 34 per home a month after what it earns by moving solar into the evening (assumptions in `docs/RESULTS.md`, Update 5). It does nothing for transformer overloads on hot evenings. Modelled wire losses are 2.2% to 2.9% of energy; on older, heavily loaded transformers the lowest voltage rises from 0.938 to 0.966 pu with FeederFlex.

The substation solar plant (PVGIS hourly data, Nashik 2020) covers the afternoon but not the shortage, which starts after sunset: with no plant or twice the plant, evening darkness is the same. Its role in the story is the noon message: run heavy appliances between 3 and 6 pm.

At the simulated loads transformer insulation ageing is small, so the rupee case rests on avoided failures: Rs 3,348 to 20,848 a year per feeder if 10% to 50% of failures are overload-driven and half of those are prevented, against Rs 22 to 29 lakh a year in meter contractor fees that the national programme already pays. The controller uses only meter totals, the feeder meter, weather and ratings, not each home's hidden basic share. Details and limits: `docs/RESULTS.md`, Updates 4 and 5, and `docs/feeder_results.txt`. Real meter data: `backend/scripts/realdata/` (not yet run; needs normal internet).

### One transformer with a co-op battery

Full tables, commands and limits are in `docs/RESULTS.md`. Short version, 7 days, simulated solar, minutes dark per evening (T1 / T4):

| policy | calibrated, 40.7 kW | stress test, 14 kW |
|---|---|---|
| none | 18 / 18 | 178 / 178 |
| greedy | 0 / 0 | 125 / 9 |
| profit | 0 / 0 | 263 / 0 |
| fair | 0 / 0 | 35 / 33 |

ENS (kWh per week): 75 (none) and 1 (battery policies) when calibrated; 735 (none) and 614 (battery policies) under stress. The test file is `backend/tests/test_headline.py`.

Minutes dark = unmet basic-load energy divided by the tier's mean basic evening draw per household (about 92 W for T1 to 165 W for T4).

### Presets

- The app opens on the Shortage evening preset (20 kW). Two more presets add the e-rickshaw hub at 25 kW, with smart-meter caps or with switches only at the hub and heavy appliances. See `docs/RESULTS.md`, update of 28 Dec 2026.
- Typical rural evening (ESMI-calibrated): 40.7 kW evening limit. Prayas ESMI measured about 18 min of average evening outage in rural Maharashtra (`docs/EVIDENCE.md`); this is the limit at which the no-battery case gives 18 min for the average household. Find it again with `cd backend && ../.venv/bin/python scripts/calibrate_esmi.py`.
- Stress test: 14 kW evening limit. This is the hard case where profit-first dispatch leaves the poorest tier worse off than no battery and the fair rule matters.

At the calibrated limit the 20 kWh battery removes the shortfall for every policy, so profit and fair do not differ there.

The evening-limit sweep (14, 20, 25, 30, 40, 50 kW) is in `docs/RESULTS.md`.

## Simulated vs real

| item | status |
|---|---|
| Households, demand profiles | simulated (4 tiers, 12 archetypes, seed 42) |
| Meter readings | simulated; `CsvReplayMeters` is an untested stub for real data |
| Solar | simulated by default. Optional real PVGIS hourly data for Nashik 2020 (`data/solar_nashik_pvgis.csv`, EU JRC PVGIS), choose "Public data" in the operator view |
| DISCOM limit | calibrated to Prayas ESMI (40.7 kW) or 14 kW stress test; sweep 14 to 50 kW |
| Economics | assumptions from `economics.py`; Rs3.97/unit is the co-op fee, not an MSEDCL tariff |
| Battery, LP, MPC | real code; solve time about 50 to 80 ms per step on this machine |

## Honest limits

- Whole feeder: all homes, loads, weather and transformer ratings are synthetic. The heat effect was built into the data and the forecast assumes one, so the warning needs real meter data to validate. Overloads are mild and transformer failures are not modelled. No MERC order approving load limits on homes was found. The route: an opt-in demand-response contract inside MSEDCL's demand-flexibility portfolio for hot evenings, and a MERC order under Section 23 of the Electricity Act only for a declared shortage (RESULTS Update 4, EVIDENCE.md rows 36 to 39). Farm-pump transformers are outside RDSS smart metering.

- Forecast is exact by default. Set `forecast_noise` (Operator view: Forecast error) to add a load bias, per-step error and a solar bias; the controller then corrects its plan in real time. The grey band on the DISCOM chart is an assumed plus or minus 8%, for display only.
- Voltage and phase balance: `cd backend && ../.venv/bin/python scripts/lv_check.py` runs a 3-phase power flow on an assumed LV network (needs `pip install -r requirements-lv.txt`).
- Flexible load that is not served in the peak is counted as not served (ENS). No rebound later in the night is modelled, so "flexible load delayed" is an upper bound on lost energy and says nothing about when it is served.
- Load shifting is shown as battery kWh moved out of the 18:00 to 23:00 window and flexible kWh delayed. No peak-reduction percentage is claimed.
- Above the 95% floor the LP is degenerate, so tier differences of 1 to 2 minutes are tie-breaking noise.
- The fair rule raises the number of interruptions (shorter, more frequent). Whether households prefer that is not known.
- At 20 kWh the system is limited by evening power, not solar energy, so the solar knob changes little.
- Per-house status comes from 12 archetype groups, so houses in one group show identical status.
- Household bill, solar credit and CFA depend on virtual net metering and PM Surya Ghar eligibility, which are unverified.
- Single-user live state: one simulation per server process.
- Marathi strings were written by the author and need review by a native speaker before any field use.
