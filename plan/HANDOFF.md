# Handoff prompt — paste into a new Claude Code session

I'm continuing work on **Feeder Flex**, my entry for the Yuva Yodha Energy Tech
Hackathon 2026, Challenge 03 (Grid Reliability & Renewable Intermittency).
I'm a CSE student with Arduino/Raspberry Pi experience. Working dir is this repo.

## Read these first, in this order

1. `plan/feeder-flex-plan.html` — the research record. Event structure, the system
   design, verified engineering, gaps (which are closed and which are open),
   economics, staged plan. This is the authoritative context.
2. `plan/story.html` — the pitch: human story, 3-minute spoken script, slide
   outline, 15-question field interview with my best desk answers, evidence table,
   language discipline, site shortlist.
3. `sim/RESULTS.md` — every headline number, plus the five corrections made during
   development. **Read the corrections before quoting any figure.**

Do not re-derive what those three files already establish.

## What the project is

One 11 kV/415 V feeder, ~150 peri-urban Maharashtra households, rooftop solar, one
shared battery. A forecast-aware LP dispatches the pack every 15 minutes. The
differentiator is a **fairness ledger**: per-household virtual state-of-charge
sub-accounts plus a hard floor guaranteeing every household 95% of its *critical*
load every day, financed out of other members' *flexible* load.

## Where it stands (as of 24 Aug 2026)

**Engineering is verified and reproducible.** Pure LP, 0.18 s, no integer variables
needed (verified 0/96 timesteps want simultaneous charge+discharge). 19.1% technical
loss reduction on IEEE 33-bus. Rolling-horizon MPC matches perfect foresight; a
12–24 h lookahead is sufficient; 0.34 s/solve, so it runs on a Raspberry Pi.

**Headline result, 7 days, 150 households, 20 kWh pack — minutes of dark per evening
for the poorest household:**

    no battery at all ...................... 44
    shared battery, operator serves who pays 66   <- WORSE than owning nothing
    shared battery + fairness ledger ........  8

Total energy delivered is identical (614.3 kWh) in all battery cases. Equity is free;
the rule only redistributes. The better-off tier pays for it out of flexible load
(74% -> 66%); their critical load falls only ~8 minutes.

Run `cd sim && ../venv/bin/python run_week.py` (and `human.py`, `foresight.py`,
`sweep.py`) to reproduce.

## Honest state of the weak spots

- **Business case doesn't close commercially** — needs ~65–70% grant capital.
- **The ₹385–450/month "existing backup spend" figure is UNVERIFIED** and it is the
  load-bearing number of the whole commercial pitch. A dedicated research pass failed
  to confirm any component of it.
- **Forecast error is not modelled.** The rolling controller re-solves on real data.
- **Load profiles are synthetic** (RAMP, calibrated not measured); feeder is an
  adapted IEEE 33-bus.
- **A flat ₹322/month subscription is regressive** — 68% of the poorest household's
  bill, 12% of the richest's. Proposed fix (in the plan): ₹3.23/unit consumed.
- **Legal question unresolved:** can a cooperative retail-sell to its members without
  a distribution licence, and does MERC virtual net metering cover batteries?

## What I need next, in priority order

**A. This week, my own actions** (remind me, don't do them for me):
  1. Email organisers for the judging rubric — not published, still not done.
  2. Register the team (max 4).
  3. Check live 150 Ah tubular battery prices on IndiaMART/Amazon.in.
  4. Corroborate the Velhe (Rajgad taluka, Pune district) outage report, or pick
     a different anchor village.

**B. Field visit to Velhe** — run the 15 questions in `plan/story.html` §07. Bring
back 3 battery date stickers, 3 real MSEDCL bills, the transformer rating plate,
one recorded evening account. Then rewrite Scene 1 from real notes.

**C. Code — only two things are genuinely open:**
  1. Model forecast ERROR: add multiplicative noise to what the optimiser sees while
     simulating against truth. ~2 hours. This is the last real technical softness.
  2. Changes the field answers may force — a minimum-run-time constraint if
     households prefer long predictable cuts over frequent short ones (our rule cuts
     total dark time 70% but triples interruption count, 7 -> 21/week); moving the
     water pump to critical if it isn't really flexible; a fifth load class if home
     enterprises turn up.

**D. Then write the idea submission.** Due 4 Oct 2026. No prototype required for
this round — it is judged on the write-up and architecture.

## How I want you to work

- **Be an honest intellectual sparring partner. If you find a gap, say it directly —
  no hiding, no softening.** Several results in this project were wrong at first and
  only got fixed because they were checked; see the corrections list in RESULTS.md.
- Use subagents when genuinely useful, **Claude Sonnet-5 only**.
- **Deliver documents as local files. Ask me before publishing any Artifact.**
- Don't claim things the evidence doesn't support. Specifically: the best RCT
  evidence (Science Advances 2017) found no effect of small electricity
  interventions on study time, income or business creation — so we claim minutes of
  light and who gets them, nothing more. Don't say "first in India"; say "no
  precedent identified in our research."

Start by reading the three files above, then tell me what you think the highest-value
next move is — and push back if you disagree with my priority order.
