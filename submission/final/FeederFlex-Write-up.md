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

Dark minutes per home, per evening. "Dark" means the home has no power at all, and it includes the minutes after a meter trip. Heavy machines that must wait are not counted. A deep shortage is a stress test; it is rare today.

| Evening | Areas cut in turn (today) | Cuts + battery | FeederFlex limits only | FeederFlex + battery |
|---|---|---|---|---|
| Mild shortage: supply is 80% of the evening peak | 25 | 0.4 | 3.6 | 0.2 |
| Deep shortage: supply is 60% of the evening peak | 78 | 38 | 9.5 | 3.6 |

- **What each part adds:** in a mild shortage the battery alone is nearly enough. In a deep shortage the battery is smaller than the gap, and home limits with fair sharing bring 38 minutes down to 3.6.
- **What fair sharing adds:** most of the gain comes from limiting homes instead of cutting areas. A simple meter limit gives 4.1 minutes, FeederFlex gives 3.6. Sharing across the whole feeder mainly helps the poorer areas: 4.7 minutes becomes 3.1.
- **The cost for homes:** in the deep shortage with the battery, a home's meter trips 0.8 times per evening on average.
- **Cloudy days:** in June there is less solar to store. In the deep shortage the result is then 5.9 minutes, against 55 with cuts and battery.
- **Transformers:** on hot evenings with enough power, overload time falls from 33 to 9 minutes per evening on this feeder (20 transformers added up), and from 352 to 119 on six test feeders added up.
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

The running cost of the software, SMS and local help is not estimated yet.

**Sustainability:** the battery fills only from extra solar that homes do not need. The battery contract should include recycling at the end of its life. We have not measured CO2 savings for the feeder.

### How to start: families choose to join

We would not start by limiting every home. We would start with hot evenings, which are the common case, and with families who agree.

1. A family signs up. Nobody is forced.
2. On a hot evening it gets an SMS at noon and a limit for that evening.
3. The DISCOM gives something back on the bill. The amount is not decided, and the regulator must allow it.
4. A local group, for example a women's self-help group, can sign up families and answer questions.

**Not every home is needed.** On six simulated feeders added up, transformer overload time on hot evenings falls from 352 to 172 minutes when 1 in 4 homes join. That is about half. With all homes it is 119.

This also fits the rules. Maharashtra's regulator asks each DISCOM to build up flexible demand: 1.5% of its peak in the first year, rising to 3.5% in the fifth year (MERC, 2024). In a deep shortage our simulation still limits every home, and that needs its own approval. The bill reward and the local group are proposals. They are not part of the simulation.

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
- Some Indian meter rules already ask for meters that come back by themselves. In Assam's smart meter tender (APDCL), the meter tries 3 times, 5 minutes apart, then waits 30 minutes, and the DISCOM can change these times. We have not confirmed this for Maharashtra's meters. With 5 minutes instead of 2, our deep shortage result is 5.3 dark minutes, not 3.6.
- We do not know yet if families will accept short meter trips.
- The Marathi text needs a check by a native speaker.
- Charging e-rickshaws later at night can also help. In our earlier test with one transformer (simulated, 150 homes, 7 evenings), 15 e-rickshaws and a battery swap rack used 206 kWh between 6 and 11 pm. Our control moved all of it to other hours, and every vehicle was ready by 6 am. We have not tested this on the full feeder.

All sources are in `prototype/docs/EVIDENCE.md`, and all results with commands are in `prototype/docs/RESULTS.md`.
