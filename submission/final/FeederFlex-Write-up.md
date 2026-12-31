# FeederFlex: solution write-up

Yuva Yodha Energy Tech Hackathon 2026, Challenge 03 (Grid Reliability)
Team: Awnikant Ajay and Harsh Raj, IIIT Kalyani

## 1. The problem

Solar power is strong at midday and zero by about 7 pm. Homes use the most power at about 9 pm. When supply is short in the evening, the electricity company (the DISCOM) switches off whole areas in turn. Everybody in that area loses lights and fans, also homes that use medical machines.

In our simulation this means 25 dark minutes per home when supply is 80% of the usual evening peak, and 78 minutes when it is 60%. This is our baseline. Today the DISCOM often switches off a whole feeder. Switching transformers off in turn is the closest case that we can compare on one feeder.

## 2. The solution

FeederFlex is software for one feeder, the power line that supplies about 20 transformers and 3,100 homes. It works in four steps.

| Step | When | What happens |
|---|---|---|
| Predict | 12 noon | Smart meter readings and the weather forecast show how short tonight will be and which transformers may overload |
| Store | 6 am to 3 pm | One shared battery (500 kWh, 250 kW) fills from the solar plant near the substation. It takes only extra solar that homes do not need |
| Share | 6 to 11 pm | The battery gives power to all homes on the feeder |
| Limit | Only if still short | Each home gets a limit on its smart meter. Lights, fans and phone charging fit inside it for most homes. Heavy machines wait |

If a home goes over its limit, the meter switches off for 2 minutes and comes back by itself. After three trips it waits 30 minutes. Homes with medical machines are on a list and are never limited. After 11 pm the limits go up step by step, so that everything does not start together.

## 3. Architecture

![How the parts connect](architecture.png)

- **Power:** the solar plant and the grid feed the feeder. The battery stores by day and gives back in the evening. Transformers supply the homes.
- **Data:** smart meters send readings to FeederFlex. FeederFlex sends back the battery plan and the home limits. The DISCOM sees warnings on a screen. Families get SMS.
- **Money:** the DISCOM owns or leases the battery and recovers the cost in the electricity tariff. Homes buy nothing.

The software is Python (FastAPI) with a React web app.

## 4. Results against the baseline (simulated)

Dark minutes per home, per evening. A deep shortage is a stress test; it is rare today.

| Evening | Areas cut in turn (today) | Cuts + battery | FeederFlex limits only | FeederFlex + battery |
|---|---|---|---|---|
| Mild shortage: supply is 80% of the evening peak | 25 | 0.4 | 3.6 | 0.2 |
| Deep shortage: supply is 60% of the evening peak | 78 | 38 | 9.5 | 3.6 |

- **What each part adds:** in a mild shortage the battery alone is nearly enough. In a deep shortage the battery is smaller than the gap, and fair sharing brings 38 minutes down to 3.6.
- **The cost for homes:** in the deep shortage with the battery, a home's meter trips 0.8 times per evening on average.
- **Cloudy days:** in June there is less solar to store. In the deep shortage the result is then 5.9 minutes, against 55 with cuts and battery.
- **Transformers:** on hot evenings with enough power, overload time falls from 33 to 9 minutes per evening on this feeder, and from 352 to 119 on six test feeders added up.
- **Noon warning:** on six test feeders it found 102 of 162 overloads, with 131 false alarms.
- **Power lost in the wires:** 2.2 to 2.9% of the energy, on an assumed network. This is an estimate. We do not claim to reduce it, because losses go up when more homes have power.

## 5. Why it suits Indian distribution grids

- It uses the smart meters that the national programme (RDSS) is already installing.
- It works feeder by feeder, which is how DISCOMs already manage supply.
- Solar plants near substations already exist in Maharashtra under MSKVY 2.0.
- Messages go by SMS, in English and Marathi.

## 6. Who owns it, runs it and pays

| Part | Who | Job |
|---|---|---|
| Software | DISCOM | Runs it from the control room |
| Battery | Battery company or DISCOM | Owns, checks and repairs it |
| Local help | DISCOM section office | Answers families, keeps the medical list |
| Homes | Families | Follow the limit, buy nothing |

The battery costs about ₹0.59 to 0.82 crore. Divided over all homes it is about ₹19 to 34 per home per month, after what the stored solar earns. The DISCOM owns or leases the battery and recovers this in the tariff. The Delhi regulator has already allowed BSES Rajdhani to do this for its substation batteries. For comparison, a home inverter and battery costs a family about ₹270 to 540 a month (our estimate from IndiaMART prices, September 2026).

## 7. Main assumptions

- 3,100 homes in four income groups, 20 transformers, 14 test evenings. All loads are simulated.
- The solar curve is real weather data for Nashik (PVGIS, 2020).
- The solar plant near the substation is 1,055 kW. We assume that it can feed this feeder. Its cost is not included.
- 8 in 10 homes keep under the limit after a trip.
- The same basic amount goes to every home: 300 W when the supply allows it, less in a deep shortage (about 260 W at 60% supply). At that level some homes still go over it, because their fridge and fans need more.

## 8. What is still open

- No test on real smart meter data yet.
- We found no approval from MERC, the Maharashtra regulator, for limiting homes this way. The first step would be a pilot with families who agree.
- The regulator must allow the battery cost in the tariff.
- We have not confirmed that the meters come back by themselves after 2 minutes.
- We do not know yet if families will accept short meter trips.
- The Marathi text needs a check by a native speaker.

All sources are in `prototype/docs/EVIDENCE.md`, and all results with commands are in `prototype/docs/RESULTS.md`.
