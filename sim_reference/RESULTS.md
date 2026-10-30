# Cross-subsidy ablation — results

```
cd sim && ../venv/bin/python run_week.py     # 7-day ablation (headline)
cd sim && ../venv/bin/python foresight.py   # how much lookahead is needed
cd sim && ../venv/bin/python sweep.py       # battery-size sweep
cd sim && ../venv/bin/python human.py       # percentages -> minutes of dark per household
cd sim && ../venv/bin/python run_ablation.py# 1-day ablation
```

## 7-day ablation (headline)
```
====================================================================================================
FEEDER FLEX — 7-DAY ABLATION · 150 households · 20 kWh battery (Rs 3.6 L) · 60 kWp solar
demand 3430 kWh/week (490/day) · deficit without storage 735 kWh/week
daily solar [1.0, 0.95, 0.62, 0.3, 0.55, 0.92, 1.0]  demand [1.0, 1.0, 1.02, 1.06, 1.04, 1.1, 1.08]
control run: solar multiplier has NO effect at 20 kWh — deficit is in the evening
             when solar is zero regardless. Demand is the driver.
====================================================================================================

CRITICAL LOAD SERVED, WHOLE WEEK (%)       T1/45hh     T2/45hh     T3/40hh     T4/20hh     GAP      ENS
----------------------------------------------------------------------------------------------------
S0  no storage, uncontrolled                  78.5        78.6        78.5        78.6    +0.1    734.6
S1  battery, naive greedy                     84.9        87.9        92.5        99.0   +14.0    614.3
S2  battery, revenue-weighted LP              68.3       100.0       100.0       100.0   +31.7    614.3
S3  battery, LP + cross-subsidy               95.3        95.7        95.9        95.6    +0.3    614.3
S3r PRODUCTION: rolling 24h/6h MPC            95.8        95.5        95.4        96.1    +0.2    614.3

====================================================================================================
POOREST TIER (T1, 45 hh) — critical load served, BY DAY (%)
====================================================================================================
scenario                                    D1      D2      D3      D4      D5      D6      D7    worst
----------------------------------------------------------------------------------------------------
S0  no storage, uncontrolled              79.2    79.1    78.9    77.9    78.7    78.0    78.1     77.9
S1  battery, naive greedy                 85.8    85.6    85.5    84.5    85.0    84.1    84.3     84.1
S2  battery, revenue-weighted LP          68.6    68.9    68.6    68.0    68.4    67.9    67.9     67.9
S3  battery, LP + cross-subsidy           95.7    96.9    97.8    95.0    95.8    91.5    95.0     91.5
S3r PRODUCTION: rolling 24h/6h MPC        96.1    97.1    97.4    95.0    95.3    95.0    95.0     95.0

====================================================================================================
FINDINGS
====================================================================================================
  Week-average equity gap: 31.7pp (revenue-weighted) -> 0.3pp (cross-subsidy)
  Poorest tier week-average: 68.3% -> 95.3% (+27.0pp)
  WORST DAY for poorest tier: 67.9% -> 91.5% (+23.6pp)
  Total ENS: 614.3 -> 614.3 kWh (+0.0)

  S2: Optimal, 1.3s (672 steps)

  S3: Optimal, 1.3s (672 steps)

  S3r: Optimal, 10.0s (672 steps)
```

## Foresight requirement
```
battery controller                        T1 crit%   ENS kWh  s/solve
------------------------------------------------------------------------
      20 full horizon (7d, unrealistic)        95.3     614.3    1.49s
         rolling 48h lookahead                 95.5     614.3    0.68s
         rolling 24h lookahead                 95.8     614.3    0.34s
         rolling 12h lookahead                 95.7     614.3    0.17s
         rolling  6h lookahead                 95.8     632.1    0.09s
         rolling  3h lookahead                 93.5     632.1    0.05s

      60 full horizon (7d, unrealistic)       100.0     386.7    1.43s
         rolling 48h lookahead                100.0     386.7    0.69s
         rolling 24h lookahead                100.0     386.7    0.35s
         rolling 12h lookahead                100.0     386.7    0.18s
         rolling  6h lookahead                 99.4     478.2    0.09s
         rolling  3h lookahead                 98.4     478.2    0.04s

     120 full horizon (7d, unrealistic)       100.0      58.7    1.80s
         rolling 48h lookahead                100.0      58.7    0.69s
         rolling 24h lookahead                100.0      58.7    0.38s
         rolling 12h lookahead                100.0      58.7    0.19s
         rolling  6h lookahead                100.0     250.5    0.10s
         rolling  3h lookahead                 98.8     253.3    0.05s
```

**Conclusion:** a **12–24 hour lookahead is sufficient at every battery size** —
ENS is identical to 7-day perfect foresight (614.3 / 386.7 / 58.7). Below 12h it
degrades, and the penalty grows with battery size: at 120 kWh a 6h lookahead costs
58.7 -> 250.5 kWh ENS. You need a half-day-ahead forecast, not a week-ahead one.
At 0.34 s per solve the controller runs on a Raspberry Pi.

## Battery-size sweep
```
battery    capex |     REVENUE-WEIGHTED     |      CROSS-SUBSIDY       |  T1 gain
     kWh  Rs lakh |     T1 %     T4 %  gap pp|     T1 %     T4 %  gap pp|       pp
------------------------------------------------------------------------------------------
      10      1.8 |     68.7    100.0    31.3|     95.0     95.0     0.0|    +26.3
      20      3.6 |     78.0    100.0    22.0|     96.0     96.1     0.1|    +17.9
      30      5.4 |     78.7    100.0    21.3|     99.1     96.6    -2.5|    +20.3
      40      7.2 |     78.7    100.0    21.3|     98.0     99.1     1.0|    +19.3
      50      9.0 |     78.7    100.0    21.3|    100.0    100.0     0.0|    +21.3
      60     10.8 |     78.7    100.0    21.3|    100.0    100.0     0.0|    +21.3
      80     14.4 |     88.6    100.0    11.4|    100.0    100.0     0.0|    +11.4
     120     21.6 |    100.0    100.0     0.0|    100.0    100.0     0.0|     +0.0
     200     36.0 |    100.0    100.0     0.0|    100.0    100.0     0.0|     +0.0
```

## Corrections made during development — read before quoting any number

1. **v1 of the LP was degenerate.** Equal critical VoLL made the objective indifferent
   to *who* was served; the solver broke ties arbitrarily. `s_lp2` models
   revenue-weighted dispatch against a per-day service floor.
2. **VOLL_FLEX was Rs8, almost exactly GRID_RS=7.** The solver was nearly indifferent
   to shedding flexible load, inflating ENS and producing a spurious result where
   storage looked *worse* than no storage. Raised to Rs25; stable across Rs20-40.
3. **The "monsoon stress test" framing was wrong.** A control run with flat solar gives
   byte-identical results: at 20 kWh the DAY_SOLAR multiplier has NO effect, because
   the deficit sits in the 18:00-23:00 window where solar is zero anyway. The feeder is
   EVENING-POWER-limited, not solar-energy-limited. Demand is the driver.
4. **A daily-energy guarantee does not compose with a sub-daily commit.** A 24h window
   starting mid-day contains no complete calendar day, so a "fully-inside-window" rule
   applied no constraint at all and the guarantee silently vanished. Correct MPC form
   carries `served_today` and requires the remainder of the day to close the balance.
5. **Values above the floor are degenerate.** Once the 95% floor is met, extra service
   to any tier has equal value, so the solver tie-breaks arbitrarily. Differences of
   ~0.5pp above the floor are noise. Quote the floor, not the achieved surplus.

## Remaining caveats

- **Perfect forecast within the window.** The rolling controller re-solves on real
  data; it does not yet model forecast ERROR. Adding noise to the forecast the
  optimiser sees would be the next honest step.
- Cross-subsidy raises SAIFI while cutting SAIDI — one long interruption becomes
  several short ones. Whether households prefer that is unknown.
- Synthetic load profiles (RAMP), adapted IEEE feeder. Calibrated, not measured.
- Deterministic. LOLP/LOLE would need a Monte-Carlo ensemble.

## Human units — `human.py`

The percentages above, converted to what a household actually experiences.
Critical evening draw per household: T1 92 W, T2 123 W, T3 146 W, T4 165 W.
Window is 18:00–23:00 (5 h), where the entire deficit sits.

```
MINUTES OF DARK PER EVENING (critical load unmet, week mean)
scenario                          T1 poorest    T2     T3     T4 upper
-----------------------------------------------------------------------
S0  no storage                         178     178    178     178
S1  naive greedy                       125     101     63       8
S2  revenue-weighted (unregulated)     263       0      0       0     <-- WORSE than no battery
S3r rolling cross-subsidy               35      37     38      33
```

**The headline the pitch should lead with:** an unregulated shared battery makes the
poorest household's evening *worse* than owning nothing — 178 min of dark becomes 263.
The fairness ledger returns 228 minutes of light per evening to that household.

```
WHO PAYS FOR IT — flexible load served (%)
scenario                          T1      T2      T3      T4
S2  revenue-weighted            65.3    65.6    66.0    74.4
S3r rolling cross-subsidy       65.4    66.3    66.9    66.4    <-- T4 gives up 8.0 pp of FLEX
```
The cross-subsidy is financed almost entirely out of the better-off tier's
*flexible* load (pump, geyser, AC pre-cool), not its critical load. T4 critical
falls only 100.0% -> 96.1% — about 33 minutes per evening. Say that number out
loud in the pitch; it is what makes the rule politically survivable.

```
SAIDI / SAIFI per tier — the honest trade-off
scenario                          T1              T4
S0  no storage                 1500 min /  7   1500 min /  7
S2  revenue-weighted           1785 min /  7      0 min /  0
S3r rolling cross-subsidy       540 min / 21    495 min / 19
```
Cross-subsidy cuts the poorest tier's total outage duration by 70% but triples
interruption COUNT: one long cut becomes three short ones. Whether households
prefer that is a real, unanswered question — put it in the field interview, do
not assume the answer.

## Import-limit sweep — `cap_sweep.py` (added 15 Sep 2026)

The evening scarcity is a DISCOM feeder-import limit (14 kW default vs 35 kW mean
evening demand). Sweeping it, 20 kWh pack, minutes of dark per evening for T1:

```
cap kW  (% eve mean)   S0 no batt   S2 rev-wtd T1/T4   S3 ledger T1/T4   ENS
 14  (40%)                178          263 / 0             35 / 33         614
 20  (57%)                133           75 / 0              0 / 0          428
 25  (71%)                 98           34 / 0              0 / 0          284
 30  (85%)                 67            0 / 0              0 / 0          156
 40 (113%)                 20            0 / 0              0 / 0            1
```
"Worse than no battery" (263 > 178) is specific to the 14 kW case. The general result
holds at every cap where scarcity exists: revenue-weighted dispatch leaves T4 at zero
and dumps the whole shortfall on T1; the ledger equalises at identical ENS.

## Economics — `economics.py` (added 15 Sep 2026)

Sized for the system the sim models (20 kWh / 10 kW + 60 kWp + 150 controllers):
capex Rs 45.1 L (Rs 30,067/hh), opex Rs 2.6 L/yr, solar credit ~Rs 44k/month at
Rs 5.74/kWh under VNM. Net of solar: Rs 248/hh/mo (no grant), Rs 153 (PM Surya Ghar
CFA only), Rs 10 (60% grant). Supersedes the Rs 1 crore / Rs 322 figures, which were
for a 250–300 kWh pack where the fairness rule never binds. All inputs are labelled
assumptions inside the script.

### Self-owned inverter + battery, dated prices (15 Sep 2026, added to economics.py)
IndiaMART listings collected by hand on 15 Sep 2026: 150 Ah Exide tubular, 12
listings, Rs 10,000–24,900; tall-tubular Inva Master IMTT1500 cluster Rs 13,400–14,825,
warranty 36–60 months. 850 VA pure-sine inverter Rs 2,999 (Exide) – 4,500 (Su-Kam Shark).
Set Rs 16,400–19,325; 0.9 kWh usable at 50% DoD; amortised Rs 273–537/month over 60–36
months. Compare cooperative net cost, CFA-only case: T1 Rs 100, T4 Rs 282/month.
This replaces the earlier "market convention Rs 15,000–22,000" line. The saving only
reaches households that already own a set (mostly T3/T4); T1 does not.
