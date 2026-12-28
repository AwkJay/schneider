# Evidence: "The problem today"

Date accessed for all rows: 2026-10-30. Confidence: H = read in the primary document myself, M = from a reliable secondary or a search summary of an official source, L = weak or conflicting.

| # | Claim | Number | Source URL | Confidence |
|---|---|---|---|---|
| 1 | Rural Maharashtra evening outage is much longer than in big cities (5 pm to 11 pm, average over 3 years) | 18 min per evening rural, 7 min other municipal, 3 min megacity | https://energy.prayaspune.org/esmi-in-maharashtra | H (fetched page text) |
| 2 | Rural Maharashtra locations get fewer hours of normal-voltage supply | About 20 h/day rural vs close to 24 h urban | https://energy.prayaspune.org/esmi-in-maharashtra | H |
| 3 | Rural outages are more frequent | About 3 outages per day rural, about 2 other municipal, under 1 megacity | https://energy.prayaspune.org/esmi-in-maharashtra | H |
| 4 | Basis of the Prayas numbers | 73 locations (51 urban, 22 rural), minute-wise voltage data 2016-2019. Data is old; page text says "about 70 locations" in 11 districts | https://energy.prayaspune.org/esmi-in-maharashtra | H |
| 5 | National average hours of supply FY2024 | Rural 21.9 h, urban 23.4 h (Lok Sabha reply Feb 2025). Rural was 20.8 in 2019-20, 21.7 in 2022-23 | Search result cited https://eparlib.sansad.in/bitstream/123456789/2986220/1/AU2952_vrTem0.pdf ; PDF would not download from here | M (could not open the PDF myself) |
| 6 | MSEDCL residential tariff FY2026-27 (effective 1 Apr 2026), LT I(B) | Fixed Rs130/month; 1-100 units Rs5.56 (energy 3.96 + wheeling 1.60); 101-300 Rs12.40; 301-500 Rs16.64; above 500 Rs19.13 per unit; BPL Rs1.48 | https://www.mahadiscom.in/wp-content/uploads/2026/07/Tariff-Order_Case-No.-75-of-2025-dated-25th-March-2026.pdf (Annexure II, p.94) | H |
| 7 | MSEDCL residential tariff FY2025-26 (from 1 Jul 2025) | Fixed Rs130; 1-100 Rs5.74; 101-300 Rs12.57; 301-500 Rs16.85; above 500 Rs19.15 | same order, p.93 | H |
| 8 | Residential time-of-day: peak hours 17:00-24:00 carry no surcharge for LT residential (0 Rs/unit); solar hours 09:00-17:00 get a rebate of Rs0.80/unit in FY26, Rs0.85 FY27 | see left | same order, Table 8 and following | H for table as extracted; layout was garbled, recheck before quoting |
| 9 | MERC Demand Flexibility and DSM Regulations 2024 (Statement of Reasons, 19 Nov 2024): final Demand Flexibility Portfolio Obligation as share of previous year peak demand | 1.5% in year 1, rising to 3.5% in year 5 (FY2029-30). Draft had 3% to 7%; the final reduced it | https://merc.gov.in/wp-content/uploads/2024/11/SOR_MERC-DF-DSM-Regulations-2024.pdf | H for SoR text. It is a flexibility obligation, not an explicit "peak shift" target. The year-by-year interim values (FY27-FY29) in the final regulation text were not checked |
| 10 | PM Surya Ghar CFA | Rs30,000/kW up to 2 kW, Rs18,000 for the 3rd kW, capped at Rs78,000 for 3 kW and above | https://renewablewatch.in/2024/03/22/government-announces-cfa-under-pm-surya-ghar-muft-bijli-yojana/ ; MNRE portal https://pmsuryaghar.gov.in/ did not show amounts to me | M (secondary; matches brief) |
| 11 | Battery price, global | BNEF 2025 survey: stationary storage packs $70/kWh (down 45%), release 9 Dec 2025. China average pack $84/kWh | https://about.bnef.com/insights/clean-transport/lithium-ion-battery-pack-prices-fall-to-108-per-kilowatt-hour | H (global pack price only) |
| 12 | Battery price, India installed | No reliable figure. Berkeley IEC estimate of about $60/kWh pack for Indian developers (Apr 2025, back-calculated); retail blogs quote Rs20,000-70,000/kWh and conflict | https://iecc.gspp.berkeley.edu/resources/reports/plummeting-solarstorage-auction-prices-in-india-unlock-affordable-inflation-proof-24-7-clean-power/ | L. Do not state an installed India price as fact |
| 14 | Indian grid CO2 emission factor | 0.716 tCO2/MWh for FY2022-23 (includes RE and captive injection) | https://cea.nic.in/wp-content/uploads/baseline/2024/01/User_Guide__Version_19.0.pdf | M (read through a fetch summary, Dec 2026) |
| 15 | E-rickshaw energy use | About 7-10 units per day (Delhi, 2019, PTI via Business Standard) | https://www.business-standard.com/article/pti-stories/delhi-discoms-losing-rs-150-crore-annually-to-power-theft-for-charging-e-rickshaws-119012700323_1.html | L (old, secondary; the sim uses 6 kWh as an assumption) |
| 16 | Smart prepaid meters can trip on a programmable load limit | MSEDCL prepaid meter spec: disconnect on "Load Control Limit (Programmable and set by MSEDCL)"; CEA AMI functional requirements list a remote load limiter | https://www.mahadiscom.in/supplier/wp-content/uploads/2020/05/Approved-10-60-Amp_1Ph_Prepaid_Meter_13.05.2020.pdf ; https://cea.nic.in/old/reports/others/god/dpd/ami_func_req.pdf | H for the capability. No MERC order found that approves load control on consumers. MSEDCL domestic meters are postpaid (2025-26 news) |
| 17 | MERC EV charging tariff FY2026-27, LT VIII | Energy 7.73 + wheeling 1.52 = Rs 9.26/kVAh, no fixed charge; ToD terms for EV not confirmed | MERC Case 75 of 2025, 25 Mar 2026 (link in row 6) | H for the rate |
| 18 | E-rickshaw battery and charger | Lead-acid 48 V x 140-150 Ah (about 6.7-7.2 kWh), 18 A charger, 10-12 h charge (Mahindra e-Alfa); CEEW Lucknow: 86% run 120 km/day or less | Mahindra spec pages; CEEW | H/M. The sim uses 6 kWh at the wall, 1.2 kW |
| 19 | Costs | LEV AC charging point Rs 7.5k-10.4k before subsidy (BSES list, 2023); small LFP Rs 19k-35k/kWh retail (2026); MERC DF-DSM committee proposed Rs 0.5/kWh consumer incentive (Apr 2025, not approved) | research notes, Dec 2026 | M/L |
| 13 | Rural supply self-reported by households in Maharashtra | About 22 h/day (survey, self-reported, not measured) | https://prayaspune.org/peg/electricity-supply-quality-issues-persist | L (snippet only) |

## Could not verify
- MSEDCL SAIFI/SAIDI for rural areas or a full financial year. Quarterly SoP filings exist at merc.gov.in but extracts were fragmented. Do not quote any SAIFI/SAIDI number.
- Whether the 15 Sep write-up or sim uses any tariff other than rows 6-7. FY2026-27 is now the current year, so update economics.py if it uses Rs3.97/unit or older slabs.
- A 2024 MERC change to peak-hour windows: not found. Current ToD peak is 17:00-24:00 (row 8).
- Maharashtra-specific rural evening outage after 2019: no newer measured source found.
- iAWE licence and working download: not found.

## Claim cautions
- Prayas numbers are minutes of outage averaged over 5 pm to 11 pm in 2016-2019; they do not prove the 44 min dark figure in our sim. Use them to show rural evenings are worse than cities, nothing about household welfare.
