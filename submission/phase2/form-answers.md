# Feeder Flex: Phase 2 form answers (paste-ready)

Solo entrant: Awnikant Ajay, IIIT Kalyani. Placeholders to fill before submitting: `<REPO_URL>`, `<VIDEO_URL>`, `<LIVE_URL>`.
All numbers come from `prototype/docs/RESULTS.md`, `prototype/docs/EVIDENCE.md` and `sim_reference/economics.py`.

---

## Prototype stage (dropdown)

Recommended: **Working prototype / MVP**. I think this fits because the controller, the optimiser, the API and the three screens run end to end, but the homes and meters are simulated.

If that option is missing, pick in this order: "Functional prototype", "Proof of concept", "Prototype (software only)", "Simulation / pilot-ready design". Do not pick "Pilot" or "Deployed". Nothing runs on real hardware or a real feeder yet.

---

## What the prototype does, with key features built

I built a controller for one distribution transformer with 150 simulated homes, one shared 20 kWh / 10 kW battery and 60 kWp of solar. Every 15 minutes it keeps feeder import under the DISCOM evening limit (18:00 to 23:00), runs the battery and delays flexible loads (pumps, geysers, ACs). Every house keeps at least 95% of its basic load (lights, fan, phone charging, fridge) every day. The basic circuit is never switched, so if the controller fails the lights stay on.

Features built:
- Rolling MPC: 24 h look-ahead, 15-minute steps, re-plan every 6 h. The LP is solved with HiGHS in 40 to 62 ms per step on my laptop.
- Four policies for comparison: no battery, greedy, profit first and the fair rule.
- Fault mode: a button stops the controller. Basic circuits stay on and flexible loads run unmanaged.
- REST API (FastAPI) and a web app with a DISCOM view, a co-op operator view, a household app in Marathi and English, and a Compare page with the limit sweep.
- 19 automated tests that check the headline numbers.

Not built yet: the Raspberry Pi test, CT-clamp meter reading (a `CsvReplayMeters` stub exists and is untested), a forecast with errors, and a real DISCOM link.

---

## Solution architecture or flow diagram (image/PDF)

Upload `submission/phase2/architecture.pdf` (or `architecture.png`, 3200 x 1800). It shows the meters and CT clamps at the transformer, the edge controller (meter source, forecaster, LP with HiGHS, 95% fair-rule constraint, relay and battery commands, fail-safe), the shared battery and inverter, flexible loads, the DISCOM limit coming in and reports going out, the operator dashboard and the Marathi household app. Outline colour marks BUILT, SIMULATED or PLANNED parts. Data flow: meters every 15 min, re-forecast and re-plan every 6 h.

---

## Technologies used

- Backend: Python, FastAPI, uvicorn, NumPy, pandas, PuLP with HiGHS (highspy), pytest.
- Frontend: React, TypeScript, Vite, Recharts.
- Packaging: run.sh and a Dockerfile.
- Target hardware, planned: Raspberry Pi 5, SCT-013 CT clamps, ADS1115 ADC, PZEM-004T meter, relay module.

---

## Third-party integrations / APIs

None at run time. The app needs no cloud and no external API.
One data download, done once: PVGIS v5.2 (EU JRC) hourly solar series for Nashik, year 2020, via `https://re.jrc.ec.europa.eu/api/v5_2/seriescalc`. The csv is stored in the repo (`data/solar_nashik_pvgis.csv`). I checked irradiance against the NASA POWER API once and did not keep that data.

---

## Data used (source, real / sample / simulated)

| Data | Label | Source |
|---|---|---|
| Solar output, Nashik 2020, hourly | real (reanalysis-based model, not a measured plant) | PVGIS v5.2, EU JRC. Sum is 1443 kWh/kWp/yr (my calculation) |
| Household load, 150 homes, 4 tiers, 12 archetypes, seed 42 | simulated | My generator. No open Indian rural 15-minute load set with a clear licence was found |
| Meter readings | simulated | `SimulatedMeters` |
| DISCOM evening limit | calibrated | 40.7 kW chosen so that no battery gives about 18 min dark, matching Prayas ESMI. This is my modelling assumption |
| Rural evening outage, 18 min | real, 2016 to 2019, 73 locations | Prayas ESMI, https://energy.prayaspune.org/esmi-in-maharashtra (used as evidence and for calibration only) |
| Tariffs | real | MERC Case 75 of 2025 order |

---

## Demo video link

`<VIDEO_URL>`

## Live demo link

`<LIVE_URL>`

## Source code repo link

`<REPO_URL>`

## Presentation deck (PDF, max 15 slides)

Upload `submission/phase2/FeederFlex-Prototype-Deck.pdf` (15 slides).

## Screenshots zip

Zip the files in `submission/phase2/shots/`: `01-discom.png`, `02-operator.png`, `04-household-mr.png`, `05-compare.png`, plus `architecture.png`. All show the 14 kW stress test, fair rule, day 1 at 22:00, on the simulated feeder.

---

## The problem today, with numbers and evidence

Evening is when rural supply is weakest and demand peaks, and solar is zero. Prayas ESMI measured about 18 minutes of outage on an average rural Maharashtra evening (5 to 11 pm), against 7 minutes in other municipal areas and 3 in megacities. Rural sites also had about 3 outages a day and about 20 hours of normal-voltage supply, against close to 24 in cities. This is 73 locations with minute-wise voltage data from 2016 to 2019, so it is old (https://energy.prayaspune.org/esmi-in-maharashtra).

MERC's final Demand Flexibility and DSM Regulations 2024 ask DISCOMs for a flexibility obligation of 1.5% of previous-year peak in year 1, rising to 3.5% by year 5 (Statement of Reasons, https://merc.gov.in/wp-content/uploads/2024/11/SOR_MERC-DF-DSM-Regulations-2024.pdf). So DISCOMs will need tools to shift evening load.

When supply is short and a shared battery is run for profit, it can make things worse. In my 14 kW stress test the poorest tier is dark for 263 minutes per evening with profit-first dispatch, against 178 with no battery.

I could not verify MSEDCL SAIFI or SAIDI, so I do not quote any.

---

## Results achieved or expected, and how measured

Measured in my simulation: 150 homes, 20 kWh battery, 7 days of 15-minute steps (672 steps), seed 42. Metric: minutes dark per evening = unmet basic-load energy divided by the tier's mean basic evening draw (about 92 W for T1). Reproduce with the commands in `docs/RESULTS.md`.

Minutes dark per evening for the poorest tier (T1):

| Evening limit | No battery | Profit first | Fair rule |
|---|---|---|---|
| 40.7 kW (typical, calibrated to ESMI) | 18 | 0 | 0 |
| 20 kW (shortage) | 133 | 75 | 0 |
| 14 kW (stress test) | 178 | 263 | 35 |

At the typical limit a 20 kWh battery covers the gap under every policy, and energy not served falls from 75 to 1 kWh a week. The 40.7 kW is my calibration to the ESMI average. ESMI outages have many causes, so this is an assumption. On shortage evenings the fair rule decides who stays lit. Under the 14 kW stress test the fair rule gives T1 35 minutes and T4 33, against profit first at 263 and 0. Total energy not served is the same (614 kWh a week) for all battery policies. The rule changes who gets the light.

Trade-off: under stress the fair rule gives more short interruptions. T1 has 21 per week against 7 (SAIFI-style, my own definition: a run where a house group gets under half its basic load).

Limits: the load is simulated and the forecast is perfect, so real results will be worse. One seed only, no confidence intervals. Delayed flexible load is counted as lost, so energy not served is an upper bound. The Raspberry Pi is not tested. With real PVGIS solar the results stay within a few minutes of the simulated ones.

---

## Key success metric and the improvement shown

Metric: minutes of basic light lost per evening by the poorest tier (T1).
Improvement at a 20 kW limit: 133 minutes with no battery, 75 with profit-first dispatch, 0 with the fair rule. At 14 kW: 178, 263 and 35. Solve time 40 to 62 ms per 15-minute step.
I claim minutes of light and who gets them. I do not claim any income, welfare or health effect.

---

## Cost to build the prototype, and estimated cost to scale

Prototype build cost: the software is free and open source, so it cost Rs 0 in licences, and I used my own laptop. A bench hardware kit (Raspberry Pi 5, CT clamps, ADC, meter, relay board) is about **Rs 14,500** (estimate, prices from Indian retailers, Oct 2026). Item list and source links are in `costs.md`.

Cost to scale, per transformer with 150 homes, 60 kWp solar and a 20 kWh battery (`economics.py`, all 2026 INR assumptions):
- Full system: **Rs 45.1 lakh** (about Rs 30,067 per home), including solar, battery, hybrid inverter, 150 home controllers, feeder metering and edge box, protection and 10% contingency.
- Running cost: about **Rs 2.6 lakh a year**.
- Controller only (150 home units plus feeder metering and edge box): about **Rs 5.1 lakh**, before contingency.
- The battery is assumed at Rs 18,000/kWh installed. BNEF reports a global stationary pack price of $70/kWh (2025, pack only). I did not find a reliable installed price for India.

---

## Business model

A village co-op owns the system and recovers the cost through member fees. The fee is Rs 50 fixed plus Rs 3.97 per unit. This is the co-op's own fee and not an MSEDCL tariff. The MSEDCL FY27 residential tariff is Rs 5.56 per unit for 1 to 100 units and Rs 12.40 for 101 to 300 units, plus Rs 130 fixed.

With a 10-year loan at 10% and the PM Surya Ghar group subsidy (Rs 18,000 per kW on 60 kWp, amounts from secondary sources), the gross cost is Rs 446 per home per month. After the solar credit the poorest tier (48 units) pays about Rs 100 a month, the upper tier (225 units) about Rs 282. The credit uses the FY26 slab of Rs 5.74 per unit and needs virtual net metering, which I have not confirmed. With the FY27 slab of Rs 5.56 the poorest tier pays about Rs 104. Without any grant the gross cost is Rs 542 per home per month.

A second idea to test: give the DISCOM the load-shift and energy-not-served records it needs for the MERC flexibility obligation. I have not tested whether a DISCOM would pay for that.

---

## Plan for next steps (who uses it, rollout)

Who uses it: the DISCOM section engineer (sets the evening limit, reads reports), the co-op operator (checks the daily 95% for every house) and the households (read their own page in Marathi).

Rollout, my plan and not a commitment:
1. Now to 7 Dec 2026: submit repo, demo video, screenshots and deck.
2. Dec 2026 to Feb 2027: build the bench kit, run the controller on the Pi, measure solve time, switch a lamp with a relay.
3. Feb to Apr 2027: replace simulated load with real meter data, add a forecast with errors and re-check the results.
4. After that: find one co-op and one transformer with an MSEDCL engineer. Legal check on virtual net metering and on a co-op supplying its members comes first. Marathi text gets a native-speaker review before any field use.

---

## Broader impact

If it works on real feeders, poorer houses keep their lights for more minutes when evening supply is short, and the rule is fixed and can be checked. DISCOMs get a tool and a record for the MERC flexibility obligation. A shared battery also gives households a share without each buying an inverter and tubular battery (which costs about Rs 270 to 540 a month amortised for under 1 kWh of backup, IndiaMART listings, Sep 2026).

What I do not claim: any welfare, income or health benefit (Aklin et al., Science Advances 2017, found no such effect from small solar projects), any link between power cuts and heat deaths, or any result on a real site. I did not find an existing Indian shared-battery scheme with a per-house guarantee in my research, which is not proof that none exists.
