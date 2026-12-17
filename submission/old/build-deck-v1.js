// Feeder Flex: 12-slide deck for the Yuva Yodha 2026 application form.
// Every number here is copied from FeederFlex-Idea-Submission.pdf; change both together.
// Build: NODE_PATH=<dir with pptxgenjs> node build-deck.js  -> FeederFlex-Deck.pptx
const pptxgen = require("pptxgenjs");
const path = require("path");
const FIG = (f) => path.join(__dirname, "fig", f);

const INK = "1B1F24", GREY = "6B7280", RULE = "D3D7DD", TINT = "F3F6F4",
      GREEN = "1F7A4D", GREEN_LT = "EEF7F1", RED = "B42318", RED_LT = "FDF2F0",
      AMBER = "B7791F", DARK = "10241A", WHITE = "FFFFFF";
const F = "Arial";

const pres = new pptxgen();
pres.layout = "LAYOUT_16x9"; // 10 x 5.625 in
pres.title = "Feeder Flex";

let n = 0;
function base(title, kicker) {
  const s = pres.addSlide();
  s.background = { color: WHITE };
  n += 1;
  if (kicker) s.addText(kicker.toUpperCase(), { x: 0.5, y: 0.3, w: 7, h: 0.25, fontFace: F, fontSize: 9, bold: true, color: GREEN, charSpacing: 1.5, margin: 0 });
  s.addText(title, { x: 0.5, y: 0.52, w: 9, h: 0.6, fontFace: F, fontSize: 22, bold: true, color: INK, margin: 0, valign: "top" });
  s.addText(`Feeder Flex · Challenge 03`, { x: 0.5, y: 5.25, w: 5, h: 0.2, fontFace: F, fontSize: 8, color: GREY, margin: 0 });
  s.addText(String(n), { x: 9.0, y: 5.25, w: 0.5, h: 0.2, fontFace: F, fontSize: 8, color: GREY, align: "right", margin: 0 });
  return s;
}
const txt = (s, t, o) => s.addText(t, Object.assign({ fontFace: F, fontSize: 12, color: INK, margin: 0, valign: "top" }, o));
const box = (s, x, y, w, h, fill, line) => s.addShape(pres.shapes.RECTANGLE, { x, y, w, h, fill: { color: fill }, line: { color: line || fill, width: 0.75 } });
function stat(s, x, y, w, big, label, color, size) {
  txt(s, big, { x, y, w, h: 0.55, fontSize: size || 30, bold: true, color: color || INK });
  txt(s, label, { x, y: y + 0.58, w, h: 0.6, fontSize: 10.5, color: GREY });
}
const bullets = (items, bul = true) => items.flatMap((t, i) => {
  const parts = Array.isArray(t) ? t : [t];
  return parts.map((p, j) => ({ text: typeof p === "string" ? p : p.text, options: Object.assign(
    { bold: typeof p !== "string" && !!p.bold },
    j === 0 && bul ? { bullet: { indent: 12 } } : {},
    j === parts.length - 1 && i < items.length - 1 ? { breakLine: true } : {}) }));
});

// 1. Title -----------------------------------------------------------------
{
  const s = pres.addSlide(); n += 1;
  s.background = { color: DARK };
  txt(s, "YUVA YODHA ENERGY TECH HACKATHON 2026 · CHALLENGE 03 · GRID RELIABILITY", { x: 0.6, y: 0.55, w: 8.8, h: 0.3, fontSize: 9, bold: true, color: "8FC9A8", charSpacing: 1.5 });
  txt(s, "Feeder Flex", { x: 0.6, y: 1.35, w: 8.8, h: 0.9, fontSize: 48, bold: true, color: WHITE });
  txt(s, "The rule that decides who gets the light: fair dispatch of a shared neighbourhood battery under a DISCOM feeder limit", { x: 0.6, y: 2.3, w: 7.6, h: 0.9, fontSize: 18, color: "DCE7E0" });
  txt(s, "One distribution transformer · ~150 households · 11 kV MSEDCL feeder · Pune district, Maharashtra", { x: 0.6, y: 3.45, w: 8.8, h: 0.3, fontSize: 11, color: "A9BDB1" });
  txt(s, "Team HashForge  ·  Awnikant Ajay", { x: 0.6, y: 4.6, w: 8.8, h: 0.3, fontSize: 11, color: WHITE });
}

// 2. Problem ---------------------------------------------------------------
{
  const s = base("After sunset, the grid rations by a rule nobody can see", "Problem statement");
  txt(s, bullets([
    "As renewable share rises, the hours after sunset become the scarce hours: solar is zero and the household peak arrives at 21:00.",
    "The DISCOM must hold feeder load within what the upstream network and its power purchase can supply. That is the intermittency window.",
    "MSEDCL already rations by load type when supply is short: after the June 2026 Nashik storm, domestic feeders were restored first and agricultural pump feeders last.",
    [{ text: "That prioritisation is real, but it is ad hoc, done by phone, over days, with no rule anyone can inspect.", bold: true }],
  ]), { x: 0.5, y: 1.35, w: 5.3, h: 3.6, fontSize: 13, paraSpaceAfter: 9 });
  box(s, 6.2, 1.35, 3.3, 3.55, TINT);
  stat(s, 6.45, 1.55, 2.9, "21:00", "evening peak, when solar is zero (Prayas eMARC metered data)");
  stat(s, 6.45, 2.65, 2.9, "~70%", "of feeders have no smart meter, and India has no third-party smart-meter data API");
  stat(s, 6.45, 3.75, 2.9, "44 min", "of dark per evening, every household, under a 60% evening import cut (our simulation baseline)", RED);
}

// 3. The arithmetic ---------------------------------------------------------
{
  const s = base("The obvious rule takes light from the poorest home", "Why it matters");
  const labels = ["No battery", "Shared battery, naive greedy", "Shared battery, revenue-weighted", "Shared battery + fairness ledger"];
  s.addChart(pres.charts.BAR, [
    { name: "Poorest household (T1)", labels, values: [44, 31, 66, 8] },
    { name: "Richest household (T4)", labels, values: [44, 2, 0, 8] },
  ], {
    x: 0.4, y: 1.25, w: 6.1, h: 3.85, barDir: "col", barGapWidthPct: 60,
    chartColors: [INK, "B9C0C9"], showValue: true, dataLabelPosition: "outEnd", dataLabelFontSize: 11, dataLabelFontFace: F, dataLabelColor: INK,
    catAxisLabelFontSize: 9, catAxisLabelFontFace: F, catAxisLabelColor: INK, catAxisLineShow: true, catAxisLineColor: RULE,
    valAxisMinVal: 0, valAxisMaxVal: 80, valAxisMajorUnit: 20, valAxisLabelFontSize: 9, valAxisLabelColor: GREY, valAxisLineShow: false,
    valAxisTitle: "Minutes of dark per evening, 18:00–23:00", showValAxisTitle: true, valAxisTitleFontSize: 9, valAxisTitleColor: GREY,
    valGridLine: { color: "E5E7EB", size: 0.5 }, catGridLine: { style: "none" },
    showLegend: true, legendPos: "t", legendFontSize: 10, legendFontFace: F,
  });
  box(s, 6.8, 1.35, 2.7, 1.55, RED_LT);
  txt(s, [{ text: "Revenue-weighted: ", options: { bold: true, color: RED } }, { text: "the poorest home sits in the dark 66 min, worse than owning no battery at all. The richest: zero." }], { x: 6.95, y: 1.47, w: 2.4, h: 1.35, fontSize: 11 });
  box(s, 6.8, 3.05, 2.7, 1.2, GREEN_LT);
  txt(s, [{ text: "Fairness ledger: ", options: { bold: true, color: GREEN } }, { text: "8 min for both. 36 minutes returned to the poorest home." }], { x: 6.95, y: 3.17, w: 2.4, h: 1.0, fontSize: 11 });
  txt(s, "Energy not served is 614 kWh/week under every battery rule. The rule redistributes; it does not cost a kilowatt-hour.", { x: 6.8, y: 4.35, w: 2.7, h: 0.75, fontSize: 9.5, color: GREY });
}

// 4. Solution ---------------------------------------------------------------
{
  const s = base("Feeder Flex: one rule above the optimiser", "Proposed solution");
  box(s, 0.5, 1.3, 9, 1.0, GREEN_LT, GREEN);
  txt(s, [{ text: "The rule.  ", options: { bold: true, color: GREEN } }, { text: "Every household is guaranteed 95% of its critical load (lights, fan, phone, fridge) every day, financed from other members' flexible load (pump, geyser, AC)." }], { x: 0.7, y: 1.42, w: 8.6, h: 0.8, fontSize: 14, valign: "middle" });
  const steps = [
    ["1", "Forecast", "24 h solar and demand: pvlib clear-sky plus smart persistence"],
    ["2", "Honour the limit", "Feeder import held at or under the DISCOM's evening cap"],
    ["3", "Dispatch", "One shared 20 kWh / 10 kW LFP pack at the transformer"],
    ["4", "Shed by priority", "Flexible circuits wait; critical circuits are never switched"],
  ];
  steps.forEach(([k, h, d], i) => {
    const x = 0.5 + i * 2.3;
    s.addShape(pres.shapes.OVAL, { x, y: 2.65, w: 0.42, h: 0.42, fill: { color: INK } });
    txt(s, k, { x, y: 2.65, w: 0.42, h: 0.42, fontSize: 13, bold: true, color: WHITE, align: "center", valign: "middle" });
    txt(s, h, { x, y: 3.2, w: 2.05, h: 0.3, fontSize: 13, bold: true });
    txt(s, d, { x, y: 3.52, w: 2.05, h: 0.85, fontSize: 10.5, color: GREY });
  });
  txt(s, "Every 15 minutes, re-solved every 6 h on a Raspberry Pi at the distribution transformer. Each home has a passbook in kWh, the fairness ledger, that it can read in Marathi.", { x: 0.5, y: 4.5, w: 9, h: 0.55, fontSize: 11.5 });
}

// 5. Alignment ---------------------------------------------------------------
{
  const s = base("What Challenge 03 asks, and what Feeder Flex delivers", "Alignment to the challenge");
  const hdr = { bold: true, color: WHITE, fill: { color: INK }, fontSize: 10.5 };
  const rows = [
    [{ text: "Brief asks for", options: hdr }, { text: "Feeder Flex delivers", options: hdr }, { text: "Evidence", options: hdr }],
    ["Managing renewable intermittency", "Evening gap forecast 24 h ahead; battery charged from 60 kWp solar by day", "12 h lookahead matches perfect foresight"],
    ["Grid reliability, measurable", "Minutes of dark per evening and IEEE 1366 SAIDI / SAIFI, per income tier", "Poorest home: 44 → 8 min/evening"],
    ["Peak and demand management", "DISCOM evening import limit honoured as a hard constraint; flexible load shifted", "8 min dark at a 60% cut; 0 at 43%"],
    ["Reduced technical loss", "Storage at the weak tail; loss ledger exportable for DSM filing", "IEEE 33-bus scale study: −19.1% loss"],
    ["Indian distribution conditions", "CT-clamp-first (no smart-meter API), edge-only, Marathi-first, single-phase aware", "0.34 s solve on a Raspberry Pi"],
  ];
  s.addTable(rows, { x: 0.5, y: 1.3, w: 9, colW: [2.4, 4.1, 2.5], fontFace: F, fontSize: 10.5, color: INK, border: { type: "solid", pt: 0.5, color: RULE }, rowH: 0.56, valign: "middle", margin: [3, 6, 3, 6] });
}

// 6. User journey ------------------------------------------------------------
{
  const s = base("Three users, three screens, one question each", "Key features and user journey");
  s.addImage({ path: FIG("fig4_wireframes.png"), x: 0.5, y: 1.25, w: 6.2, h: 3.1 });
  const people = [
    ["Resident", "What is guaranteed tonight, what waits, and why. Own kWh passbook, monthly bill net of solar credit, a dispute button."],
    ["Co-op operator", "One daily floor-audit screen; visits any house flagged 'floor not met'. Settles monthly at the panchayat meeting."],
    ["DISCOM", "Feeder stress forecast against the cap, recommended DR actions, and a technical-loss ledger it can file."],
  ];
  people.forEach(([h, d], i) => {
    txt(s, h, { x: 7.0, y: 1.3 + i * 1.22, w: 2.5, h: 0.28, fontSize: 12.5, bold: true, color: GREEN });
    txt(s, d, { x: 7.0, y: 1.6 + i * 1.22, w: 2.5, h: 0.9, fontSize: 10 });
  });
  txt(s, "Wireframes, illustrative values. The resident view is Marathi first.", { x: 0.5, y: 4.45, w: 6.2, h: 0.3, fontSize: 9, color: GREY });
}

// 7. Technical approach ------------------------------------------------------
{
  const s = base("Technical approach: sense, decide, show", "Technical approach");
  s.addImage({ path: FIG("fig3_architecture.png"), x: 0.5, y: 1.2, w: 5.55, h: 3.7 });
  const pts = [
    [{ text: "Dispatch LP. ", bold: true }, "Minimises value of lost load plus grid cost. VoLL is attached to load type, never to income."],
    [{ text: "Pure LP, exactly optimal. ", bold: true }, "Binary MILP timed out past 600 s; 12 load archetypes with continuous curtailment solve in 0.34 s."],
    [{ text: "Ledger as a hard constraint. ", bold: true }, "Enforced per calendar day, so the optimiser cannot black out one tier and repay later."],
    [{ text: "Fails to lights-on. ", bold: true }, "Relays sit on the flexible circuit only; MQTT over TLS on a broker local to the DT."],
  ];
  txt(s, bullets(pts, false), { x: 6.3, y: 1.25, w: 3.2, h: 3.7, fontSize: 10.5, paraSpaceAfter: 8 });
  txt(s, "Built with Python, PuLP + HiGHS, RAMP, pvlib, pandapower. Reproducible: every number comes from a script.", { x: 0.5, y: 4.95, w: 9, h: 0.25, fontSize: 9, color: GREY });
}

// 8. Innovation --------------------------------------------------------------
{
  const s = base("The contribution is the constraint, not the optimiser", "Innovation");
  const cards = [
    ["EcoStruxure Microgrid", "Economic dispatch for a single owner.", "One owner, one objective"],
    ["EU collective self-consumption", "Allocation keys share community generation.", "Allocates surplus, not scarcity"],
    ["Maharashtra MSKVY 2.0", "Solarises agricultural feeders at 7,000 MW.", "No storage, 21:00 gap untouched"],
  ];
  cards.forEach(([h, d, gap], i) => {
    const y = 1.3 + i * 1.12;
    box(s, 0.5, y, 4.6, 0.98, TINT);
    txt(s, h, { x: 0.68, y: y + 0.12, w: 4.3, h: 0.28, fontSize: 12, bold: true });
    txt(s, d, { x: 0.68, y: y + 0.42, w: 2.6, h: 0.5, fontSize: 10, color: GREY });
    txt(s, gap, { x: 3.3, y: y + 0.42, w: 1.7, h: 0.5, fontSize: 10, color: RED, bold: true });
  });
  box(s, 5.4, 1.3, 4.1, 3.22, GREEN_LT, GREEN);
  txt(s, "Feeder Flex", { x: 5.6, y: 1.45, w: 3.7, h: 0.35, fontSize: 16, bold: true, color: GREEN });
  txt(s, bullets([
    "A per-household entitlement written as a constraint the optimiser must honour.",
    "Scarcity shared by rule, not by tariff slab or phone call.",
    "Runs on existing products: PowerLogic-class metering, Conext-class PCS, EcoStruxure-class supervision. The ledger is the layer none of them carries.",
  ]), { x: 5.6, y: 1.9, w: 3.75, h: 2.5, fontSize: 11, paraSpaceAfter: 8 });
  txt(s, "No Indian shared-battery entitlement scheme was identified in our research.", { x: 0.5, y: 4.7, w: 9, h: 0.3, fontSize: 10, color: GREY, italic: true });
}

// 9. Impact ------------------------------------------------------------------
{
  const s = base("The result holds at every scarcity level we tested", "Expected impact");
  const labels = ["14 kW", "20 kW", "25 kW", "30 kW", "40 kW", "50 kW"];
  s.addChart(pres.charts.LINE, [
    { name: "No battery", labels, values: [45, 33, 24, 17, 5, 0] },
    { name: "Revenue-weighted", labels, values: [66, 19, 9, 0, 0, 0] },
    { name: "Fairness ledger", labels, values: [10, 0, 0, 0, 0, 0] },
  ], {
    x: 0.4, y: 1.2, w: 5.6, h: 3.85, chartColors: ["9AA1AB", RED, GREEN], lineSize: 2.5, lineDataSymbol: "circle", lineDataSymbolSize: 7,
    catAxisLabelFontSize: 9, catAxisLabelColor: INK, catAxisTitle: "DISCOM evening import limit (evening mean 35 kW)", showCatAxisTitle: true, catAxisTitleFontSize: 9, catAxisTitleColor: GREY,
    valAxisMinVal: 0, valAxisMaxVal: 70, valAxisMajorUnit: 10, valAxisLabelFontSize: 9, valAxisLabelColor: GREY, valAxisLineShow: false,
    valAxisTitle: "Poorest home, minutes of dark", showValAxisTitle: true, valAxisTitleFontSize: 9, valAxisTitleColor: GREY,
    valGridLine: { color: "E5E7EB", size: 0.5 }, catGridLine: { style: "none" }, showLegend: true, legendPos: "t", legendFontSize: 10, legendFontFace: F,
  });
  stat(s, 6.4, 1.3, 3.1, "44 → 8 min", "dark per evening for the poorest home, at the severest limit", GREEN);
  stat(s, 6.4, 2.45, 3.1, "−16%", "energy not served (735 → 614 kWh/week) from one 20 kWh pack");
  stat(s, 6.4, 3.6, 3.1, "0 min", "dark for every home through a 43% evening cut (20 kW limit)");
  txt(s, "Trade-off we report: for the poorest tier, cuts go from 7 to 21 a week while dark time falls 70%.", { x: 6.4, y: 4.65, w: 3.1, h: 0.5, fontSize: 9, color: GREY });
}

// 10. Economics --------------------------------------------------------------
{
  const s = base("A member cooperative, priced so the poorest pay least", "Business model and beneficiaries");
  stat(s, 0.5, 1.3, 2.1, "₹45.1 L", "capex for one DT: 60 kWp solar, 20 kWh pack, 150 controllers");
  stat(s, 0.5, 2.5, 2.1, "₹2.6 L/yr", "opex, including a local operator and battery reserve");
  stat(s, 0.5, 3.7, 2.1, "₹50 + ₹3.97/unit", "monthly fee: fixed charge plus per unit, slab-like rather than flat", null, 19);
  const hdr = { bold: true, color: WHITE, fill: { color: INK }, fontSize: 10 };
  s.addTable([
    [{ text: "Financing (10-yr loan, 10%)", options: hdr }, { text: "Net per household / month", options: hdr }],
    ["No grant", "₹248"],
    ["PM Surya Ghar CFA only", "₹153"],
    ["60% grant (CFA + CSR or DISCOM DSM)", "₹10"],
  ], { x: 3.0, y: 1.3, w: 6.5, colW: [4.2, 2.3], fontFace: F, fontSize: 10.5, color: INK, border: { type: "solid", pt: 0.5, color: RULE }, rowH: 0.36, valign: "middle", margin: [3, 6, 3, 6] });
  s.addTable([
    [{ text: "CFA case, by tier", options: hdr }, { text: "Fee", options: hdr }, { text: "Solar credit", options: hdr }, { text: "Net", options: hdr }],
    ["T1 poorest, 48 units", "₹241", "₹141", { text: "₹100", options: { bold: true } }],
    ["T2 low, 78 units", "₹360", "₹229", "₹131"],
    ["T3 middle, 120 units", "₹527", "₹353", "₹174"],
    ["T4 upper, 225 units", "₹944", "₹661", "₹282"],
  ], { x: 3.0, y: 2.9, w: 6.5, colW: [2.9, 1.2, 1.2, 1.2], fontFace: F, fontSize: 10.5, color: INK, border: { type: "solid", pt: 0.5, color: RULE }, rowH: 0.34, valign: "middle", margin: [3, 6, 3, 6] });
  txt(s, "Honest gap: ₹100/month is new spend for the poorest home. It closes under the 60% grant case or MERC's utility-led PM Surya Ghar model for sub-100-unit homes.", { x: 3.0, y: 4.75, w: 6.5, h: 0.45, fontSize: 9.5, color: GREY });
}

// 11. Roadmap ----------------------------------------------------------------
{
  const s = base("Implementation roadmap", "From simulation to one live transformer");
  const phases = [
    ["Done", "Simulation prototype", ["7-day, 150-home LP with ledger", "Import-limit and battery sweeps", "Five errors found and fixed"], GREEN],
    ["Stage 2", "Live demo and bench node", ["Drag a cloud, dispatch re-solves in < 1 s", "ESP32 + PZEM + relay on a 12 V lamp", "Forecast-error and LV-feeder runs"], INK],
    ["Field", "Velhe (Rajgad) visit", ["15-question interview, ethics drafted", "Real bills, DT rating plate", "Long vs short cut preference"], INK],
    ["Pilot", "One DT with a co-op", ["MERC VNM and licensing opinion", "PM Surya Ghar utility-led channel", "Then DT by DT across the feeder"], INK],
  ];
  s.addShape(pres.shapes.LINE, { x: 0.71, y: 1.62, w: 6.9, h: 0, line: { color: RULE, width: 1.5 } });
  phases.forEach(([tag, h, items, c], i) => {
    const x = 0.5 + i * 2.3;
    s.addShape(pres.shapes.OVAL, { x: x + 0.07, y: 1.48, w: 0.28, h: 0.28, fill: { color: c }, line: { color: WHITE, width: 2 } });
    txt(s, tag.toUpperCase(), { x, y: 1.9, w: 2.1, h: 0.25, fontSize: 9, bold: true, color: c, charSpacing: 1 });
    txt(s, h, { x, y: 2.15, w: 2.1, h: 0.55, fontSize: 13, bold: true });
    txt(s, bullets(items), { x, y: 2.75, w: 2.05, h: 1.4, fontSize: 10, color: GREY, paraSpaceAfter: 5 });
  });
  box(s, 0.5, 4.3, 9, 0.75, TINT);
  txt(s, [{ text: "What we do not know yet: ", options: { bold: true } }, { text: "legal cover for co-op retail and VNM with storage; real load profiles; whether pumps are truly flexible. We claim minutes of light and who gets them, nothing more." }], { x: 0.7, y: 4.38, w: 8.6, h: 0.6, fontSize: 10.5, valign: "middle" });
}

// 12. Team -------------------------------------------------------------------
{
  const s = base("Team HashForge: a solo entry", "Team introduction");
  box(s, 0.5, 1.35, 3.6, 3.55, TINT);
  s.addShape(pres.shapes.OVAL, { x: 1.65, y: 1.65, w: 1.3, h: 1.3, fill: { color: DARK } });
  txt(s, "AA", { x: 1.65, y: 1.65, w: 1.3, h: 1.3, fontSize: 30, bold: true, color: WHITE, align: "center", valign: "middle" });
  txt(s, "Awnikant Ajay", { x: 0.6, y: 3.2, w: 3.4, h: 0.4, fontSize: 18, bold: true, align: "center" });
  txt(s, "Sole member, Team HashForge", { x: 0.6, y: 3.62, w: 3.4, h: 0.3, fontSize: 11, color: GREY, align: "center" });
  const owns = [
    ["Simulation", "150-home, 7-day model: RAMP load profiles, pvlib solar, battery dynamics"],
    ["Dispatch engine", "LP in PuLP + HiGHS, rolling 24 h / 6 h controller, benchmarks"],
    ["Fairness ledger", "Per-day critical-load floor; ablation across five dispatch rules"],
    ["Grid study", "pandapower IEEE 33-bus voltage and technical-loss analysis"],
    ["Product and economics", "Architecture, wireframes, co-op ownership model, tariff-linked pricing"],
  ];
  owns.forEach(([h, d], i) => {
    const y = 1.38 + i * 0.7;
    txt(s, h, { x: 4.5, y, w: 5, h: 0.27, fontSize: 12.5, bold: true });
    txt(s, d, { x: 4.5, y: y + 0.28, w: 5, h: 0.35, fontSize: 10.5, color: GREY });
  });
}

pres.writeFile({ fileName: path.join(__dirname, "FeederFlex-Deck.pptx") }).then((f) => console.log("wrote", f));
