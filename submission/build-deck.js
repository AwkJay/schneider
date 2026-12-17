// Feeder Flex deck, drawing-sheet style. Numbers come from FeederFlex-Idea-Submission.pdf; change both together.
// Build: NODE_PATH=<dir with pptxgenjs + sharp> node build-deck.js  -> FeederFlex-Deck.pptx
const pptxgen = require("pptxgenjs");
const sharp = require("sharp");
const path = require("path");
const fs = require("fs");
const FIG = (f) => path.join(__dirname, "fig", f);
const ART = path.join(__dirname, "fig", "deck-art");
fs.mkdirSync(ART, { recursive: true });

const INK = "1E2B3C", GREY = "5F6B7A", LINE = "9AA3AF", RULE = "D5DAE0",
      GREEN = "1F7A4D", RED = "B42318", AMBER = "B7791F", WHITE = "FFFFFF";
const F = "Arial";
const TOTAL = 12;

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

// Typical day: solar vs household demand, evening gap shaded. Shape only.
function daySvg() {
  const X = (h) => 46 + h * (440 - 46) / 24, Y = (v) => 250 - v * 2;
  const pts = (f) => Array.from({ length: 97 }, (_, i) => { const h = i / 4; return `${X(h).toFixed(1)},${Y(f(h)).toFixed(1)}`; }).join(" ");
  const solar = (h) => (h < 6.2 || h > 17.8) ? 0 : 95 * Math.sin(Math.PI * (h - 6.2) / 11.6);
  const demand = (h) => 30 + 16 * Math.exp(-((h - 8) ** 2) / 3) + 62 * Math.exp(-((h - 21) ** 2) / 4.5) - 8 * Math.exp(-((h - 3.5) ** 2) / 6);
  let gap = `${X(18)},${Y(0)} `;
  for (let i = 72; i <= 92; i++) { const h = i / 4; gap += `${X(h).toFixed(1)},${Y(demand(h)).toFixed(1)} `; }
  gap += `${X(23)},${Y(0)}`;
  let s = `<polygon points="${gap}" fill="#FBE4E1"/>`;
  s += `<line x1="46" y1="250" x2="440" y2="250" stroke="${C(LINE)}" stroke-width="1"/>`;
  [0, 6, 12, 18, 24].forEach((h) => (s += `<line x1="${X(h)}" y1="250" x2="${X(h)}" y2="255" stroke="${C(LINE)}"/><text x="${X(h)}" y="268" font-size="11" fill="${C(GREY)}" text-anchor="middle">${String(h).padStart(2, "0")}:00</text>`));
  s += `<polyline points="${pts(solar)}" fill="none" stroke="${C(AMBER)}" stroke-width="2.5"/>`;
  s += `<polyline points="${pts(demand)}" fill="none" stroke="${C(INK)}" stroke-width="2.5"/>`;
  s += `<text x="${X(12)}" y="${Y(100)}" font-size="12" fill="${C(AMBER)}" text-anchor="middle" font-weight="700">Rooftop solar</text>`;
  s += `<text x="${X(7.6)}" y="${Y(54)}" font-size="12" fill="${C(INK)}" text-anchor="middle" font-weight="700">Household demand</text>`;
  s += `<text x="${X(20.5)}" y="${Y(102)}" font-size="12" fill="${C(RED)}" text-anchor="middle" font-weight="700">Evening gap</text>`;
  s += `<text x="${X(20.5)}" y="${Y(94)}" font-size="10.5" fill="${C(RED)}" text-anchor="middle">no solar, peak demand</text>`;
  s += `<text x="46" y="292" font-size="10" fill="${C(GREY)}">Shape only, for illustration. Peak time from Prayas eMARC metered data.</text>`;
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
  const day = await png("evening-gap", 460, 300, daySvg());
  const house = await png("two-circuits", 460, 280, houseSvg());

  const pres = new pptxgen();
  pres.layout = "LAYOUT_16x9";
  pres.title = "Feeder Flex";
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

  // 1. Title
  {
    const s = sheet(null, null, "Hi, I am Awnikant Ajay. Feeder Flex is about one question: when there is not enough power in the evening, who gets the light? We built a controller that answers that with a fixed, fair rule.");
    txt(s, [{ text: "Yuva Yodha Energy Tech Hackathon 2026", options: { breakLine: true } }, { text: "Challenge 03, Grid Reliability" }], { x: 0.5, y: 0.55, w: 4.6, h: 0.5, fontSize: 11, color: GREY });
    txt(s, "Feeder Flex", { x: 0.5, y: 1.35, w: 4.6, h: 0.8, fontSize: 42, bold: true });
    txt(s, "Sharing one community battery fairly when the DISCOM limits evening supply", { x: 0.5, y: 2.2, w: 4.4, h: 1.0, fontSize: 18 });
    txt(s, [{ text: "Awnikant Ajay", options: { bold: true, breakLine: true } }, { text: "IIIT Kalyani" }], { x: 0.5, y: 3.6, w: 4.4, h: 0.6, fontSize: 14 });
    txt(s, "Case study: one transformer, about 150 homes, Pune district, Maharashtra", { x: 0.5, y: 4.45, w: 4.6, h: 0.3, fontSize: 10.5, color: GREY });
    s.addImage({ path: sld, x: 5.15, y: 1.45, w: 4.4, h: 2.46 });
  }

  // 2. Problem
  {
    const s = sheet("After sunset, solar goes to zero and the DISCOM has to limit feeder load",
      "Sources: Prayas eMARC data, 2018–20; Loksatta, 9 June 2026; MERC DSM Regulations 2024.",
      "Solar helps in the day, but the evening peak comes after sunset. When supply is short the DISCOM already chooses who gets power, like after the Nashik storm. The problem is that this is decided case by case, on the phone, and nobody can check if it was fair.");
    s.addImage({ path: day, x: 0.5, y: 1.35, w: 5.0, h: 3.26 });
    txt(s, para([
      "Household demand peaks around 9 pm, when solar is zero.",
      "In a shortage, MSEDCL already decides who gets power first. After the Nashik storm in June 2026, homes were restored before farm pump feeders.",
      [{ text: "Right now this is done over phone calls, with no fixed rule anyone can check.", bold: true }],
      "MERC's 2024 rules also ask DISCOMs to shift 7% of their peak demand within 5 years, so they need tools for this.",
    ]), { x: 5.85, y: 1.4, w: 3.65, h: 3.55, fontSize: 13.5, paraSpaceAfter: 8 });
  }

  // 3. What goes wrong
  {
    const s = sheet("A shared battery run for profit leaves the poorest house darker than having no battery",
      "Our simulation: 150 homes, 20 kWh battery, 14 kW evening limit, 7 days (sim/run_week.py).",
      "We simulated a week. Without a battery everyone gets 44 minutes of darkness. If the battery operator just maximises revenue, the rich house gets zero and the poor house gets 66 minutes, which is worse than no battery. With our rule both get 8 minutes. The total energy served is the same, only the sharing changes.");
    const labels = ["No battery", "Greedy", "Profit-based", "Our rule"];
    s.addChart(pres.charts.BAR, [
      { name: "Poorest house", labels, values: [44, 31, 66, 8] },
      { name: "Richest house", labels, values: [44, 2, 0, 8] },
    ], {
      x: 0.45, y: 1.3, w: 5.4, h: 3.7, barDir: "col", barGapWidthPct: 55, chartColors: [INK, "B8C0CA"],
      showValue: true, dataLabelPosition: "outEnd", dataLabelFontSize: 12, dataLabelFontFace: F, dataLabelColor: INK,
      catAxisLabelFontSize: 12, catAxisLabelFontFace: F, catAxisLabelColor: INK, catAxisLineColor: LINE,
      valAxisMinVal: 0, valAxisMaxVal: 80, valAxisMajorUnit: 20, valAxisLabelFontSize: 11, valAxisLabelColor: GREY, valAxisLineShow: false,
      valAxisTitle: "Minutes of dark per evening", showValAxisTitle: true, valAxisTitleFontSize: 11, valAxisTitleColor: GREY,
      valGridLine: { color: "E5E7EB", size: 0.5 }, catGridLine: { style: "none" }, showLegend: true, legendPos: "t", legendFontSize: 12, legendFontFace: F,
    });
    txt(s, para([
      "Same battery, same solar, same demand in all three battery cases.",
      [{ text: "Profit-based: ", bold: true, color: RED }, { text: "the richest house gets 0 minutes of dark, the poorest gets 66." }],
      [{ text: "Our rule: ", bold: true, color: GREEN }, { text: "8 minutes each." }],
      "Total energy served is the same (614 kWh a week). Only the sharing changes.",
    ]), { x: 6.15, y: 1.45, w: 3.35, h: 3.4, fontSize: 14.5, paraSpaceAfter: 10 });
  }

  // 4. Our rule
  {
    const s = sheet("Our rule: every house gets at least 95% of its basic load, every day", null,
      "Every house has two circuits. The basic one is never touched. When the feeder is short, the controller delays pumps, geysers and ACs in other homes so that everyone's basic load stays on. Because we only switch the flexible circuit, a fault in our box cannot switch off anyone's lights.");
    s.addImage({ path: house, x: 0.5, y: 1.35, w: 5.2, h: 3.17 });
    txt(s, para([
      "Each house is split into a basic circuit and a flexible one.",
      "When the feeder is short, the controller delays pumps, geysers and ACs so every home keeps its basic load on.",
      "We never switch the basic circuit. If our unit fails, the lights stay on.",
      "Each home can see its own kWh balance in Marathi.",
    ]), { x: 6.0, y: 1.45, w: 3.5, h: 3.4, fontSize: 14.5, paraSpaceAfter: 10 });
  }

  // 5. Challenge fit
  {
    const s = sheet("Feeder Flex covers the main goals of Challenge 03",
      "Loss figure is from the IEEE 33-bus test feeder (3.7 MW system), a scale study and not a site result.",
      "This table maps the challenge goals to what we built and what we measured. The loss number is from a standard test feeder, much bigger than our site, so I present it as a scale study only.");
    s.addTable([
      [TH("Challenge goal"), TH("What Feeder Flex does"), TH("What we measured")],
      ["Handle solar intermittency", "Forecasts the next evening's gap and charges the battery from rooftop solar during the day", "A 12-hour forecast gives the same result as a perfect one"],
      ["Improve reliability", "Tracks minutes of dark per evening for every house, plus SAIDI and SAIFI", "Poorest house: 44 to 8 minutes"],
      ["Manage peak demand", "Keeps feeder import under the DISCOM's evening limit", "8 min dark at a 60% cut, zero at 43%"],
      ["Reduce technical losses", "Battery sits at the weak end of the line", "19.1% lower loss on a test feeder"],
      ["Support the DISCOM", "Gives a load forecast, suggested DR actions, and a record of load shifted and losses saved", "Data the DISCOM can file for MERC's 7% peak-shift rule"],
      ["Suit Indian conditions", "Works with CT clamps where there is no smart meter, runs without internet, Marathi app", "Solves in 0.34 s on a Raspberry Pi"],
    ], tableOpts({ x: 0.5, y: 1.35, w: 9, colW: [2.2, 4.0, 2.8], rowH: [0.32, 0.55, 0.45, 0.45, 0.45, 0.55, 0.55] }));
  }

  // 6. Users
  {
    const s = sheet("The app shows each user only what they need", "Wireframes with sample values.",
      "There are three users. The resident sees tonight's plan and their own balance. The co-op operator checks once a day that every house got its 95%. The DISCOM sees the forecast against its limit and a loss report it can file.");
    s.addImage({ path: path.join(ART, "fig4_wireframes-crop.png"), x: 0.45, y: 1.15, w: 7.48, h: 3.7 });
    txt(s, para([
      [{ text: "Resident", bold: true, color: GREEN }], "Tonight's plan, own balance, bill, dispute button.",
      [{ text: "Co-op operator", bold: true, color: GREEN }], "Daily check that every house got its 95%.",
      [{ text: "DISCOM", bold: true, color: GREEN }], "Forecast against its limit, loss report.",
    ]), { x: 8.15, y: 1.25, w: 1.4, h: 3.6, fontSize: 11, paraSpaceAfter: 3 });
  }

  // 7. Technical approach
  {
    const s = sheet("The controller runs on a Raspberry Pi and solves in 0.34 s",
      "Built with Python, PuLP + HiGHS, RAMP, pvlib and pandapower.",
      "Data comes up from the meters, decisions go down to the battery and the relays. The optimiser is a linear program. Our first version with on/off variables took more than 10 minutes, so we reformulated it and now it is exact and takes a third of a second.");
    s.addImage({ path: path.join(ART, "fig3_architecture-crop.png"), x: 0.45, y: 1.15, w: 5.93, h: 3.75 });
    txt(s, para([
      "Meters report every 15 minutes. The plan for the next 24 hours is redone every 6 hours.",
      "The optimiser is a linear program. Our first version with on/off variables took over 600 s, so we rewrote it.",
      "The 95% rule is a hard constraint, checked each day.",
      "MQTT over TLS on a local broker, so no cloud is needed.",
    ]), { x: 6.6, y: 1.25, w: 2.9, h: 3.6, fontSize: 12.5, paraSpaceAfter: 8 });
  }

  // 8. What is new
  {
    const s = sheet("Existing systems don't guarantee basic supply to each house, so we added that",
      "EU examples: collective self-consumption in France and Austria. MSKVY 2.0: pv-magazine India, Sep 2025.",
      "We looked at what exists. Microgrid controllers optimise cost for one owner. European energy communities share extra solar. MSKVY puts solar on farm feeders but has no storage. None of them gives each house a guaranteed share when supply is short. That guarantee is our addition. The hardware can be existing products.");
    s.addTable([
      [TH("System"), TH("What it does"), TH("Per-house guarantee?")],
      ["EcoStruxure Microgrid", "Cost-based dispatch for a single owner", "No"],
      ["EU energy communities", "Share extra solar among members", "No"],
      ["MSKVY 2.0, Maharashtra", "Solar for farm feeders, no storage", "No"],
      [{ text: "Feeder Flex", options: { bold: true, color: GREEN } }, "Shares the shortage by a fixed rule", { text: "Yes, 95% of basic load", options: { bold: true, color: GREEN } }],
    ], tableOpts({ x: 0.5, y: 1.35, w: 9, colW: [2.8, 3.8, 2.4], rowH: 0.42, fontSize: 12.5 }));
    txt(s, "The hardware can be existing products, like a PowerLogic-type meter and a Conext-type inverter. The new part is the per-house ledger. We did not find any Indian shared-battery scheme like this in our research.", { x: 0.5, y: 3.85, w: 9, h: 0.9, fontSize: 14 });
  }

  // 9. Results across limits
  {
    const s = sheet("The fair rule keeps the poorest house lit at every supply limit we tested",
      "Our simulation, 20 kWh battery, 7 days (sim/cap_sweep.py). Evening demand averages 35 kW.",
      "We repeated the test for different DISCOM limits. With our rule, from 20 kW upwards nobody sees any darkness. With the profit rule, the poorest house still sits in the dark until 30 kW. One trade-off we found: total dark time falls by 70 percent but the number of cuts goes up, from 7 to 21 a week. We want to ask people in the field which they prefer.");
    const labels = ["14 kW", "20 kW", "25 kW", "30 kW", "40 kW", "50 kW"];
    s.addChart(pres.charts.LINE, [
      { name: "No battery", labels, values: [45, 33, 24, 17, 5, 0] },
      { name: "Profit-based", labels, values: [66, 19, 9, 0, 0, 0] },
      { name: "Our rule", labels, values: [10, 0, 0, 0, 0, 0] },
    ], {
      x: 0.45, y: 1.3, w: 5.5, h: 3.7, chartColors: ["9AA1AB", RED, GREEN], lineSize: 2.5, lineDataSymbol: "circle", lineDataSymbolSize: 7,
      catAxisLabelFontSize: 11, catAxisLabelColor: INK, catAxisTitle: "DISCOM evening limit", showCatAxisTitle: true, catAxisTitleFontSize: 11, catAxisTitleColor: GREY,
      valAxisMinVal: 0, valAxisMaxVal: 70, valAxisMajorUnit: 10, valAxisLabelFontSize: 11, valAxisLabelColor: GREY, valAxisLineShow: false,
      valAxisTitle: "Poorest house, min of dark", showValAxisTitle: true, valAxisTitleFontSize: 11, valAxisTitleColor: GREY,
      valGridLine: { color: "E5E7EB", size: 0.5 }, catGridLine: { style: "none" }, showLegend: true, legendPos: "t", legendFontSize: 12, legendFontFace: F,
    });
    txt(s, para([
      "With our rule, no house sees any dark time from 20 kW upwards.",
      "With profit-based dispatch, the poorest house stays in the dark until 30 kW.",
      [{ text: "Trade-off: ", bold: true }, { text: "dark time falls 70%, but cuts go from 7 to 21 a week. We need to ask people which they prefer." }],
    ]), { x: 6.25, y: 1.45, w: 3.25, h: 3.4, fontSize: 14, paraSpaceAfter: 10 });
  }

  // 10. Cost
  {
    const s = sheet("With the PM Surya Ghar subsidy, the poorest house pays about ₹100 a month",
      "sim/economics.py. 10-year loan at 10%. Solar credit ₹5.74/unit, assumes virtual net metering.",
      "One transformer costs about 45 lakh to set up, mostly solar. It is owned by a co-op of the households. We first used a flat fee, but that was unfair to the poor, so the fee is now a small fixed charge plus a per-unit charge. With the central subsidy the poorest house pays about 100 rupees a month. That is still new spending for them, so a 60% grant would be needed to bring it near 10 rupees.");
    txt(s, para([
      [{ text: "Setup: ", bold: true }, { text: "₹45.1 lakh for one transformer (solar, battery, 150 home units)." }],
      [{ text: "Running cost: ", bold: true }, { text: "₹2.6 lakh a year." }],
      [{ text: "Owner: ", bold: true }, { text: "a co-op of the households." }],
      [{ text: "Fee: ", bold: true }, { text: "₹50 fixed + ₹3.97 per unit, so bigger users pay more." }],
    ]), { x: 0.5, y: 1.45, w: 3.8, h: 3.0, fontSize: 14, paraSpaceAfter: 10 });
    s.addTable([
      [TH("Household"), TH("Fee"), TH("Solar credit"), TH("Net / month")],
      ["Poorest, 48 units", "₹241", "₹141", { text: "₹100", options: { bold: true } }],
      ["Low, 78 units", "₹360", "₹229", "₹131"],
      ["Middle, 120 units", "₹527", "₹353", "₹174"],
      ["Upper, 225 units", "₹944", "₹661", "₹282"],
    ], tableOpts({ x: 4.6, y: 1.45, w: 4.9, colW: [1.9, 0.9, 1.1, 1.0], rowH: 0.38, fontSize: 12.5 }));
    txt(s, "₹100 is still new spending for a poor family. With a 60% grant it comes down to about ₹10.", { x: 4.6, y: 3.55, w: 4.9, h: 0.5, fontSize: 12, color: GREY });
    txt(s, [{ text: "For comparison: ", options: { bold: true } }, { text: "homes that already own an inverter and tubular battery spend about ₹270–540 a month on it, for less than 1 kWh of backup (IndiaMART prices, Sep 2026)." }], { x: 4.6, y: 4.1, w: 4.9, h: 0.75, fontSize: 12 });
  }

  // 11. Roadmap
  {
    const s = sheet("Next we will build a working demo and test the model on real meter data", null,
      "The simulation is done. Next is a live demo and a small hardware node with a relay switching a 12 volt lamp. Then we will replace our simulated load profiles with real meter data, from MSEDCL transformer readings or open household datasets, and check that the results still hold. After that, a pilot on one transformer, once the legal questions are answered.");
    const steps = [
      ["Done", "Simulation", "150 homes, 7 days. Tested different DISCOM limits and battery sizes."],
      ["Stage 2", "Working demo", "Live re-planning demo. ESP32 node with a relay on a 12 V lamp. Add forecast errors."],
      ["Data", "Real meter data", "Swap simulated loads for real transformer and household readings, and re-check the results."],
      ["Pilot", "One transformer", "With a co-op, after a legal check on virtual net metering and co-op supply."],
    ];
    s.addShape(pres.shapes.LINE, { x: 0.6, y: 1.65, w: 8.1, h: 0, line: { color: INK, width: 1.25 } });
    steps.forEach(([tag, h, d], i) => {
      const x = 0.5 + i * 2.3;
      s.addShape(pres.shapes.DIAMOND, { x: x + 0.02, y: 1.53, w: 0.24, h: 0.24, fill: { color: i === 0 ? GREEN : WHITE }, line: { color: i === 0 ? GREEN : INK, width: 1.25 } });
      txt(s, tag, { x, y: 1.95, w: 2.1, h: 0.28, fontSize: 11, color: i === 0 ? GREEN : GREY, bold: true });
      txt(s, h, { x, y: 2.25, w: 2.1, h: 0.35, fontSize: 16, bold: true });
      txt(s, d, { x, y: 2.65, w: 2.05, h: 1.2, fontSize: 12.5 });
    });
    txt(s, [{ text: "Still unknown: ", options: { bold: true } }, { text: "the legal rules for a co-op supplying its own members, real load data from the village, and whether pumps can really wait." }], { x: 0.5, y: 4.15, w: 9, h: 0.6, fontSize: 13 });
  }

  // 12. Team introduction + one-line takeaway
  {
    const s = sheet("Team introduction: a solo entry from IIIT Kalyani", null,
      "A little about me. I am Awnikant Ajay, a student at IIIT Kalyani, and this is a solo entry. I got National Rank 31 in the Amazon ML Challenge 2026 and I have done vulnerability research with NASA and Cisco. For this project I did the simulation, the optimiser, the app design and the costing. To sum up Feeder Flex in one line: a simple daily rule makes a shared battery fair, with no extra energy cost. Thank you.");
    txt(s, "Awnikant Ajay", { x: 0.5, y: 1.4, w: 5.5, h: 0.5, fontSize: 26, bold: true });
    txt(s, "Student, IIIT Kalyani  ·  solo entrant", { x: 0.5, y: 1.95, w: 5.5, h: 0.3, fontSize: 13, color: GREY });
    txt(s, [
      { text: "National Rank 31, Amazon ML Challenge 2026", options: { bullet: { indent: 12 }, breakLine: true } },
      { text: "Vulnerability research contributions to NASA and Cisco", options: { bullet: { indent: 12 }, breakLine: true } },
      { text: "In this project: simulation, optimiser, app design and costing", options: { bullet: { indent: 12 } } },
    ], { x: 0.5, y: 2.5, w: 5.5, h: 1.3, fontSize: 15, paraSpaceAfter: 8 });
    txt(s, [{ text: "linkedin.com/in/awnikant", options: { hyperlink: { url: "https://www.linkedin.com/in/awnikant/" }, color: GREEN, underline: true } }], { x: 0.5, y: 3.95, w: 5.5, h: 0.3, fontSize: 13 });
    s.addShape(pres.shapes.RECTANGLE, { x: 6.4, y: 1.4, w: 3.1, h: 2.85, fill: { color: "F4F6F8" }, line: { color: LINE, width: 0.75 } });
    txt(s, [
      { text: "Feeder Flex in one line", options: { bold: true, color: GREEN, fontSize: 12, breakLine: true } },
      { text: "A simple daily rule makes a shared battery fair, with no extra energy cost.", options: { bold: true, fontSize: 14, breakLine: true } },
      { text: " ", options: { fontSize: 6, breakLine: true } },
      { text: "Poorest house: 44 to 8 minutes of dark per evening, same total energy.", options: { fontSize: 12, breakLine: true } },
      { text: " ", options: { fontSize: 6, breakLine: true } },
      { text: "We only claim minutes of light. A large Indian study (Aklin et al., 2017) found small power projects did not change income or study time.", options: { fontSize: 10.5, color: GREY } },
    ], { x: 6.58, y: 1.55, w: 2.75, h: 2.6 });
    txt(s, "References: Prayas eMARC (2018–20); CEEW IRES 2020; MERC DSM Regulations 2024; MERC Case 75 of 2025; IEEE 1366; Aklin, Bayer, Harish & Urpelainen, Science Advances 3, e1602153 (2017); Loksatta, 9 Jun 2026; Mercom India, 20 Aug 2026.", { x: 0.5, y: 4.45, w: 9, h: 0.5, fontSize: 9, color: GREY });
  }

  await pres.writeFile({ fileName: path.join(__dirname, "FeederFlex-Deck.pptx") });
  console.log("wrote deck,", n, "slides");
})();
