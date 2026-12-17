# Feeder Flex costs (estimates)

Prices read from Indian retailer pages and search listings, Oct 2026. They move often and some sellers were out of stock. Check each link before buying. All rupee amounts include GST where the seller says so.

## Bench hardware kit for the prototype

| Item | Qty | Price used (Rs) | Seen range / note | Source |
|---|---|---|---|---|
| Raspberry Pi 5, 8 GB | 1 | 8,249 | 6,955 to 9,999 across sellers. Below about 6,500 is likely grey market | https://thinkrobotics.com/blogs/learn/raspberry-pi-5-8gb-price-in-india-complete-buying-guide-2025 |
| Official 27 W USB-C power supply | 1 | 1,350 | 1,088 at another seller (out of stock) | https://kspelectronics.in/product-category/raspberry-pi-accessories/ |
| Official Pi 5 active cooler | 1 | 510 | | https://kspelectronics.in/product/official-raspberry-pi-5-active-cooler/ |
| microSD card, 64 GB | 1 | 700 | my estimate, no listing checked | none |
| SCT-013-030 split-core CT clamp, 30 A / 1 V | 3 | 1,347 (449 each) | 343 to 614 across listings | https://robocraze.com/products/non-invasive-sct-013-30a-ac-sensor-split-core-current-transformer |
| ADS1115 16-bit ADC module | 1 | 125 | 125 to 203 | https://probots.co.in/ads1115-adc-16-bit-amplifier-4-channel-converter-module.html |
| Burden resistors, small parts | 1 lot | 100 | my estimate | none |
| PZEM-004T v3 energy meter with CT (Modbus-type reference meter) | 1 | 449 | 350 to 450 | https://st.robu.in/product/peacefair-pzem-004t-with-outcase-ac-meter |
| 5 V 4-channel 10 A relay module | 1 | 189 | 144 to 209 | https://robocraze.com/products/5v-4-channel-relay-module-for-arduino-microcontrollers |
| Wiring, MCB, enclosure, lamps as test loads | 1 lot | 1,500 | my estimate | none |
| **Total** | | **about 14,500** | plus or minus about 3,000 | |

Software: Rs 0. Python, FastAPI, HiGHS, PuLP, React and Vite are open source. PVGIS solar data is free with attribution. Hosting for the live demo: free tier or my own laptop (Rs 0 planned). My time is not costed.

## Cost to scale (per transformer, 150 homes), from `sim_reference/economics.py`

All rows are assumptions in 2026 INR unless marked.

| Item | Rs |
|---|---|
| Rooftop solar 60 kWp at Rs 48,000/kWp | 28,80,000 |
| Battery 20 kWh LFP at Rs 18,000/kWh | 3,60,000 |
| 10 kW hybrid inverter (PCS) | 1,50,000 |
| 150 household controllers at Rs 3,000 | 4,50,000 |
| Feeder metering and edge controller (CT metering, Pi box, 4G, UPS) | 60,000 |
| Protection, cabling, civil | 2,00,000 |
| Contingency 10% | 4,10,000 |
| **Total capex** | **45,10,000 (Rs 45.1 lakh, Rs 30,067 per home)** |
| **Controller-only** (150 household controllers + feeder metering and edge) | **5,10,000 (Rs 5.61 lakh with 10% contingency)** |

Running cost per year: Rs 2,59,650 (O&M 67,650; local operator 72,000; connectivity, insurance, audit 30,000; battery reserve 45,000; controller reserve 45,000). That is Rs 21,638 a month. For a controller-only deployment I estimate about Rs 75,000 a year (controller reserve 45,000 + connectivity, insurance and audit 30,000).

Battery price check: BNEF 2025 survey gives a global stationary pack price of $70/kWh (pack only, release 9 Dec 2025): https://about.bnef.com/insights/clean-transport/lithium-ion-battery-pack-prices-fall-to-108-per-kilowatt-hour . I found no reliable installed price for India, so Rs 18,000/kWh stays an assumption (Berkeley IEC back-calculates about $60/kWh pack for Indian developers, low confidence).

Subsidy: PM Surya Ghar group subsidy of Rs 18,000/kW on 60 kWp is Rs 10.8 lakh in the model. The amounts come from secondary sources (https://renewablewatch.in/2024/03/22/government-announces-cfa-under-pm-surya-ghar-muft-bijli-yojana/) and eligibility for this setup is unverified.
