# Feeder Flex prototype

A working prototype of the Feeder Flex controller from Phase 1, with a live optimiser, a REST API and a web dashboard. One feeder with 150 simulated homes in 4 tiers, one shared 20 kWh / 10 kW battery, 60 kWp solar, and a DISCOM evening import limit (14 kW by default).

The controller keeps feeder import under the evening limit, runs the shared battery, and delays flexible loads (pumps, geysers, ACs). Fair rule: every house gets at least 95% of its basic load (lights, fan, phone charging, fridge) every day. The basic circuit is never switched by the controller.

## Run

```
./run.sh            # creates .venv, builds the frontend if needed, serves http://localhost:8000
```

Or with Docker: `docker build -t feederflex . && docker run -p 8000:8000 feederflex`.

Tests: `cd backend && ../.venv/bin/python -m pytest` (16 tests, about 20 s). Frontend dev: `cd frontend && npm run dev` (proxies /api to port 8000).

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
  api.py         FastAPI app, also serves frontend/dist
frontend/        Vite + React + TypeScript + Recharts: DISCOM view, Co-op operator, Household app (English/Marathi), Compare
```

API: `POST /api/sim/start`, `GET /api/sim/state`, `POST /api/sim/step?n=`, `POST /api/sim/fault`, `GET /api/compare`, `GET /api/capsweep`, `GET /api/household/{id}`, `GET /api/economics`, `GET /api/meta`.

Fail-safe: `POST /api/sim/fault {"active": true}` takes the controller down. The basic circuits are never switched by it. Flexible loads run unmanaged and the battery follows a local greedy rule. Because the DISCOM limit is then not managed, basic-load dark minutes appear in the evening. This is the honest cost of a controller failure; the claim is that lights do not go off because of the controller.

## Reproduced numbers

Run on simulated solar, 7 days, 14 kW limit (test file `backend/tests/test_headline.py`). Minutes dark per evening on the Phase 1 reference basis, T1 / T4:

| policy | reference | this code |
|---|---|---|
| none | 44 / 44 | 45 / 45 |
| greedy | 31 / 2 | 31 / 2 |
| profit | 66 / 0 | 66 / 0 |
| fair | 8 / 8 | 9 / 8 |

ENS: 735 kWh (none) to 614 kWh (all battery policies). The evening-limit sweep matches `RESULTS.md` (none 33/24/17/5, profit T1 19/9/0/0, ENS 428/284/156/1 at 20/25/30/40 kW).

### Units problem in the Phase 1 minutes (important)

`sim_reference/human.py` divides summed evening kW by `steps * 0.25` instead of `steps`, so its "mean basic draw per household" is 4 times too big (T1 370 W instead of 92 W) and every "minutes of dark" figure is 4 times too small. Correct values: none about 178 min, greedy 125/8 (T1/T4), profit 263/0, fair about 35/33 min per evening. The ranking and the ENS numbers are unchanged. The app shows the corrected minutes by default, with a switch in the header for the Phase 1 basis. Phase 1 documents that quote "44 minutes" and similar need checking.

## Simulated vs real

| item | status |
|---|---|
| Households, demand profiles | simulated (4 tiers, 12 archetypes, seed 42) |
| Meter readings | simulated; `CsvReplayMeters` is an untested stub for real data |
| Solar | simulated by default (Phase 1 comparable). Optional real PVGIS hourly data for Nashik 2020 (`data/solar_nashik_pvgis.csv`, EU JRC PVGIS), choose "Public data" in the operator view |
| DISCOM limit | assumed 14 kW evening limit; sweep 14 to 50 kW |
| Economics | assumptions from `economics.py`; Rs3.97/unit is the co-op fee, not an MSEDCL tariff |
| Battery, LP, MPC | real code; solve time about 50 to 80 ms per step on this machine |

## Honest limits

- Forecast is exact. The controller sees the true demand and solar for the next 24 h; there is no forecast error model. The grey band on the DISCOM chart is an assumed plus or minus 8%, for display only.
- Flexible load that is not served in the peak is counted as not served (ENS). No rebound later in the night is modelled, so "flexible load delayed" is an upper bound on lost energy and says nothing about when it is served.
- Load shifting is shown as battery kWh moved out of the 18:00 to 23:00 window and flexible kWh delayed. No peak-reduction percentage is claimed.
- Above the 95% floor the LP is degenerate, so tier differences of 1 to 2 minutes are tie-breaking noise.
- The fair rule raises the number of interruptions (shorter, more frequent). Whether households prefer that is not known.
- At 20 kWh the system is limited by evening power, not solar energy, so the solar knob changes little.
- Per-house status comes from 12 archetype groups, so houses in one group show identical status.
- Household bill, solar credit and CFA depend on virtual net metering and PM Surya Ghar eligibility, which are unverified.
- Single-user live state: one simulation per server process.
- Marathi strings were written by the author and need review by a native speaker before any field use.
