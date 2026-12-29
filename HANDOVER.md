# FeederFlex: handover

For whoever picks this up next, including Claude Code on a Windows PC. Last updated 30 Dec 2026.

## What the project is

An entry for the Schneider Electric Yuva Yodha Energy Tech Hackathon 2026, Challenge 03 (grid reliability and renewable intermittency). The working prototype is in `prototype/`.

The story, in the order to tell it:

1. **Problem.** On hot evenings, after solar has stopped, Indian distribution transformers overload, and almost none has a meter that sees it coming (the common case). In the rarer evenings when a feeder is short, the DISCOM switches whole feeders or transformers off in turn, so every home loses lights and fans.
2. **Predict.** At 12:00 FeederFlex forecasts each transformer's 18:00 to 23:00 peak from the home smart meters' 15-minute readings and the weather forecast, and warns which ones will go over their rating.
3. **Share.** On warned transformers, or when the whole feeder is short, it sets a limit on homes' smart meters instead of cutting whole transformers. Every limit includes the same lifeline (300 W when it fits; about 260 W in the 60% stress test) and the rest is shared across the feeder. Overload minutes fall but not to zero (missed warnings), and a home that goes over its limit trips for 2 minutes. Homes on a medical-device register are never limited.
4. **Store solar.** A substation solar plant (as in Maharashtra's MSKVY 2.0) covers the afternoon; the shortage starts after sunset. A shared 2-hour battery at the substation stores solar the feeder does not need and gives it back where the noon forecast shows the gap. On a mild shortage the battery alone is enough; fair sharing matters when the battery is smaller than the shortage. The noon message also asks homes to run heavy appliances in the afternoon.
5. **After 23:00.** Limits are raised step by step from the forecast so returning pumps and geysers do not all come back at once.
6. **Proof, money, risks.** All numbers are simulated: `prototype/docs/RESULTS.md` (Updates 4 and 5; Update 3 has the set-up). Final headline numbers for the deck and video: `final-numbers.md` in the project files, `prototype/docs/feeder_results.txt`. Sources: `prototype/docs/EVIDENCE.md`.

The pitch, demo walk-through and judge Q&A are in the review doc on claude.ai ("FeederFlex: direction, gaps and pitch"). A one-transformer co-op battery model and an optional e-rickshaw charging hub are older parts of the same app (under the "Earlier version" tab). The `submission/` folder at the repo root still holds the older co-op battery answers (95% of basic load, "lights stay on"); do not reuse them for the feeder story.

## Run and test

Windows (PowerShell 5.1 or 7, Python 3.12 or 3.13, and Node.js 20.19+ or 22.12+ to build the screens):

```
cd prototype
powershell -ExecutionPolicy Bypass -File run.ps1     # creates .venv, builds the frontend, serves http://localhost:8000
powershell -ExecutionPolicy Bypass -File test.ps1    # backend tests
powershell -ExecutionPolicy Bypass -File results.ps1 # regenerates docs\feeder_results.txt
```

Or double-click `prototype\run.bat`. On Linux or macOS: `prototype/run.sh`.

- Backend tests: `test.ps1` (73 tests, about 2.5 minutes). Feeder results tables: `results.ps1` (about 10 minutes; writes UTF-8).
- Python packages are pinned in `prototype/backend/requirements.lock` (Python 3.12 or 3.13). `run.ps1` reinstalls when that file changes and rebuilds the screens when `frontend/src` is newer than the last build.
- Frontend (PowerShell): `cd prototype\frontend; npm install; npm run build; npm run lint`. Dev server: `npm run dev` (proxies /api to port 8000).
- Screen smoke test (optional, needs the app running): `cd prototype\frontend; npm i --no-save jsdom@24; node scripts\smoke.mjs`. It clicks through every tab and checks the text; it cannot see layout or charts. For real screenshots: `npm i @sparticuz/chromium puppeteer-core` in a scratch folder and screenshot with a tall viewport (full-page screenshots leave the charts blank in headless Chromium).
- Real meter data test (needs normal internet, about 1.1 GB): `cd prototype\backend\scripts\realdata; ..\..\..\.venv\Scripts\python run_all.py`. Downloads the CEEW Mathura/Bareilly data (CC0) and Open-Meteo temperatures (CC BY 4.0, credit "Weather data by Open-Meteo.com"), then scores the noon warning on it. Not run yet: the build machine's network blocked both hosts.

Code map (backend `prototype/backend/feederflex/`): `feeder.py` whole-feeder model and policies, `forecast.py` noon forecast and warning, `economics.py` costs and the rupee value, `api.py` FastAPI (`GET /api/feeder`), plus the older one-transformer modules. Frontend `prototype/frontend/src/Feeder.tsx` is the first tab; `FeederNotices.tsx` holds the household messages (English and Marathi).

## Decided

- Core = noon overload warning + fair limits across the whole feeder. E-rickshaw hub = optional scenario. Cold storage, water pumps and day-before notices were discussed and not picked.
- The controller uses only what a DISCOM can see (meter totals, feeder meter, weather, ratings). It never uses a home's hidden basic share.
- A shared solar battery at the substation (2-hour, charged only from spare solar). Transformer batteries were tested and left out: a 20 kWh one costs twice a new transformer.
- Equal 300 W lifeline (own-history allowances were tested and hurt the poorest).
- Two limits per home per evening (15:00 to 18:00 and 18:00 to 23:00), so the noon SMS can name tonight's limit; hourly limits made homes trip again and were dropped. 2-minute automatic reconnect; three tries then a 30-minute lockout.
- After 23:00 limits rise from the noon forecast plus a 20% margin (the controller never sees live transformer load); deferred load is assumed to come back over 2 hours.
- The warning and the limits use the same test, so warned transformers are the ones limited. Baselines are judged against the same bar.
- Legal route to ask for: an opt-in demand-response contract (with a daytime incentive) inside MSEDCL's demand-flexibility portfolio for the everyday overload case; mandatory limits only in a declared shortage, which needs a MERC order (Section 23). No "sandbox" claim. Limits must never be used to collect dues (MSEDCL dropped its prepaid billing plan in February 2025 after opposition).
- Never claim: every home keeps its lights, fewer transformer failures, more revenue, or a proven gap in Schneider's products.
- Changes go out as a patch and zip: the GitHub repo is a friend's and the user's account cannot push to it.

## Still open

- Test the warning on real meter data (scripts ready, see above).
- Regulator approval. A 30-minute lockout is a sustained interruption under MERC's 2021 rules (over 3 minutes), so it is logged and may earn compensation; whether MSEDCL meters reconnect by themselves after 2 minutes is not confirmed.
- How homes accept about 3 meter trips on a short evening, how many keep under their limit afterwards, and how a real limiter treats motor start-up (the two assumptions that move the results most). Richer homes lose more basic power with an equal lifeline.
- How many homes sign an opt-in contract for hot evenings, and who funds the incentive.
- Transformer heating and failures: ageing at the simulated loads is close to nothing; the rupee case rests on avoided failures, whose overload share is unknown.
- The Marathi text needs review by a native speaker.
- Battery: ageing, a cloudy day with little to charge, who owns it, and whether a feeder-sized battery can get central funding. Wire losses and voltage come from an assumed network, not measurements.
- The screens were checked in headless Chromium (desktop and phone width) on 30 Dec; not yet on a real phone.
- Polish, demo recording and rehearsal.
