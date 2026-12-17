// Feeder Flex Phase 2 prototype deck, drawing-sheet style. Numbers come from prototype/docs/RESULTS.md and sim_reference/economics.py.
// Build: NODE_PATH=<dir with pptxgenjs + sharp> node build-deck.js  -> FeederFlex-Prototype-Deck.pptx
const pptxgen = require("pptxgenjs");
const sharp = require("sharp");
const path = require("path");
const fs = require("fs");

const ART = path.join(__dirname, "art");
fs.mkdirSync(ART, { recursive: true });

const INK = "1E2B3C", GREY = "5F6B7A", LINE = "9AA3AF", RULE = "D5DAE0",
      GREEN = "1F7A4D", RED = "B42318", AMBER = "B7791F", WHITE = "FFFFFF";
const F = "Arial";
const TOTAL = 15;

// ---------- SVG art -------------------------------------------------------
async function png(name, w, h, body) {
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${w * 4}" height="${h * 4}" viewBox="0 0 ${w} ${h}" font-family="Liberation Sans, Arial, sans-serif">${body}</svg>`;
  const out = path.join(ART, name + ".png");
  fs.writeFileSync(path.join(ART, name + ".svg"), svg);
  await sharp(Buffer.from(svg)).png().toFile(out);
  return out;
}
const C = (h) => "#" + h;

// Drawing frame, units of 0.01 in on a 10 x 5.625 in slide.
function frameSvg() {
  let s = `<rect x="15" y="15" width="970" height="532.5" fill="none" stroke="${C(LINE)}" stroke-width="1.1"/>`;
  s += `<rect x="25" y="25" width="950" height="512.5" fill="none" stroke="${C(LINE)}" stroke-width="0.5"/>`;
  for (let k = 0; k <= 8; k++) {
    const x = 25 + k * 950 / 8;
    s += `<line x1="${x}" y1="15" x2="${x}" y2="25" stroke="${C(LINE)}" stroke-width="0.5"/><line x1="${x}" y1="537.5" x2="${x}" y2="547.5" stroke="${C(LINE)}" stroke-width="0.5"/>`;
    if (k < 8) {
      const cx = x + 950 / 16;
      s += `<text x="${cx}" y="22.5" font-size="6" fill="${C(LINE)}" text-anchor="middle">${k + 1}</text><text x="${cx}" y="545" font-size="6" fill="${C(LINE)}" text-anchor="middle">${k + 1}</text>`;
    }
  }
  "ABCD".split("").forEach((L, k) => {
    const y0 = 25 + k * 512.5 / 4, cy = y0 + 512.5 / 8 + 2;
    s += `<line x1="15" y1="${y0}" x2="25" y2="${y0}" stroke="${C(LINE)}" stroke-width="0.5"/><line x1="975" y1="${y0}" x2="985" y2="${y0}" stroke="${C(LINE)}" stroke-width="0.5"/>`;
    s += `<text x="20" y="${cy}" font-size="6" fill="${C(LINE)}" text-anchor="middle">${L}</text><text x="980" y="${cy}" font-size="6" fill="${C(LINE)}" text-anchor="middle">${L}</text>`;
  });
  // title block, bottom right
  s += `<rect x="760" y="507.5" width="215" height="30" fill="#FFFFFF" stroke="${C(LINE)}" stroke-width="0.6"/>`;
  s += `<line x1="880" y1="507.5" x2="880" y2="537.5" stroke="${C(LINE)}" stroke-width="0.5"/>`;
  return s;
}

// Single-line diagram for the title slide: 11 kV feeder, DT, LV bus, battery, solar, houses.
function sldSvg() {
  const ink = C(INK), g = C(GREEN), grey = C(GREY);
  const t = (x, y, txt, o = {}) => `<text x="${x}" y="${y}" font-size="${o.size || 9}" fill="${o.fill || grey}" text-anchor="${o.anchor || "middle"}" font-weight="${o.bold ? 700 : 400}">${txt}</text>`;
  let s = "";
  s += `<line x1="10" y1="30" x2="420" y2="30" stroke="${ink}" stroke-width="2"/>` + t(12, 22, "11 kV MSEDCL feeder", { anchor: "start" });
  s += `<line x1="90" y1="30" x2="90" y2="62" stroke="${ink}" stroke-width="1.4"/>`;
  s += `<circle cx="90" cy="76" r="14" fill="none" stroke="${ink}" stroke-width="1.4"/><circle cx="90" cy="96" r="14" fill="none" stroke="${ink}" stroke-width="1.4"/>`;
  s += t(112, 82, "Distribution", { anchor: "start" }) + t(112, 93, "transformer", { anchor: "start" });
  s += `<line x1="90" y1="110" x2="90" y2="140" stroke="${ink}" stroke-width="1.4"/>`;
  s += `<line x1="30" y1="140" x2="420" y2="140" stroke="${ink}" stroke-width="2.4"/>` + t(422, 136, "415 V", { anchor: "end" });
  // controller box tapped near the DT
  s += `<rect x="170" y="62" width="92" height="34" fill="#FFFFFF" stroke="${g}" stroke-width="1.4"/>` + t(216, 77, "Edge controller", { fill: g, bold: true }) + t(216, 89, "Raspberry Pi", { fill: g });
  s += `<line x1="216" y1="96" x2="216" y2="140" stroke="${g}" stroke-width="1" stroke-dasharray="3 2"/>`;
  // battery
  s += `<line x1="50" y1="140" x2="50" y2="172" stroke="${g}" stroke-width="1.4"/>`;
  [0, 1].forEach((k) => { const y = 172 + k * 12; s += `<line x1="36" y1="${y}" x2="64" y2="${y}" stroke="${g}" stroke-width="2"/><line x1="43" y1="${y + 6}" x2="57" y2="${y + 6}" stroke="${g}" stroke-width="2"/>`; });
  s += `<line x1="50" y1="190" x2="50" y2="204" stroke="${g}" stroke-width="1.4"/>` + t(50, 220, "Shared battery", { fill: g, bold: true }) + t(50, 231, "20 kWh", { fill: g });
  // solar
  s += `<line x1="130" y1="140" x2="130" y2="168" stroke="${ink}" stroke-width="1.4"/>`;
  s += `<rect x="108" y="168" width="44" height="30" fill="none" stroke="${ink}" stroke-width="1.3"/>`;
  [1, 2, 3].forEach((k) => (s += `<line x1="${108 + k * 11}" y1="168" x2="${108 + k * 11}" y2="198" stroke="${ink}" stroke-width="0.6"/>`));
  s += `<line x1="108" y1="183" x2="152" y2="183" stroke="${ink}" stroke-width="0.6"/>` + t(130, 220, "Rooftop solar") + t(130, 231, "60 kWp");
  // houses
  [205, 260, 315, 370].forEach((x) => {
    s += `<line x1="${x}" y1="140" x2="${x}" y2="170" stroke="${ink}" stroke-width="1.4"/>`;
    s += `<path d="M${x - 18} 186 L${x} 170 L${x + 18} 186 L${x + 18} 210 L${x - 18} 210 Z" fill="none" stroke="${ink}" stroke-width="1.3"/>`;
    s += `<circle cx="${x}" cy="196" r="4.5" fill="${g}"/>`;
  });
  s += t(287, 228, "150 households, each with a basic-load guarantee");
  return s;
}

// One house, two circuits. Controller only switches the flexible one.
function houseSvg() {
  const ink = C(INK), g = C(GREEN), r = C(GREY);
  const t = (x, y, txt, o = {}) => `<text x="${x}" y="${y}" font-size="${o.size || 12}" fill="${o.fill || ink}" text-anchor="${o.anchor || "start"}" font-weight="${o.bold ? 700 : 400}">${txt}</text>`;
  let s = "";
  s += t(10, 132, "From LV line", { fill: r, size: 11 });
  s += `<line x1="10" y1="142" x2="96" y2="142" stroke="${ink}" stroke-width="2"/>`;
  s += `<rect x="96" y="112" width="100" height="60" fill="#FFFFFF" stroke="${ink}" stroke-width="1.6"/>` + t(146, 137, "Home unit", { anchor: "middle", bold: true }) + t(146, 153, "ESP32 + meter", { anchor: "middle", fill: r, size: 11 });
  // basic circuit
  s += `<polyline points="196,128 230,128 230,58 300,58" fill="none" stroke="${g}" stroke-width="2.4"/>`;
  s += `<rect x="300" y="36" width="150" height="44" fill="#EEF7F1" stroke="${g}" stroke-width="1.4"/>` + t(375, 55, "Basic circuit", { anchor: "middle", bold: true, fill: g }) + t(375, 71, "lights, fan, phone, fridge", { anchor: "middle", size: 11 });
  s += t(236, 50, "always on", { fill: g, size: 11 });
  // flexible circuit with relay
  s += `<polyline points="196,156 230,156 230,226 254,226" fill="none" stroke="${ink}" stroke-width="2"/>`;
  s += `<circle cx="256" cy="226" r="2.5" fill="${ink}"/><line x1="256" y1="226" x2="278" y2="214" stroke="${ink}" stroke-width="2"/><circle cx="282" cy="226" r="2.5" fill="${ink}"/>`;
  s += `<line x1="282" y1="226" x2="300" y2="226" stroke="${ink}" stroke-width="2"/>` + t(267, 248, "relay", { anchor: "middle", fill: r, size: 10 });
  s += `<rect x="300" y="204" width="150" height="44" fill="#FFFFFF" stroke="${ink}" stroke-width="1.4"/>` + t(375, 223, "Flexible circuit", { anchor: "middle", bold: true }) + t(375, 239, "pump, geyser, AC", { anchor: "middle", size: 11 });
  s += t(375, 270, "can wait when supply is short", { anchor: "middle", fill: r, size: 11 });
  return s;
}


// ---------- deck ----------------------------------------------------------
(async () => {
  const frame = await png("frame", 1000, 562.5, frameSvg());
  const sld = await png("single-line", 430, 240, sldSvg());
  const house = await png("two-circuits", 460, 280, houseSvg());
  const SH = path.join(__dirname, "shots");
  const shot = (f) => path.join(SH, f);

  const pres = new pptxgen();
  pres.layout = "LAYOUT_16x9";
  pres.title = "Feeder Flex prototype";
  pres.author = "Awnikant Ajay";

  const txt = (s, t, o) => s.addText(t, Object.assign({ fontFace: F, fontSize: 16, color: INK, margin: 0, valign: "top" }, o));
  let n = 0;
  function sheet(title, source, notes) {
    const s = pres.addSlide();
    n += 1;
    s.background = { color: WHITE };
    s.addImage({ path: frame, x: 0, y: 0, w: 10, h: 5.625 });
    const cell = { y: 5.075, h: 0.3, fontSize: 7.5, color: GREY, align: "center", valign: "middle" };
    txt(s, "FEEDER FLEX", Object.assign({ x: 7.6, w: 1.2, bold: true, color: INK }, cell));
    txt(s, `SHEET ${String(n).padStart(2, "0")} OF ${TOTAL}`, Object.assign({ x: 8.8, w: 0.95 }, cell));
    if (title) txt(s, title, { x: 0.5, y: 0.42, w: 9, h: 0.8, fontSize: 22, bold: true, valign: "middle" });
    if (source) txt(s, source, { x: 0.45, y: 5.1, w: 7.0, h: 0.25, fontSize: 8, color: GREY, valign: "middle" });
    if (notes) s.addNotes(notes);
    return s;
  }
  const para = (items) => items.map((t, i) => {
    const runs = Array.isArray(t) ? t : [{ text: t }];
    return runs.map((r, j) => ({ text: r.text, options: Object.assign({ bold: !!r.bold, color: r.color }, j === runs.length - 1 && i < items.length - 1 ? { breakLine: true } : {}) }));
  }).flat();
  const tableOpts = (o) => Object.assign({ fontFace: F, fontSize: 12, color: INK, border: { type: "solid", pt: 0.5, color: RULE }, valign: "middle", margin: [4, 6, 4, 6] }, o);
  const TH = (t) => ({ text: t, options: { bold: true, color: INK, fill: { color: "EEF1F4" } } });
  const chartBase = {
    catAxisLabelFontSize: 12, catAxisLabelFontFace: F, catAxisLabelColor: INK, catAxisLineColor: LINE,
    valAxisLabelFontSize: 11, valAxisLabelColor: GREY, valAxisLineShow: false,
    valGridLine: { color: "E5E7EB", size: 0.5 }, catGridLine: { style: "none" },
    showLegend: true, legendPos: "t", legendFontSize: 12, legendFontFace: F,
  };

  // 1. Title
  {
    const s = sheet(null, null, "Hi, I am Awnikant Ajay, a student at IIIT Kalyani. Feeder Flex is a controller for one transformer. When the evening supply is short, it decides who keeps the light by a fixed rule. This deck is for the prototype round. Everything here was run on my laptop with simulated homes.");
    txt(s, [{ text: "Yuva Yodha Energy Tech Hackathon 2026", options: { breakLine: true } }, { text: "Challenge 03, Grid Reliability. Prototype round" }], { x: 0.5, y: 0.55, w: 4.6, h: 0.5, fontSize: 11, color: GREY });
    txt(s, "Feeder Flex", { x: 0.5, y: 1.35, w: 4.6, h: 0.8, fontSize: 42, bold: true });
    txt(s, "A working prototype that shares one community battery when the DISCOM limits evening supply", { x: 0.5, y: 2.2, w: 4.4, h: 1.2, fontSize: 18 });
    txt(s, [{ text: "Awnikant Ajay", options: { bold: true, breakLine: true } }, { text: "IIIT Kalyani, solo entrant" }], { x: 0.5, y: 3.6, w: 4.4, h: 0.6, fontSize: 14 });
    txt(s, "Prototype stage: working prototype with simulated load and meters", { x: 0.5, y: 4.45, w: 4.6, h: 0.3, fontSize: 10.5, color: GREY });
    s.addImage({ path: sld, x: 5.15, y: 1.45, w: 4.4, h: 2.46 });
  }

  // 2. Problem today
  {
    const s = sheet("Rural Maharashtra loses about 18 minutes of power every evening, six times a big city",
      "Source: Prayas ESMI, energy.prayaspune.org/esmi-in-maharashtra. 73 locations, 5 to 11 pm, voltage data 2016 to 2019. MERC DF and DSM Regulations 2024, Statement of Reasons.",
      "Prayas ESMI measured voltage at 73 places in Maharashtra from 2016 to 2019. Between 5 and 11 pm a rural place lost about 18 minutes a day on average, other municipal areas 7 and megacities 3. Rural places also had about 3 outages a day and about 20 hours of normal-voltage supply. The data is old and I did not find a newer measured source. MERC's 2024 rules ask each DISCOM for a flexibility obligation: 1.5 percent of previous year peak in year 1, rising to 3.5 percent in year 5. I do not quote any MSEDCL SAIFI or SAIDI because I could not verify one.");
    s.addChart(pres.charts.BAR, [{ name: "Minutes of outage, 5 to 11 pm", labels: ["Rural", "Other municipal", "Megacity"], values: [18, 7, 3] }], Object.assign({}, chartBase, {
      x: 0.45, y: 1.3, w: 5.0, h: 3.7, barDir: "col", barGapWidthPct: 60, chartColors: [INK], showLegend: false,
      showValue: true, dataLabelPosition: "outEnd", dataLabelFontSize: 13, dataLabelFontFace: F, dataLabelColor: INK,
      valAxisMinVal: 0, valAxisMaxVal: 22, valAxisMajorUnit: 5, valAxisTitle: "Minutes per evening", showValAxisTitle: true, valAxisTitleFontSize: 11, valAxisTitleColor: GREY,
    }));
    txt(s, para([
      "Rural Maharashtra sites also had about 3 outages a day and about 20 hours of normal-voltage supply.",
      "The data is from 2016 to 2019. I did not find a newer measured source.",
      "MERC's final 2024 rule asks DISCOMs for flexibility: 1.5% of last year's peak in year 1, 3.5% by year 5.",
    ]), { x: 5.8, y: 1.4, w: 3.7, h: 3.5, fontSize: 13.5, paraSpaceAfter: 9 });
  }

  // 3. What goes wrong
  {
    const s = sheet("On a short evening, profit-first dispatch leaves the poorest house darker than no battery",
      "Prototype simulation, 14 kW stress test, 150 homes, 20 kWh battery, 7 days (docs/RESULTS.md). Load is simulated.",
      "This is the stress test with the evening limit at 14 kW, about 40 percent of the mean evening demand. With no battery every house loses 178 minutes per evening. A battery that serves the highest-paying load first brings the richest tier to 0 but the poorest tier to 263 minutes, worse than no battery. The fair rule gives the poorest 35 and the richest 33. Total energy not served is the same, 614 kWh a week, for all three battery policies. Only the sharing changes.");
    const labels = ["No battery", "Greedy", "Profit first", "Fair rule"];
    s.addChart(pres.charts.BAR, [
      { name: "T1, poorest tier", labels, values: [178, 125, 263, 35] },
      { name: "T4, upper tier", labels, values: [178, 9, 0, 33] },
    ], Object.assign({}, chartBase, {
      x: 0.45, y: 1.3, w: 5.6, h: 3.7, barDir: "col", barGapWidthPct: 55, chartColors: [INK, "B8C0CA"],
      showValue: true, dataLabelPosition: "outEnd", dataLabelFontSize: 12, dataLabelFontFace: F, dataLabelColor: INK,
      valAxisMinVal: 0, valAxisMaxVal: 300, valAxisMajorUnit: 50, valAxisTitle: "Minutes dark per evening", showValAxisTitle: true, valAxisTitleFontSize: 11, valAxisTitleColor: GREY,
    }));
    txt(s, para([
      "Same battery, solar and demand in all four cases.",
      [{ text: "Profit first: ", bold: true, color: RED }, { text: "T4 gets 0 minutes dark, T1 gets 263." }],
      [{ text: "Fair rule: ", bold: true, color: GREEN }, { text: "35 and 33 minutes." }],
      "Energy not served is 614 kWh a week for all three battery policies.",
    ]), { x: 6.3, y: 1.45, w: 3.2, h: 3.4, fontSize: 14, paraSpaceAfter: 10 });
  }

  // 4. Our rule
  {
    const s = sheet("Every house keeps at least 95% of its basic load every day, and the basic circuit is never switched", null,
      "Each house has two circuits. The basic one carries lights, fan, phone charging and fridge. The controller never switches it. When the feeder is short, the controller delays pumps, geysers and ACs, which sit behind a relay. In the optimiser, the 95 percent floor is a hard constraint per house group per day. If the controller stops, the basic circuit stays on. In my fault test the flexible loads then run unmanaged, so the evening limit is not controlled and dark minutes show up. I claim that the lights do not go off because of the controller, not that supply is guaranteed.");
    s.addImage({ path: house, x: 0.5, y: 1.4, w: 5.0, h: 3.04 });
    txt(s, para([
      "Each house has a basic circuit and a flexible one.",
      "When supply is short, the controller delays pumps, geysers and ACs first.",
      "If the controller fails, the basic circuit stays on. The fault test in the app shows the cost: the evening limit is then not managed.",
    ]), { x: 5.9, y: 1.45, w: 3.6, h: 3.4, fontSize: 14, paraSpaceAfter: 10 });
  }

  // 5. What I built
  {
    const s = sheet("I built the controller, a solver, an API and three screens, and ran it on one simulated feeder",
      "Repo: <REPO_URL>. Python, FastAPI, HiGHS via PuLP, React. 19 tests. README and docs/RESULTS.md list every command.",
      "This is the feature list. The code is real: the optimiser, the fair rule, the rolling plan, the fault mode, the API and the screens. What is simulated is the households, the meters and the load. The CsvReplayMeters class is a stub for real meter data and is untested. The controller has not been run on a Raspberry Pi yet.");
    s.addTable([
      [TH("Feature"), TH("What it does"), TH("Status")],
      ["Rolling MPC with LP", "24 h look-ahead, 15-minute steps, re-plan every 6 h, HiGHS solver, 40 to 62 ms per solve", { text: "Built", options: { color: GREEN, bold: true } }],
      ["Four policies", "None, greedy, profit first and fair rule (95% of basic load per house, per day)", { text: "Built", options: { color: GREEN, bold: true } }],
      ["Fault mode", "Stop the controller. Basic circuits stay on, flexible loads run unmanaged", { text: "Built", options: { color: GREEN, bold: true } }],
      ["REST API and three screens", "DISCOM view, co-op operator, household app in Marathi and English, plus a Compare page", { text: "Built", options: { color: GREEN, bold: true } }],
      ["Real solar data", "PVGIS hourly data for Nashik 2020, 1443 kWh/kWp/yr", { text: "Real data", options: { color: GREEN, bold: true } }],
      ["Homes, meters, load", "150 homes in 4 tiers, simulated. Real meter reader is a stub", { text: "Simulated", options: { color: AMBER, bold: true } }],
      ["Raspberry Pi and CT clamps", "Bench kit planned", { text: "Planned", options: { color: GREY, bold: true } }],
    ], tableOpts({ x: 0.5, y: 1.3, w: 9, colW: [2.2, 5.6, 1.2], rowH: [0.3, 0.46, 0.46, 0.46, 0.46, 0.38, 0.38, 0.36], fontSize: 11.5 }));
  }

  // 6. Architecture
  {
    const s = sheet("The controller reads meters every 15 minutes and sends commands only to the flexible loads and the battery",
      "Full diagram: architecture.png. Green outline built, amber simulated, dashed grey planned.",
      "Left: the transformer, the meters or CT clamps, solar, the shared battery and the 150 homes with their two circuits. Middle: the controller. A meter source feeds a forecaster and then the LP with the fair rule. Commands go to the battery and the relays. Right: the DISCOM limit comes in and reports go out through the web app. Every 15 minutes there is a step. Every 6 hours the 24 hour plan is redone.");
    s.addImage({ path: path.join(__dirname, "architecture.png"), x: 0.4, y: 1.3, w: 6.6, h: 3.71 });
    txt(s, para([
      "Meters report every 15 min.",
      "Every 6 h the 24 h plan is redone.",
      "The 95% rule is a hard constraint in the LP.",
      "DISCOM limit comes in. Load shifted and energy not served go out.",
    ]), { x: 7.25, y: 1.4, w: 2.25, h: 3.5, fontSize: 11.5, paraSpaceAfter: 8 });
  }

  // 7. App screens 1
  {
    const s = sheet("The DISCOM view shows import against its limit, and the operator view shows who is dark",
      "Screenshots of the running prototype: 14 kW stress test, fair rule, day 1 at 22:00. Simulated feeder.",
      "Left is the DISCOM view. The red line is the evening limit. Feeder import stays on it, 0.0 kWh over the limit. The cards show battery energy moved out of the peak and flexible load delayed. Right is the co-op operator view with minutes dark per tier, the battery, the controller action log and a button to test the fail-safe. All data is simulated.");
    s.addImage({ path: shot("01-discom.png"), x: 0.45, y: 1.3, w: 4.45, h: 2.64 });
    s.addImage({ path: shot("02-operator.png"), x: 5.1, y: 1.3, w: 4.45, h: 2.64 });
    txt(s, "DISCOM view: feeder import held at the 14 kW limit, with load shifted and demand-response actions counted.", { x: 0.45, y: 4.05, w: 4.4, h: 0.8, fontSize: 12 });
    txt(s, "Co-op operator view: minutes dark per tier, battery state, fairness gap, action log and a fail-safe test button.", { x: 5.1, y: 4.05, w: 4.4, h: 0.8, fontSize: 12 });
  }

  // 8. App screens 2
  {
    const s = sheet("Each household sees its own basic supply, battery share and bill in Marathi",
      "Screenshots of the running prototype, house 5 (T1). Marathi text was written by me and needs a native-speaker review.",
      "This is the household app in Marathi, with an English toggle. It shows today's basic supply against the 95 percent target, the household's share of the battery in kWh, and an estimate of the monthly bill. For the poorest tier the bill is Rs 241 minus a solar credit of Rs 141, so Rs 100. The Compare page on the right runs all four policies and the limit sweep. The Marathi strings are mine and I have not had them checked by a native speaker.");
    s.addImage({ path: shot("04-household-mr.png"), x: 0.5, y: 1.25, w: 2.4, h: 3.59 });
    s.addImage({ path: shot("05-compare.png"), x: 3.2, y: 1.3, w: 3.7, h: 2.6 });
    txt(s, "Compare page: all four policies and the evening-limit sweep.", { x: 3.2, y: 3.98, w: 3.7, h: 0.5, fontSize: 11.5, color: GREY });
    txt(s, para([
      "Basic supply today against the 95% target.",
      "Battery share in kWh.",
      "Monthly bill estimate with the solar credit.",
    ]), { x: 7.15, y: 1.4, w: 2.4, h: 3.2, fontSize: 12.5, paraSpaceAfter: 8 });
  }

  // 9. Results chart
  {
    const s = sheet("On normal evenings the battery covers the gap. On shortage evenings the rule decides who stays lit",
      "Prototype simulation, 20 kWh battery, 7 days, simulated solar and load (docs/RESULTS.md). 40.7 kW is our calibration to the ESMI average, an assumption.",
      "I calibrated the evening limit to 40.7 kW so that with no battery the average house gets about 18 minutes dark, which matches the Prayas ESMI rural evening average. This calibration is my modelling assumption, because ESMI outages have many causes. At 40.7 kW any policy with the 20 kWh battery gives 0 minutes and energy not served falls from 75 to 1 kWh a week. As the limit drops, no battery gives 133 minutes at 20 kW and 178 at 14 kW. Profit-first helps a bit at 20 kW with 75 and is worse than no battery at 14 kW with 263. The fair rule gives 0 at 20 kW and 35 at 14 kW. Trade-off: under the 14 kW stress the fair rule gives more short interruptions, 21 against 7 per week for T1.");
    const labels = ["14 stress", "20 shortage", "25", "30", "40", "40.7 typical", "50"];
    s.addChart(pres.charts.LINE, [
      { name: "No battery", labels, values: [178, 133, 98, 67, 20, 18, 0] },
      { name: "Profit first", labels, values: [263, 75, 34, 0, 0, 0, 0] },
      { name: "Fair rule", labels, values: [35, 0, 0, 0, 0, 0, 0] },
    ], Object.assign({}, chartBase, {
      x: 0.45, y: 1.3, w: 6.0, h: 3.7, chartColors: ["9AA1AB", RED, GREEN], lineSize: 2.5, lineDataSymbol: "circle", lineDataSymbolSize: 7,
      catAxisLabelFontSize: 10, catAxisTitle: "DISCOM evening limit (kW)", showCatAxisTitle: true, catAxisTitleFontSize: 11, catAxisTitleColor: GREY,
      valAxisMinVal: 0, valAxisMaxVal: 280, valAxisMajorUnit: 40, valAxisTitle: "T1 (poorest) minutes dark per evening", showValAxisTitle: true, valAxisTitleFontSize: 11, valAxisTitleColor: GREY,
    }));
    txt(s, para([
      "At 40.7 kW the battery removes the gap for every policy. ENS falls from 75 to 1 kWh a week.",
      "At 20 kW the fair rule gives 0 minutes for T1. Profit first gives 75.",
      [{ text: "Trade-off: ", bold: true }, { text: "at 14 kW the fair rule has more short cuts, 21 against 7 a week for T1." }],
    ]), { x: 6.7, y: 1.4, w: 2.85, h: 3.5, fontSize: 12.5, paraSpaceAfter: 9 });
  }

  // 10. Key metric
  {
    const s = sheet("My key metric is minutes of light lost by the poorest tier, and the fair rule cuts it from 133 to 0 at 20 kW",
      "Prototype simulation, simulated load and perfect forecast, single seed (42). Minutes dark = unmet basic-load energy divided by the tier's mean basic evening draw.",
      "The metric is minutes dark per evening for the poorest tier, T1, averaged over 7 evenings. It is the unmet basic-load energy divided by the mean basic evening draw of a T1 house, about 92 watts. At 20 kW, no battery gives 133 minutes, profit first 75 and the fair rule 0. At the 14 kW stress test the numbers are 178, 263 and 35. At the calibrated 40.7 kW they are 18, 0 and 0. The fair rule does not change total energy lost, only who loses it. It costs more short interruptions, 21 against 7 for T1 at 14 kW. This is one seed with a perfect forecast and simulated load, so I do not give confidence intervals.");
    s.addTable([
      [TH("T1 minutes dark per evening"), TH("No battery"), TH("Profit first"), TH("Fair rule")],
      ["Typical evening, 40.7 kW", "18", "0", "0"],
      [{ text: "Shortage evening, 20 kW", options: { bold: true } }, "133", "75", { text: "0", options: { bold: true, color: GREEN } }],
      ["Stress test, 14 kW", "178", { text: "263", options: { color: RED, bold: true } }, "35"],
    ], tableOpts({ x: 0.5, y: 1.55, w: 5.6, colW: [2.6, 1.0, 1.0, 1.0], rowH: 0.5, fontSize: 13, align: "center" }));
    txt(s, [{ text: "133 to 0", options: { bold: true, fontSize: 40, color: GREEN, breakLine: true } }, { text: "minutes dark for the poorest tier at a 20 kW limit", options: { fontSize: 13, color: GREY } }], { x: 6.5, y: 1.55, w: 3.0, h: 1.4 });
    txt(s, para([
      "Energy not served is the same for every battery policy. The rule changes who gets the light.",
      "Cost: more short interruptions under stress, T1 SAIFI-style 21 against 7 a week.",
    ]), { x: 6.5, y: 3.15, w: 3.0, h: 1.8, fontSize: 12, paraSpaceAfter: 8 });
    txt(s, "Solve time: 40 to 62 ms per 15-minute step on a laptop. A Raspberry Pi is not tested yet.", { x: 0.5, y: 3.85, w: 5.6, h: 0.6, fontSize: 12.5 });
  }

  // 11. Cost
  {
    const s = sheet("The bench kit costs about ₹14,500, and one transformer costs ₹45.1 lakh with solar and battery",
      "Prices are estimates from Indian retailers, Oct 2026: ThinkRobotics, KSP Electronics, Robocraze, Robu.in, Probots. Scale cost from sim_reference/economics.py. Battery: BNEF 2025 stationary pack $70/kWh (global).",
      "Software is free and open source, so the prototype itself cost no money. A small bench kit with a Raspberry Pi 5, CT clamps, an ADC, a PZEM meter and a relay board is about 14,500 rupees by my estimate. For one transformer with 150 homes, economics.py gives 45.1 lakh including 60 kWp solar and a 20 kWh battery, which is about 30,000 rupees a home. Running cost is 2.6 lakh a year. The controller part alone, the 150 home units plus the feeder metering and edge box, is 5.1 lakh before contingency. The battery at 18,000 rupees per kWh is my assumption. BNEF reports a global stationary pack price of 70 dollars per kWh, but I did not find a reliable installed price for India.");
    s.addTable([
      [TH("Prototype bench kit (estimate)"), TH("₹")],
      ["Raspberry Pi 5 8GB, PSU, cooler, SD card", "10,800"],
      ["3 CT clamps (SCT-013, 30 A)", "1,350"],
      ["ADS1115 ADC + PZEM-004T v3 meter", "670"],
      ["4-channel relay module, wiring, lamps, box", "1,700"],
      [{ text: "Total, about", options: { bold: true } }, { text: "14,500", options: { bold: true } }],
    ], tableOpts({ x: 0.5, y: 1.3, w: 4.4, colW: [3.5, 0.9], rowH: 0.4, fontSize: 11.5 }));
    s.addTable([
      [TH("Scale, per transformer (150 homes)"), TH("Cost")],
      ["Full system with solar and battery", "₹45.1 lakh"],
      ["Running cost per year", "₹2.6 lakh"],
      ["Controller only (150 home units, meters, edge box)", "₹5.1 lakh"],
    ], tableOpts({ x: 5.1, y: 1.3, w: 4.4, colW: [3.1, 1.3], rowH: 0.4, fontSize: 11.5 }));
    txt(s, "Battery is assumed at ₹18,000/kWh installed. Software cost is ₹0. Controller-only running cost is about ₹75,000 a year (my estimate from economics.py lines).", { x: 5.1, y: 3.1, w: 4.4, h: 1.0, fontSize: 11.5, color: GREY });
    txt(s, "The kit total is a quote-level estimate. Check each seller before buying.", { x: 0.5, y: 3.85, w: 4.4, h: 0.5, fontSize: 11.5, color: GREY });
  }

  // 12. Business model
  {
    const s = sheet("A village co-op owns the system and pays for it with a small fixed fee plus a per-unit fee",
      "economics.py: 10-year loan at 10%, solar credit at the FY26 slab ₹5.74/unit (FY27 slab is ₹5.56, MERC Case 75 of 2025). Virtual net metering and PM Surya Ghar eligibility are unverified.",
      "The co-op owns the solar, battery and controller. Households pay 50 rupees fixed plus 3.97 rupees a unit. The 3.97 is the co-op's own fee and not an MSEDCL tariff. With the PM Surya Ghar subsidy for the group, the poorest tier pays about 100 rupees a month after the solar credit and a T4 house pays about 282. The credit depends on virtual net metering, which I have not confirmed. The subsidy amounts come from secondary sources. A second revenue idea is to give the DISCOM the load-shift and ENS records for its MERC flexibility obligation. I have not tested whether any DISCOM would pay for this.");
    txt(s, para([
      [{ text: "Owner: ", bold: true }, { text: "a village co-op of the 150 households." }],
      [{ text: "Fee: ", bold: true }, { text: "₹50 fixed + ₹3.97 per unit. This is the co-op's own fee, not an MSEDCL tariff." }],
      [{ text: "Money in: ", bold: true }, { text: "member fees, the solar credit on bills and a group subsidy." }],
      [{ text: "Idea to test: ", bold: true }, { text: "DISCOM records for the MERC flexibility obligation." }],
    ]), { x: 0.5, y: 1.4, w: 4.2, h: 3.3, fontSize: 13, paraSpaceAfter: 9 });
    s.addTable([
      [TH("Household"), TH("Fee"), TH("Solar credit"), TH("Net / month")],
      ["T1, 48 units", "₹241", "₹141", { text: "₹100", options: { bold: true } }],
      ["T2, 78 units", "₹360", "₹229", "₹131"],
      ["T3, 120 units", "₹527", "₹353", "₹174"],
      ["T4, 225 units", "₹944", "₹661", "₹282"],
    ], tableOpts({ x: 5.0, y: 1.45, w: 4.5, colW: [1.5, 0.9, 1.1, 1.0], rowH: 0.38, fontSize: 12 }));
    txt(s, "With the group subsidy of ₹18,000 per kW on 60 kWp. Without any grant the gross cost is ₹542 per home per month.", { x: 5.0, y: 3.5, w: 4.5, h: 0.8, fontSize: 11.5, color: GREY });
  }

  // 13. Rollout
  {
    const s = sheet("Next I will test on a Raspberry Pi bench kit, then use real meter data, then find one co-op to pilot", null,
      "Users are the DISCOM section engineer, the co-op operator and the households. First I finish the bench kit with a Pi, CT clamps and a relay switching a lamp, and measure the solve time on the Pi. Then I replace the simulated load with real meter data and add a forecast with errors. Then I look for one transformer and one co-op, after a legal check on virtual net metering and on a co-op supplying its members. The dates are my plan, not commitments.");
    const steps = [
      ["Now to 7 Dec", "Submit prototype", "Repo, demo video, screenshots, this deck."],
      ["Dec to Feb", "Bench kit", "Pi 5, CT clamps, relay on a lamp. Measure solve time on the Pi."],
      ["Feb to Apr", "Real data", "Real meter readings in place of simulated load. Forecast with errors."],
      ["After that", "One transformer", "A co-op and an MSEDCL engineer. Legal check on net metering first."],
    ];
    s.addShape(pres.shapes.LINE, { x: 0.6, y: 1.65, w: 8.1, h: 0, line: { color: INK, width: 1.25 } });
    steps.forEach(([tag, h, d], i) => {
      const x = 0.5 + i * 2.3;
      s.addShape(pres.shapes.DIAMOND, { x: x + 0.02, y: 1.53, w: 0.24, h: 0.24, fill: { color: i === 0 ? GREEN : WHITE }, line: { color: i === 0 ? GREEN : INK, width: 1.25 } });
      txt(s, tag, { x, y: 1.95, w: 2.1, h: 0.28, fontSize: 11, color: i === 0 ? GREEN : GREY, bold: true });
      txt(s, h, { x, y: 2.25, w: 2.1, h: 0.35, fontSize: 16, bold: true });
      txt(s, d, { x, y: 2.65, w: 2.05, h: 1.2, fontSize: 12.5 });
    });
    txt(s, [{ text: "Who uses it: ", options: { bold: true } }, { text: "the DISCOM engineer sets the evening limit, the co-op operator checks the daily 95%, households read their own page in Marathi." }], { x: 0.5, y: 4.0, w: 9, h: 0.8, fontSize: 13 });
  }

  // 14. Impact and limits
  {
    const s = sheet("The claim is minutes of light and who gets them, and the results depend on several simulated inputs",
      "Aklin, Bayer, Harish & Urpelainen, Science Advances 3, e1602153 (2017). Full limits in docs/RESULTS.md.",
      "I claim only minutes of light and who gets them. I do not claim any welfare, income or health effect, because a large Indian study by Aklin and colleagues found no such effect from small solar projects. I do not link power cuts to heat deaths. I did not find an existing Indian shared-battery scheme with a per-house guarantee, but that is what my research found and not a proof. The limits on the right are the ones that can change the numbers.");
    txt(s, [{ text: "Impact", options: { bold: true, color: GREEN, breakLine: true } }, ...para([
      "More minutes of light for the poorest houses when supply is short.",
      "A record the DISCOM can use for its flexibility obligation (1.5% to 3.5% of peak).",
      "Basic circuits stay on if the controller fails.",
    ])], { x: 0.5, y: 1.35, w: 4.2, h: 3.5, fontSize: 13, paraSpaceAfter: 8 });
    txt(s, [{ text: "Limits", options: { bold: true, color: RED, breakLine: true } }, ...para([
      "Load is simulated. Forecast is perfect.",
      "One seed (42), so no confidence intervals.",
      "Not tested on a Raspberry Pi.",
      "Delayed flexible load counts as lost, so ENS is an upper bound.",
      "More short interruptions under stress.",
      "Solar credit and subsidy rules are unverified.",
    ])], { x: 5.0, y: 1.35, w: 4.5, h: 3.6, fontSize: 12.5, paraSpaceAfter: 6 });
  }

  // 15. Team
  {
    const s = sheet("A solo entry from IIIT Kalyani, with the code and demo linked below", null,
      "A little about me. I am Awnikant Ajay, a student at IIIT Kalyani, and this is a solo entry. I got National Rank 31 in the Amazon ML Challenge 2026 and have contributed to vulnerability research for NASA and Cisco. I did the simulation, the optimiser, the app and the costing. In one line: on normal days the battery covers the gap, and on shortage days a fixed rule decides who stays lit.");
    txt(s, "Awnikant Ajay", { x: 0.5, y: 1.4, w: 5.5, h: 0.5, fontSize: 26, bold: true });
    txt(s, "Student, IIIT Kalyani. Solo entrant.", { x: 0.5, y: 1.95, w: 5.5, h: 0.3, fontSize: 13, color: GREY });
    txt(s, [
      { text: "National Rank 31, Amazon ML Challenge 2026", options: { bullet: { indent: 12 }, breakLine: true } },
      { text: "Contributed to NASA and Cisco vulnerability research", options: { bullet: { indent: 12 }, breakLine: true } },
      { text: "Built the simulation, optimiser, app and costing", options: { bullet: { indent: 12 } } },
    ], { x: 0.5, y: 2.5, w: 5.5, h: 1.3, fontSize: 15, paraSpaceAfter: 8 });
    txt(s, [{ text: "linkedin.com/in/awnikant", options: { hyperlink: { url: "https://www.linkedin.com/in/awnikant/" }, color: GREEN, underline: true } }], { x: 0.5, y: 3.95, w: 5.5, h: 0.3, fontSize: 13 });
    s.addShape(pres.shapes.RECTANGLE, { x: 6.4, y: 1.4, w: 3.1, h: 2.85, fill: { color: "F4F6F8" }, line: { color: LINE, width: 0.75 } });
    txt(s, [
      { text: "Links", options: { bold: true, color: GREEN, fontSize: 12, breakLine: true } },
      { text: "Repo: <REPO_URL>", options: { fontSize: 12, breakLine: true } },
      { text: "Demo video: <VIDEO_URL>", options: { fontSize: 12, breakLine: true } },
      { text: "Live demo: <LIVE_URL>", options: { fontSize: 12, breakLine: true } },
      { text: " ", options: { fontSize: 6, breakLine: true } },
      { text: "On normal days the battery covers the gap. On shortage days the rule decides who stays lit.", options: { bold: true, fontSize: 13 } },
    ], { x: 6.58, y: 1.55, w: 2.75, h: 2.6 });
    txt(s, "References: Prayas ESMI (energy.prayaspune.org/esmi-in-maharashtra); MERC DF and DSM Regulations 2024 SoR; MERC Case 75 of 2025; EU JRC PVGIS v5.2; BNEF battery price survey 2025; Aklin et al., Science Advances 3, e1602153 (2017).", { x: 0.5, y: 4.45, w: 9, h: 0.5, fontSize: 9, color: GREY });
  }

  await pres.writeFile({ fileName: path.join(__dirname, "FeederFlex-Prototype-Deck.pptx") });
  console.log("wrote deck,", n, "slides");
})();
