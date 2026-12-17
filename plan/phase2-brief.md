# Feeder Flex: Phase 2 (Prototype Round) brief for build agents

Deadline 7 Dec 2026. Solo entrant: Awnikant Ajay, IIIT Kalyani. Hackathon: Yuva Yodha Energy Tech 2026 (Schneider Electric India), Challenge 03 Grid Reliability.

## What Feeder Flex is (from Phase 1, already accepted)
A controller at one distribution transformer (Raspberry Pi class). Every 15 min it reads meters, keeps feeder import under the DISCOM evening limit, runs one shared co-op battery, delays flexible loads (pumps, geysers, ACs). Rule: every house gets >=95% of its basic load (lights, fan, phone charging, fridge) every day. Basic circuit is never switched, so if the controller fails lights stay on. Rolling MPC: 24 h horizon, re-forecast every 6 h. LP solves in ~0.34 s.
Reference sim (source of truth for numbers): `prototype/sim_reference/` (dispatch.py, scenario.py, run_week.py, cap_sweep.py, economics.py, human.py; RESULTS.md).
Headline numbers (must be reproduced by the prototype code, not hard-coded): 150 households / 4 tiers, 60 kWp solar, 20 kWh / 10 kW LFP battery, 14 kW evening limit. Minutes dark per evening T1/T4: no battery 44/44, greedy 31/2, profit 66/0, fair rule 8/8. ENS 735 -> 614 kWh/week. Fee Rs50 + Rs3.97/unit; T1 pays ~Rs100/month with PM Surya Ghar CFA.

## Claim discipline (hard rules)
- Claim minutes of light and who gets them. No welfare/income/health claims (Aklin et al. 2017 found no such effect from solar microgrids).
- Never "first in India"; say "no precedent identified in our research".
- Do not link Maharashtra heat deaths to power cuts.
- Every external number needs a source URL. Label every dataset as real / public sample / simulated.
- IEEE 33-bus 19.1% loss figure is a scale study, not a site result.

## Repo rules
- Repo: `prototype/` (git already initialised; identity AwkJay). Commit step by step as you finish logical pieces.
- Commit messages: plain, lower-key, human, UNDER 15 words, like a student would write ("add fair-rule lp and first test"). Never mention Claude, AI, LLM, agents. No Co-Authored-By or other trailers.
- Do not push, do not create remote repos, do not deploy.
- Don't touch anything outside `prototype/` except where your task says so. `submission/sih-deck.html`, `deck-src.html`, `build-deck.py` belong to another project: leave them alone.
- Python env: create `prototype/.venv` (python3 -m venv). Keep deps small: fastapi, uvicorn, numpy, pandas, highspy or pulp, pytest. Node is available (v24) for the frontend.

## Voice for any user-facing text
Simple Indian English, as a university student writes. No: em dashes, "X, not Y" antithesis, "nothing more", delve/robust/seamless/leverage/empower/unlock/game-changer, rule-of-three rhythm.

## Corrections from Phase 2 research (prototype/docs/EVIDENCE.md is the source of truth)
- MERC DF-DSM 2024: the FINAL rule is a flexibility obligation of 1.5% of previous-year peak in year 1, rising to 3.5% by year 5. The "7% of peak within 5 years" used in Phase 1 was the DRAFT figure. Do not repeat 7%.
- Rs3.97/unit is the co-op's own fee. It is not the MSEDCL tariff. MSEDCL FY27 residential tariff: Rs5.56 for 1-100 units, Rs12.40 for 101-300 units, plus a Rs130 fixed charge.
- Solar: real PVGIS hourly data for Nashik (2020), 1443 kWh/kWp/yr. Load profiles are still simulated.
- Do not quote MSEDCL SAIFI/SAIDI (unverified). PM Surya Ghar CFA has secondary sources only.

## Final numbers and framing (from prototype/docs/RESULTS.md, which is the source of truth)
- Typical rural evening (limit calibrated to 40.7 kW so that no battery gives ~18 min of dark, matching the Prayas ESMI rural evening average). With a 20 kWh battery, every policy brings this to 0 min, and ENS falls from 75 to 1 kWh/week. Say clearly that the calibration is our modelling assumption: ESMI outages have many causes.
- Shortage evenings are where the rule matters. Minutes dark for the poorest tier (T1):
  - 20 kW limit: none 133, profit 75, fair 0.
  - 14 kW stress test: none 178, profit 263, fair 35 (T4 under profit: 0).
- Trade-off to disclose: under stress, the fair rule gives more short interruptions (T1 SAIFI-style 21 vs 7 per week).
- Solve time 40-60 ms per 15-min step. PVGIS Nashik solar gives results within a few minutes of the simulated solar.
- Pitch: "On normal days the battery covers the gap; on shortage days the rule decides who stays lit."
- Never mention Phase 1 numbers (44/66/8) or any earlier calculation error.
- Outputs for the Phase 2 form go in submission/phase2/.
