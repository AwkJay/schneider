# Form answers (copy and paste)

Fill the three links first. All results are from our simulation.

## Prototype stage
Working prototype. The software runs from start to end. The homes, meters and battery are simulated.

## What the prototype does
FeederFlex helps one feeder (20 transformers, 3,100 homes) on evenings when solar power stops and supply is short. At noon it predicts the evening. By day it plans a shared battery that fills from solar. In the evening it shares that power with all homes. Only if power is still short, it sets a limit for each home. Lights and fans fit inside the limit, and heavy machines wait.

Main features:
- Noon warning for every transformer
- Shared battery plan: solar in by day, power out in the evening
- Fair limits: the same basic amount for rich and poor homes
- Homes with medical machines are never limited
- SMS text for families in English and Marathi
- "What if" settings, so the DISCOM can test other cases

## Architecture diagram
Upload `submission/final/architecture.png`.

## Technologies used
Python, FastAPI, NumPy, pandas, PuLP with HiGHS, pytest. React, TypeScript, Vite, Recharts. Docker file included.

## Third-party services
None when it runs. Solar data was downloaded once from PVGIS (EU Joint Research Centre).

## Data used
| Data | Type | Source |
|---|---|---|
| Solar output, Nashik 2020 | Real weather data | PVGIS |
| Homes, loads, meters, transformers | Simulated | Our own generator |
| Battery cost | Public figures | IEEFA and a Jaipur DISCOM tender, 2026 |

## The problem today
Solar is zero by about 7 pm, but homes use the most power at about 9 pm. When supply is short, whole areas are switched off in turn. Everybody there loses lights and fans.

## Results, and how we measured them
Measure: dark minutes per home, per evening. Dark means no power at all, also after a meter trip. Heavy machines that must wait are not counted. Baseline: areas switched off in turn, one hour at a time.

- Mild shortage (supply is 80% of the evening peak): from 25 minutes to 0.2
- Deep shortage (supply is 60% of the evening peak; a stress test, rare today): from 78 minutes to 3.6
- In a deep shortage, the battery with the old cuts still leaves 38 minutes, so home limits are needed too. Most of the gain comes from limiting homes instead of cutting areas; fair sharing mainly helps the poorer areas
- In a mild shortage, the battery alone is nearly enough
- Transformer overload time on hot evenings: from 33 to 9 minutes on this feeder (20 transformers added up)

## Key success metric
Dark minutes per home in a deep shortage: 78 today, 3.6 with FeederFlex and the battery. This is a stress test; deep shortages are rare today. On common hot evenings, transformer overload time falls from 33 to 9 minutes (20 transformers added up).

## Cost
Software: built with free and open tools. The running cost of software, SMS and local help is not estimated yet. Battery (500 kWh): about ₹0.59 to 0.82 crore for one feeder, or ₹19 to 34 per home per month after what the stored solar earns. The DISCOM recovers this in the tariff. Homes buy nothing.

## Business model
The DISCOM runs the software. The DISCOM owns the battery, or leases it from a battery company, and recovers the cost in the tariff. The Delhi regulator has already allowed this for BSES Rajdhani. The DISCOM gains fewer area cuts, a noon warning and fewer transformer overloads.

We start with families who choose to join, on hot evenings. They get an SMS at noon, a limit for that evening, and something back on the bill (the amount is not decided). Not every home is needed: in our simulation of six feeders, 1 in 4 homes joining cuts transformer overload time by about half, from 352 to 172 minutes. This also helps the DISCOM meet Maharashtra's rule for flexible demand (1.5% of peak in year 1, 3.5% in year 5).

## Next steps
1. Test the prediction on past smart meter data.
2. Pilot on one feeder with families who choose to join. 1 in 4 homes is enough to start.
3. Add the battery and measure dark minutes before and after.

## Impact
More evening light for every home, first of all poor homes. We do not claim income or health benefits, because we have not measured them.

## What is still open
No real meter data yet, no regulator approval found for home limits, automatic meter reconnection not confirmed for Maharashtra (an Assam DISCOM tender asks for it), and the regulator must allow the battery cost in the tariff.

## Links
- Demo: https://awkjay.github.io/schneider/
- Video: [video link]
- Code: https://github.com/AwkJay/schneider
- Presentation: upload `submission/final/FeederFlex-Presentation.pdf`
