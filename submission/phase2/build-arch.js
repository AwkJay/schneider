// Builds architecture.svg, .png (2x) and .pdf for the Phase 2 form.
// Run: NODE_PATH=<dir with sharp + playwright> node build-arch.js
const fs = require("fs");
const path = require("path");
const sharp = require("sharp");
const { chromium } = require("playwright");

const INK = "#1E2B3C", GREY = "#5F6B7A", LINE = "#9AA3AF", GREEN = "#1F7A4D", RED = "#B42318", AMBER = "#B7791F";
const W = 1600, H = 900;
let s = "";
const esc = (t) => t.replace(/&/g, "&amp;").replace(/</g, "&lt;");
const T = (x, y, t, o = {}) => `<text x="${x}" y="${y}" font-size="${o.size || 14}" fill="${o.fill || INK}" text-anchor="${o.anchor || "start"}" font-weight="${o.bold ? 700 : 400}"${o.italic ? ' font-style="italic"' : ""}>${esc(t)}</text>`;
const STY = {
  built: { c: GREEN, label: "BUILT", dash: "" },
  sim: { c: AMBER, label: "SIMULATED", dash: "" },
  plan: { c: GREY, label: "PLANNED", dash: "6 4" },
};
function box(x, y, w, h, title, lines, st, o = {}) {
  const d = STY[st];
  let r = `<rect x="${x}" y="${y}" width="${w}" height="${h}" fill="#FFFFFF" stroke="${o.stroke || d.c}" stroke-width="2" ${d.dash ? `stroke-dasharray="${d.dash}"` : ""}/>`;
  r += T(x + 12, y + 24, title, { bold: true, size: 15.5 });
  lines.forEach((l, i) => (r += T(x + 12, y + 46 + i * 18, l, { size: 13, fill: o.lineFill || GREY })));
  if (st && !o.noTag) {
    const tw = d.label.length * 7.4 + 14;
    r += `<rect x="${x + w - tw - 8}" y="${y + 8}" width="${tw}" height="19" fill="${st === "plan" ? "#FFFFFF" : d.c}" stroke="${d.c}" stroke-width="1.2" ${d.dash ? 'stroke-dasharray="3 2"' : ""}/>`;
    r += T(x + w - tw / 2 - 8, y + 22, d.label, { size: 10.5, bold: true, anchor: "middle", fill: st === "plan" ? GREY : "#FFFFFF" });
  }
  return r;
}
const arrow = (pts, color = INK, dash = "") => {
  const p = pts.map((q) => q.join(",")).join(" ");
  const [x2, y2] = pts[pts.length - 1], [x1, y1] = pts[pts.length - 2];
  const a = Math.atan2(y2 - y1, x2 - x1), L = 10;
  const h = `${x2},${y2} ${x2 - L * Math.cos(a - 0.4)},${y2 - L * Math.sin(a - 0.4)} ${x2 - L * Math.cos(a + 0.4)},${y2 - L * Math.sin(a + 0.4)}`;
  return `<polyline points="${p}" fill="none" stroke="${color}" stroke-width="2" ${dash ? `stroke-dasharray="${dash}"` : ""}/><polygon points="${h}" fill="${color}"/>`;
};

// ---- drawing sheet frame ----
s += `<rect x="12" y="12" width="${W - 24}" height="${H - 24}" fill="none" stroke="${LINE}" stroke-width="1.6"/>`;
s += `<rect x="26" y="26" width="${W - 52}" height="${H - 52}" fill="none" stroke="${LINE}" stroke-width="0.8"/>`;
for (let k = 0; k <= 8; k++) {
  const x = 26 + (k * (W - 52)) / 8;
  s += `<line x1="${x}" y1="12" x2="${x}" y2="26" stroke="${LINE}" stroke-width="0.8"/><line x1="${x}" y1="${H - 26}" x2="${x}" y2="${H - 12}" stroke="${LINE}" stroke-width="0.8"/>`;
  if (k < 8) s += T(x + (W - 52) / 16, 22, String(k + 1), { size: 9, fill: LINE, anchor: "middle" }) + T(x + (W - 52) / 16, H - 16, String(k + 1), { size: 9, fill: LINE, anchor: "middle" });
}
// title
s += T(50, 66, "Feeder Flex prototype: architecture and data flow", { size: 26, bold: true });
s += T(50, 90, "One distribution transformer, 150 homes. Colour of the outline shows what exists today.", { size: 14, fill: GREY });

// ---- column headers ----
s += T(50, 128, "1  AT THE TRANSFORMER (field)", { size: 12.5, bold: true, fill: GREY });
s += T(560, 128, "2  EDGE CONTROLLER (Raspberry Pi class)", { size: 12.5, bold: true, fill: GREY });
s += T(1150, 128, "3  PEOPLE AND DISCOM", { size: 12.5, bold: true, fill: GREY });

// ---- column 1: single-line drawing ----
s += T(50, 158, "11 kV feeder (MSEDCL)", { size: 13, fill: GREY });
s += `<line x1="50" y1="166" x2="470" y2="166" stroke="${INK}" stroke-width="3"/>`;
s += `<line x1="120" y1="166" x2="120" y2="186" stroke="${INK}" stroke-width="2"/>`;
s += `<circle cx="120" cy="200" r="14" fill="none" stroke="${INK}" stroke-width="2"/><circle cx="120" cy="220" r="14" fill="none" stroke="${INK}" stroke-width="2"/>`;
s += T(142, 205, "Distribution", { size: 12.5, fill: GREY }) + T(142, 220, "transformer", { size: 12.5, fill: GREY });
s += `<line x1="120" y1="234" x2="120" y2="272" stroke="${INK}" stroke-width="2"/>`;
s += `<line x1="50" y1="272" x2="470" y2="272" stroke="${INK}" stroke-width="3.6"/>` + T(130, 292, "415 V LV bus", { size: 12.5, fill: GREY });
// CT clamps on the transformer secondary
s += `<circle cx="120" cy="252" r="7" fill="#FFFFFF" stroke="${AMBER}" stroke-width="2.4"/>`;
s += box(268, 172, 202, 90, "Meters / CT clamps", ["Feeder head + house groups.", "Data simulated; CT hardware", "is the planned bench kit."], "sim", { noTag: true });
s += `<line x1="127" y1="252" x2="268" y2="226" stroke="${AMBER}" stroke-width="1.6" stroke-dasharray="4 3"/>`;
// sources hanging off the bus
const drop = (x, y1, y2) => `<line x1="${x}" y1="272" x2="${x}" y2="${y1}" stroke="${INK}" stroke-width="2"/>`;
s += drop(110, 306) + box(50, 306, 120, 130, "Rooftop solar", ["60 kWp", "Real PVGIS", "Nashik 2020 data", "or simulated"], "sim", { noTag: true });
s += drop(250, 306) + box(185, 306, 130, 130, "Shared battery", ["20 kWh / 10 kW", "LFP + hybrid", "inverter", "(sim model)"], "sim", { noTag: true });
s += drop(400, 306);
s += `<rect x="330" y="306" width="140" height="250" fill="#FFFFFF" stroke="${AMBER}" stroke-width="2"/>` + T(342, 330, "150 homes", { bold: true, size: 15.5 }) + T(342, 348, "4 tiers, simulated", { size: 13, fill: GREY });
s += `<rect x="342" y="362" width="116" height="62" fill="#F0F7F3" stroke="${GREEN}" stroke-width="1.6"/>` + T(350, 382, "Basic circuit", { bold: true, size: 13.5, fill: GREEN }) + T(350, 399, "lights, fan, phone,", { size: 12, fill: GREY }) + T(350, 413, "fridge. Never cut.", { size: 12, fill: GREY });
s += `<rect x="342" y="440" width="116" height="96" fill="#FFFFFF" stroke="${INK}" stroke-width="1.6"/>` + T(350, 460, "Flexible loads", { bold: true, size: 13.5 }) + T(350, 477, "pump, geyser, AC", { size: 12, fill: GREY }) + T(350, 494, "behind a relay", { size: 12, fill: GREY });
s += `<circle cx="354" cy="520" r="3" fill="${INK}"/><line x1="354" y1="520" x2="376" y2="508" stroke="${INK}" stroke-width="2"/><circle cx="388" cy="520" r="3" fill="${INK}"/>` + T(398, 524, "relay", { size: 12, fill: GREY });
// legend of status below column 1
s += T(50, 660, "Field hardware is not built. The prototype runs the", { size: 12.5, fill: GREY }) + T(50, 677, "same controller against simulated homes and meters.", { size: 12.5, fill: GREY });

// ---- column 2: edge controller ----
s += `<rect x="550" y="140" width="540" height="590" fill="#FAFBFC" stroke="${GREEN}" stroke-width="2.4"/>`;
s += T(566, 164, "Edge controller, Python (runs on a laptop today, Pi test planned)", { bold: true, size: 14.5 });
s += box(570, 180, 500, 92, "1  Meter source", ["Reads kW of the feeder and of 12 house groups every 15 min.", "SimulatedMeters: built. CsvReplayMeters: stub.", "CT / Modbus reader on the Pi: planned."], "built");
s += arrow([[820, 272], [820, 296]], INK);
s += box(570, 296, 500, 74, "2  Forecaster", ["Demand and solar for the next 24 h, re-done every 6 h.", "Prototype uses the true values (perfect forecast)."], "sim");
s += arrow([[820, 370], [820, 394]], INK);
s += box(570, 394, 500, 190, "3  LP / rolling MPC optimiser", ["HiGHS solver, 24 h horizon, 15-min steps, re-plan every 6 h.", "Solve time 40 to 62 ms per step on a laptop. Pi not tested.", "Keeps feeder import under the DISCOM evening limit."], "built");
s += `<rect x="586" y="484" width="468" height="84" fill="#F0F7F3" stroke="${GREEN}" stroke-width="2"/>` + T(598, 506, "Fair-rule constraint", { bold: true, fill: GREEN, size: 14.5 }) + T(598, 525, "Every house keeps at least 95% of its basic load, every day.", { size: 13, fill: INK }) + T(598, 543, "Checked per house group. Flexible loads wait first.", { size: 13, fill: GREY }) + T(598, 561, "Daily check of the 95% for each house.", { size: 13, fill: GREY });
s += arrow([[820, 584], [820, 606]], INK);
s += box(570, 606, 500, 52, "4  Commands", [], "sim", { noTag: false });
s += T(582, 646, "Battery set-point and relay on/off, flexible circuits only.", { size: 13, fill: GREY });
s += `<rect x="570" y="670" width="500" height="48" fill="#FFFFFF" stroke="${RED}" stroke-width="2"/>` + T(582, 690, "Fail-safe", { bold: true, fill: RED, size: 14.5 }) + T(582, 708, "Basic circuit is never switched. If the controller stops, lights stay on.", { size: 13, fill: GREY });
s += `<rect x="1004" y="678" width="58" height="19" fill="${GREEN}" stroke="${GREEN}"/>` + T(1033, 692, "BUILT", { size: 10.5, bold: true, anchor: "middle", fill: "#FFFFFF" });

// ---- column 3 ----
s += box(1150, 140, 390, 104, "DISCOM (MSEDCL)", ["Sends: evening limit, 18:00 to 23:00 (kW).", "Gets: load shifted, ENS, DR actions.", "Limit is a set value now. Live link planned."], "plan");
s += `<rect x="1150" y="300" width="390" height="350" fill="#FAFBFC" stroke="${GREEN}" stroke-width="2.4"/>`;
s += T(1166, 324, "FastAPI backend + React web app", { bold: true, size: 14.5 });
s += box(1166, 338, 358, 74, "DISCOM view", ["Import against the limit, ENS, DR actions."], "built");
s += box(1166, 424, 358, 74, "Co-op operator dashboard", ["Minutes dark per tier, fairness gap, fault."], "built");
s += box(1166, 510, 358, 124, "Household app, Marathi and English", ["Basic supply today (95% target), battery", "share, bill estimate, notices.", "Marathi text needs a native-speaker review."], "built");

// ---- arrows ----
// CT meters -> meter source
s += arrow([[470, 216], [510, 216], [510, 221], [570, 221]], AMBER);
s += T(476, 206, "15 min", { size: 12, fill: AMBER, bold: true });
// commands -> relays and battery (below column 1 boxes)
s += `<polyline points="570,632 520,632 520,586 250,586 250,436" fill="none" stroke="${INK}" stroke-width="2"/>`;
s += `<polyline points="400,586 400,556" fill="none" stroke="${INK}" stroke-width="2"/>`;
s += arrow([[250, 442], [250, 436]], INK);
s += arrow([[400, 562], [400, 556]], INK);
s += T(262, 606, "every 15 min: battery and relay commands", { size: 12, fill: INK, bold: true });
// limit in (red) from DISCOM to optimiser
s += arrow([[1150, 200], [1110, 200], [1110, 430], [1070, 430]], RED, "");
s += T(1118, 262, "limit in", { size: 12.5, bold: true, fill: RED });
// state out to web app
s += arrow([[1070, 632], [1110, 632], [1110, 560], [1150, 560]], GREEN);
s += T(1150, 676, "state and logs, every 15 min", { size: 12, fill: GREEN, bold: true });
s += 
// reports out DISCOM view -> DISCOM
s += `<polyline points="1540,375 1560,375 1560,192 1540,192" fill="none" stroke="${GREEN}" stroke-width="2" stroke-dasharray="6 4"/>`;
s += arrow([[1546, 192], [1540, 192]], GREEN);

// remove the clipped label if outside the frame
// timing notes
s += T(560, 752, "Data flow: meters report every 15 min. Every 6 h the controller re-forecasts the next 24 h and re-solves the LP.", { size: 13, fill: INK });
s += T(560, 770, "Each 15-min step then applies the first slice of the plan. The 95% rule is checked once a day.", { size: 13, fill: INK });

// ---- legend ----
const ly = 800;
s += T(50, ly - 10, "Status of each part", { size: 12.5, bold: true, fill: GREY });
[["built", "BUILT: real code in the repo, tested"], ["sim", "SIMULATED: data or device replaced by a model"], ["plan", "PLANNED: not built yet"]].forEach(([k, l], i) => {
  const d = STY[k], x = 50 + i * 360;
  s += `<rect x="${x}" y="${ly}" width="34" height="20" fill="#FFFFFF" stroke="${d.c}" stroke-width="2" ${d.dash ? `stroke-dasharray="${d.dash}"` : ""}/>` + T(x + 44, ly + 15, l, { size: 13 });
});
s += T(50, ly + 44, "Red arrow: DISCOM limit coming in. Solid green: state and logs out. Dashed green: reports out to the DISCOM. Amber arrow: meter data (simulated).", { size: 12.5, fill: GREY });

// ---- title block ----
const tx = 1180, ty = 822;
s += `<rect x="${tx}" y="${ty}" width="380" height="40" fill="#FFFFFF" stroke="${LINE}" stroke-width="0.9"/><line x1="${tx + 250}" y1="${ty}" x2="${tx + 250}" y2="${ty + 40}" stroke="${LINE}" stroke-width="0.8"/>`;
s += T(tx + 12, ty + 17, "FEEDER FLEX", { size: 13, bold: true }) + T(tx + 12, ty + 33, "Architecture, Phase 2", { size: 11.5, fill: GREY });
s += T(tx + 262, ty + 17, "SHEET 01 OF 01", { size: 11, fill: GREY }) + T(tx + 262, ty + 33, "A. Ajay, IIIT Kalyani", { size: 11, fill: GREY });

const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" font-family="Arial, Liberation Sans, sans-serif"><rect width="${W}" height="${H}" fill="#FFFFFF"/>${s}</svg>`;

(async () => {
  const out = __dirname;
  fs.writeFileSync(path.join(out, "architecture.svg"), svg);
  await sharp(Buffer.from(svg), { density: 144 }).resize(W * 2, H * 2).png().toFile(path.join(out, "architecture.png"));
  const b = await chromium.launch({ executablePath: "/usr/bin/google-chrome", args: ["--no-sandbox"] });
  const p = await b.newPage();
  await p.setContent(`<html><body style="margin:0">${svg}</body></html>`);
  await p.pdf({ path: path.join(out, "architecture.pdf"), width: `${W}px`, height: `${H}px`, printBackground: true, pageRanges: "1" });
  await b.close();
  console.log("ok");
})();
