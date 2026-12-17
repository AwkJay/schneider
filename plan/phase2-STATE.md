# Phase 2 state, saved 31 Oct 2026 (deadline 7 Dec 2026)

## Done
- prototype/ (local git, not pushed): FastAPI + live LP/MPC backend, React UI (DISCOM, operator, Marathi household app, compare), 19 pytest tests passing, ./run.sh serves on :8000, Dockerfile included.
- prototype/docs/: RESULTS.md (source of truth for numbers), EVIDENCE.md, DATA_SOURCES.md. PVGIS Nashik solar data downloaded.
- submission/phase2/: FeederFlex-Prototype-Deck.pptx/.pdf (15 slides, reviewed, looks clean), architecture.svg/png/pdf, costs.md, form-answers.md (placeholders <REPO_URL> <VIDEO_URL> <LIVE_URL>), build-deck-p2.js, build-arch.js.
- Decisions: use corrected dark-minute numbers silently. Headline is the ESMI-calibrated 40.7 kW case; 20 kW is the shortage case and 14 kW the stress test. MERC final rule is 1.5% rising to 3.5% (7% was the draft). Brief: plan/phase2-brief.md.

## Paused (the user stopped the video agent partway)
- Done and committed: the 20 kW "Shortage evening" preset (f8b6d06).
- Partial and uncommitted: prototype/demo/ (record.py, common.py, cards/, pytest_output.txt) and a .gitignore change. These are untested.
- Not started: submission/phase2/video/ (FeederFlex-Demo.mp4, NARRATION.md), screenshots folder + FeederFlex-Screenshots.zip.
- To resume: review prototype/demo/record.py, then finish the recording, captions, narration script and screenshots (see the task list in the video section of plan/phase2-brief.md and this file).

## Still to do
1. Check the video frames and the length (3-5 min). User records narration and muxes it (command in NARRATION.md).
2. User pushes prototype/ to GitHub and uploads the video (YouTube unlisted/Drive). Optional: deploy live demo (Render via Dockerfile). Then fill the placeholders in form-answers.md and on deck slide 15, and rebuild the deck PDF.
3. Run pptx validate.py (needs `pip install defusedxml`).
4. Get a native speaker to review the Marathi strings.
5. Optional: the solar credit uses the FY26 slab of ₹5.74; at FY27 the T1 bill is about ₹104 instead of ₹100.
