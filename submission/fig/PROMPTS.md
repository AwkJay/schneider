# Image-generation prompts for the four Feeder Flex figures

Paste one prompt per generation. Use the "shared style block" at the top of every prompt.
Target: 16:10 or 3:2 landscape, at least 2000 px wide, white background, PNG.
After generating, check every number against `FeederFlex-Idea-Submission.pdf` before using.
Replace the file in `submission/fig/` with the same filename and rebuild:
`cd submission && DOCX_DIR=<scratchpad> node build-writeup.js`.

---

## Shared style block (prepend to every prompt)

Style: a clean technical figure for an engineering report, not a marketing infographic. Flat vector look, white background, thin dark-grey lines, one accent colour (deep green #1F7A4D) plus one warning colour (brick red #B42318) and one secondary (amber #B7791F). Typography: a neutral sans-serif like IBM Plex Sans or Inter, all text horizontal, dark ink (#1B1F24) on white, secondary text in mid grey (#6B7280). No gradients, no drop shadows, no 3D, no glossy icons, no stock-photo elements, no decorative backgrounds, no rounded neon cards. Generous whitespace. Every word must be spelled exactly as given below; do not add any text that is not listed.

---

## fig1_minutes.png — grouped bar chart

Shared style block, then:

Draw a grouped bar chart titled nothing (no title). Y axis: "Minutes of dark per evening, 18:00 to 23:00", scale 0 to 80 with ticks every 20. X axis has four groups, in this order, with these labels under them:
1. "No battery"
2. "Shared battery, naive greedy"
3. "Shared battery, revenue-weighted"
4. "Shared battery, fairness ledger"

Each group has two bars side by side: the left bar is "Poorest household (T1)" in dark ink (#1B1F24), the right bar is "Richest household (T4)" in light grey (#D3D7DD). Bar heights, exactly:
- Group 1: T1 = 44, T4 = 44
- Group 2: T1 = 31, T4 = 2
- Group 3: T1 = 66, T4 = 0
- Group 4: T1 = 8, T4 = 8

Print the value above each bar (bold ink for T1, mid grey for T4). A thin dashed grey horizontal reference line at 44 with the label "no battery, 44 min" at its right end. One annotation in brick red above the 66 bar: "worse than no battery". One annotation in deep green above group 4: "equal, 36 min returned". A small two-swatch legend top-left with the two household labels. No chart border, no right or top axis lines, faint horizontal gridlines only.

---

## fig2_capsweep.png — line chart, sensitivity sweep

Shared style block, then:

Draw a line chart with no title. Y axis: "Poorest household, minutes of dark per evening", 0 to 70, ticks every 20. X axis label: "DISCOM evening feeder-import limit, share of 35 kW evening mean". Six x positions with two-line tick labels, spaced proportionally to the kW value:
"14 kW / 40%", "20 kW / 57%", "25 kW / 71%", "30 kW / 85%", "40 kW / 113%", "50 kW / 142%".

Three lines with markers, values at the six x positions in order:
- "No battery": mid grey, circle markers, values 45, 33, 24, 17, 5, 0
- "Revenue-weighted": brick red, square markers, values 66, 19, 9, 0, 0, 0
- "Fairness ledger": deep green, diamond markers, values 10, 0, 0, 0, 0, 0

Label each line directly at a clear point in its own colour instead of a legend box: "No battery" near the right end of the grey line, "Revenue-weighted" to the right of its 25 kW point, "Fairness ledger" just below its 20 kW point. Print the three values at the 14 kW position only (66 in red, 45 in grey, 10 in green). Faint horizontal gridlines, no top or right axis lines.

---

## fig3_architecture.png — three-layer system diagram

Shared style block, then:

Draw a system architecture diagram as three horizontal bands stacked top to bottom, each band labelled at its top-left in small grey capitals. Boxes are white rectangles with a thin dark border, a bold title line and one or two lines of smaller grey detail text. All connectors are straight orthogonal lines with right-angle bends and small arrowheads; no diagonals, no curves.

Top band label: "SHOW · apps and analytics". Three boxes left to right:
- "DISCOM view" — "stress forecast, voltage, loss ledger, DR receipt"
- "Resident view, Marathi" — "own passbook, tonight's plan, why the pump waited"
- "Cooperative ledger" — "monthly fee, solar credit, floor audit"

Middle band label: "DECIDE · edge control, Raspberry Pi at the distribution transformer". Three boxes left to right:
- "Forecaster" — "pvlib clear-sky + smart persistence, 24 h ahead"
- "Dispatch LP" (widest box, centre) — "HiGHS, 0.34 s per solve, re-solved every 6 h; feeder import at or under cap, battery SoC, flexible-load curtailment"
- "Fairness ledger" (pale green fill #EEF7F1, green border) — "per-household virtual SoC; 95% critical floor every day, financed from others' flexible load"

Bottom band label: "SENSE AND ACT · connected products". Four boxes left to right:
- "Feeder-head CT metering" — "15 min, Modbus RTU"
- "60 kWp solar + 20 kWh / 10 kW pack" — "hybrid PCS, Modbus TCP"
- "150 household controllers" — "ESP32 + PZEM-004T, two relays (flexible circuit), MQTT over TLS"
- "DISCOM DR signal" (pale red fill #FDF2F0, red border) — "evening import limit, HTTPS"

Connectors, by colour:
- Dark ink solid lines with upward arrows (data): metering → Forecaster; Forecaster → Dispatch LP; solar/pack → Dispatch LP; household controllers → Dispatch LP; Dispatch LP → DISCOM view; Dispatch LP → Resident view. Dispatch LP ↔ Fairness ledger is a short double-headed ink arrow.
- Amber solid lines with downward arrows (setpoints): Dispatch LP → solar/pack; Dispatch LP → household controllers. Keep these offset from the upward data lines so both are visible.
- Green dashed line (money): Fairness ledger → Cooperative ledger.
- Brick red solid lines (DISCOM signal): DISCOM DR signal → Dispatch LP; and a thin red line from DISCOM view back down to DISCOM DR signal, labelled "DR receipt".

A key row along the bottom of the figure with four short line samples and labels: "data" (ink), "setpoints" (amber), "money, monthly" (green dashed), "DISCOM signal" (red). Text must stay inside its box with clear padding; nothing overlaps.

---

## fig4_wireframes.png — two app wireframes side by side

Shared style block, then:

Draw two flat UI wireframes side by side on white, both clearly mock-ups (grey hairline borders, no device bezels, no photos).

LEFT, a narrow phone screen (about one third of the width), header "माझी वीज · Feeder Flex" in bold. Four stacked cards:
1. Card with green border. Small label "तुमचा साठा · your share", large bold value "0.9 kWh", and a five-cell battery indicator with four cells filled.
2. Card, label "आज संध्याकाळी · tonight". Two rows: "दिवे पंखा फ्रिज" with "guaranteed" in green on the right; "पंप" with "19:40–22:10, waits" in grey on the right.
3. Card, label "का? · why". Text: "MSEDCL limit 14 kW till 23:00." and below it in amber: "Pump moved so 3 homes keep lights."
4. Card, label "या महिन्याचे बिल · this month". Text: "fee ₹241 − solar credit ₹141 = ₹100", then a small outlined button "आक्षेप · dispute".
Footer in small grey: "illustrative values".

RIGHT, a wide web dashboard (about two thirds of the width). Header row: "Feeder 11 kV F-07 · Velhe · DISCOM view" bold left, a small green dot and "online" at right. Below, four stat tiles in one row with a small grey label and a large coloured value:
- "Peak import tonight" — "13.8 / 14 kW" in green
- "Tail voltage, min" — "0.94 pu" in amber
- "Loss vs baseline" — "−19.1%" in green
- "Floor met" — "150 of 150 today" in green
Below the tiles, a wide panel titled "Forecast vs cap, next 24 h" showing a smooth demand curve with a small morning bump and a large evening peak, a red dashed horizontal cap line, and the area of the evening peak above the cap shaded pale red with the label "gap: covered by battery + flex" in red. To its right a narrow panel "DR actions recommended" listing four lines: "19:30 shift 12 pumps", "20:15 discharge 9 kW", "21:00 hold cap 14 kW", "22:30 restore flex". Below, a full-width panel "Technical-loss ledger (month)" with the line "Baseline 1,410 kWh · with dispatch 1,141 kWh · saved 269 kWh · export CSV". Footer in small grey: "illustrative values".

Devanagari text must be rendered exactly as written; if the model cannot render Devanagari reliably, generate the wireframe with the English labels only and leave the Marathi to be added later.

---

## Checklist before using any generated image
- Every number matches the PDF tables (44/31/66/8; 45/33/24/17/5/0; 66/19/9/0/0/0; 10/0/0/0/0/0).
- No invented text, icons, logos or extra labels.
- Text is horizontal and readable when the image is printed 165 mm wide.
- Same colour means the same thing in every figure (green = fairness ledger, red = revenue-weighted or DISCOM signal, grey = no battery).
