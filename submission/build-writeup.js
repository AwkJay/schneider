// Builds FeederFlex-Idea-Submission.docx. Run: node build-writeup.js
// Numbers: sim/RESULTS.md, sim/cap_sweep.out, sim/economics.out. Re-run those before editing figures here.
const fs = require("fs");
const path = require("path");
const D = require(path.join(process.env.DOCX_DIR || ".", "node_modules/docx"));
const { Document, Packer, Paragraph, TextRun, HeadingLevel, Table, TableRow, TableCell, WidthType,
  ImageRun, AlignmentType, BorderStyle, LevelFormat, PageBreak, Footer, PageNumber, TabStopType } = D;

// Single accent colour (green, callout rule only); everything else is ink or mid grey.
const INK = "1B1F24", GREY = "4B5563", ACCENT = "1F7A4D", RULE_LIGHT = "E5E7EB";
const FONT_SERIF = "IBM Plex Serif", FONT_SANS = "IBM Plex Sans", FONT_HEAD = "IBM Plex Sans";
const FIG = (f) => fs.readFileSync(path.join(__dirname, "fig", f));

// ---------- helpers ----------
const P = (text, opts = {}) => new Paragraph({
  spacing: { after: opts.after ?? 120, before: opts.before ?? 0, line: opts.line ?? 312, lineRule: "auto" },
  alignment: opts.align, ...(opts.bullet ? { numbering: { reference: "bul", level: 0 } } : {}),
  ...(opts.num ? { numbering: { reference: "num", level: 0 } } : {}),
  ...(opts.border ? { border: { left: { style: BorderStyle.SINGLE, size: 12, color: opts.border, space: 8 } }, indent: { left: 160 } } : {}),
  children: (Array.isArray(text) ? text : [text]).map((t) =>
    typeof t === "string" ? new TextRun({ text: t, font: opts.font ?? FONT_SERIF, size: opts.size ?? 21, color: opts.color ?? INK, italics: opts.italics }) : t),
});
const B = (t, o = {}) => new TextRun({ text: t, bold: true, font: o.font ?? FONT_SERIF, size: o.size ?? 21, color: o.color ?? INK });
const I = (t) => new TextRun({ text: t, italics: true, font: FONT_SERIF, size: 21, color: INK });
const H1 = (t) => new Paragraph({
  heading: HeadingLevel.HEADING_1,
  spacing: { before: 360, after: 120, line: 312, lineRule: "auto" },
  border: { bottom: { style: BorderStyle.SINGLE, size: 6, color: INK, space: 4 } },
  children: [new TextRun({ text: t, font: FONT_HEAD, size: 30, color: INK, bold: true })],
});
const H2 = (t) => new Paragraph({
  heading: HeadingLevel.HEADING_2,
  spacing: { before: 240, after: 80, line: 312, lineRule: "auto" },
  children: [new TextRun({ text: t, font: FONT_HEAD, size: 23, color: INK, bold: true })],
});
// Figure captions ("Figure n." lead in semibold, 8.5pt) vs plain source notes under tables (8pt), both mid grey.
const Cap = (t) => {
  const m = /^(Figure \d+\.)([\s\S]*)$/.exec(t);
  if (m) {
    return new Paragraph({ spacing: { after: 200, line: 312, lineRule: "auto" }, children: [
      new TextRun({ text: m[1], font: FONT_SANS, size: 17, color: GREY, bold: true }),
      new TextRun({ text: m[2], font: FONT_SANS, size: 17, color: GREY }),
    ] });
  }
  return new Paragraph({ spacing: { after: 200, line: 312, lineRule: "auto" }, children: [
    new TextRun({ text: t, font: FONT_SANS, size: 16, color: GREY }),
  ] });
};
const pngSize = (buf) => ({ w: buf.readUInt32BE(16), h: buf.readUInt32BE(20) });
const Img = (f, w) => { const d = FIG(f); const s = pngSize(d); return new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 120, after: 60 }, children: [new ImageRun({ type: "png", data: d, transformation: { width: w, height: Math.round(w * s.h / s.w) } })] }); };
const Callout = (runs) => P(runs, { border: ACCENT, after: 160 });

const TW = 9412; // A4 text width in DXA with 2.2 cm side margins
function Tbl(rows, widths, opts = {}) {
  const total = widths.reduce((a, b) => a + b, 0);
  const cols = widths.map((w) => Math.round((w / total) * TW));
  const NONE = { style: BorderStyle.NONE, size: 0, color: "FFFFFF" };
  const headRule = { style: BorderStyle.SINGLE, size: 6, color: INK };
  const sepRule = { style: BorderStyle.SINGLE, size: 3, color: RULE_LIGHT };
  const lastRule = { style: BorderStyle.SINGLE, size: 6, color: INK };
  const lastRi = rows.length - 1;
  return new Table({
    width: { size: TW, type: WidthType.DXA }, columnWidths: cols,
    borders: { top: NONE, bottom: NONE, left: NONE, right: NONE, insideHorizontal: NONE, insideVertical: NONE },
    rows: rows.map((r, ri) => new TableRow({
      tableHeader: ri === 0,
      children: r.map((c, ci) => {
        const bottom = ri === 0 ? headRule : ri === lastRi ? lastRule : sepRule;
        const bold = ri === 0 || (opts.boldRow && opts.boldRow(ri)) || (opts.boldCol0 && ci === 0);
        return new TableCell({
          width: { size: cols[ci], type: WidthType.DXA },
          borders: { top: NONE, left: NONE, right: NONE, bottom },
          margins: { top: 60, bottom: 60, left: 90, right: 90 },
          children: [new Paragraph({ spacing: { after: 0, line: 240, lineRule: "auto" }, alignment: ci > 0 && opts.right ? AlignmentType.RIGHT : undefined,
            children: [new TextRun({ text: String(c), font: FONT_SANS, size: 18, bold, color: INK })] })],
        });
      }),
    })),
  });
}
const Gap = (n = 120) => new Paragraph({ spacing: { after: n }, children: [] });

// ---------- content ----------
const body = [];

// Title block
body.push(new Paragraph({ spacing: { after: 40 }, children: [new TextRun({ text: "Yuva Yodha Energy Tech Hackathon 2026  ·  Challenge 03  ·  Grid Reliability & Renewable Intermittency  ·  Idea submission", font: FONT_SANS, size: 18, color: GREY })] }));
body.push(new Paragraph({ spacing: { after: 60 }, children: [new TextRun({ text: "Feeder Flex", font: FONT_HEAD, size: 60, color: INK, bold: true })] }));
body.push(new Paragraph({ spacing: { after: 200 }, children: [new TextRun({ text: "The rule that decides who gets the light: fair dispatch of a shared neighbourhood battery under a DISCOM feeder limit", font: FONT_SERIF, size: 26, italics: true, color: GREY })] }));
body.push(P([new TextRun({ text: "Team: ", bold: true, font: FONT_SANS, size: 18, color: GREY }), new TextRun({ text: "Awnikant Ajay (solo)  ·  IIIT Kalyani", font: FONT_SANS, size: 18, color: GREY })]));
body.push(P([new TextRun({ text: "Anchor geography: ", bold: true, font: FONT_SANS, size: 18, color: GREY }), new TextRun({ text: "one distribution transformer and its 415 V low-voltage network, about 150 peri-urban households, on an 11 kV MSEDCL feeder, Pune district, Maharashtra (MSEDCL). Field site shortlisted: Velhe (Rajgad) taluka.", font: FONT_SANS, size: 18, color: GREY })], { after: 240 }));

body.push(H1("Summary"));
body.push(P("A shared village battery, dispatched the obvious way, takes light away from the poorest house and gives it to the richest. Nobody decides this; arithmetic does. Feeder Flex is a neighbourhood-scale controller for one distribution feeder that forecasts the evening gap, honours the DISCOM's feeder-import limit, dispatches one shared battery, sheds flexible load by priority, and, above the optimiser, enforces one rule: every household is guaranteed 95% of its critical load (lights, fan, phone, fridge) every day, financed out of other members' flexible load (pump, geyser, AC)."));
body.push(P("Measured in simulation over seven days, 150 households in four income tiers, one 20 kWh pack and 60 kWp rooftop solar, minutes of dark per evening:"));
body.push(Tbl([["Dispatch rule", "Poorest household", "Richest household", "Energy not served (kWh/week)"],
  ["No battery (today)", "44 min", "44 min", "735"],
  ["Shared battery, naive greedy", "31 min", "2 min", "614"],
  ["Shared battery, revenue-weighted (unregulated operator)", "66 min", "0 min", "614"],
  ["Shared battery + fairness ledger (this proposal)", "8 min", "8 min", "614"]], [4.2, 1.6, 1.6, 2.2],
  { right: true, boldRow: (r) => r === 4 }));
body.push(Cap("sim/human.py and sim/run_week.py. Energy not served is identical in every battery case: the rule redistributes, it does not cost a kilowatt-hour."));
body.push(Callout([B("Three claims, no more. "), "(1) Under revenue-weighted dispatch the entire shortfall lands on the poorest tier at every scarcity level we tested. (2) A per-day critical-load floor closes that gap at zero cost in total energy served. (3) The controller is a pure linear program that solves in 0.34 s and runs on a Raspberry Pi with a half-day-ahead forecast. We claim minutes of light and who gets them; we do not claim study, income or business outcomes (see §7)."]));

// 1. Write-up
body.push(H1("1. How the solution works"));
body.push(H2("1.1 The problem, at the scale of one feeder"));
body.push(P("As renewable share rises, the hours after sunset become the scarce hours: solar is zero, the evening peak is at 21:00 (Prayas eMARC metered data), and the DISCOM must hold feeder loads within what the upstream network and its power purchase can supply. The brief calls this the intermittency window. MSEDCL already rations by load type when supply is short: after the June 2026 Nashik storm, domestic supply was restored first and agricultural pump feeders last, in phases (Loksatta, 9 Jun 2026). That prioritisation exists today; it is ad hoc, by phone, at multi-day resolution, with no rule anyone can inspect. Feeder Flex makes it explicit, fair, automatic, and runs it every fifteen minutes."));
body.push(P("We model the window as a DISCOM demand-response signal: an evening feeder-import limit that the community controller must honour. The headline case uses a limit of 14 kW against an evening demand averaging 35 kW, a severe 60% curtailment order, and §5.2 shows the result across limits from 14 to 50 kW so that the conclusion is not tied to one number."));
body.push(H2("1.2 The system"));
body.push(P("One distribution transformer (DT) and its 415 V low-voltage network, about 150 households plus small shops, on an 11 kV MSEDCL feeder, 60 kWp of rooftop solar aggregated under virtual net metering, one shared 20 kWh / 10 kW LFP battery at the distribution transformer, and a small controller in each house that separates a critical circuit (lights, fan, phone, fridge) from a flexible one (pump, geyser, AC). Throughout, 'feeder' means this DT's low-voltage feeder; an 11 kV feeder carries dozens of such DTs, and §6.4 covers replication. Three layers, named to match EcoStruxure's own vocabulary:"));
body.push(P([B("Sense and act (connected products). "), "Feeder-head and battery CT metering at 15-minute resolution; per-household ESP32 controllers with a PZEM-004T clip-on meter and two opto-isolated relays, reporting over MQTT to a local broker. The system degrades gracefully to feeder-level metering only, because India has no third-party smart-meter data API and roughly 70% of feeders have no smart meters."], { bullet: true }));
body.push(P([B("Decide (edge control). "), "A 24-hour-ahead forecaster (pvlib clear-sky model with a smart-persistence baseline) and a dispatch linear program that chooses battery charge/discharge and per-archetype flexible-load curtailment every 15 minutes, re-solved every 6 hours on a Raspberry Pi. The fairness ledger sits above it as a hard constraint."], { bullet: true }));
body.push(P([B("Show (apps and analytics). "), "A DISCOM view (feeder stress forecast, voltage violations, technical-loss ledger, demand-response receipt) and a Marathi-first resident view (own passbook balance, tonight's plan, why the pump waited, this month's fee net of solar credit, a dispute button)."], { bullet: true }));
body.push(H2("1.3 The dispatch engine"));
body.push(P("Households are clustered into 12 load archetypes (four income tiers, three archetypes each). The LP minimises value of lost load plus grid cost subject to: feeder import at or below the DISCOM limit; battery state-of-charge dynamics with round-trip efficiency; per-archetype curtailment of flexible load; and end-of-day state-of-charge parity so the controller cannot cheat by draining the pack. Value of lost load is attached to load type, never to income: a poor household's fridge is worth exactly what a rich household's fridge is worth. That is a design decision with a consequence: the cost function is indifferent to who is served, so the entitlement rule, not the objective, decides the distributional outcome. The ablation in §5 isolates exactly that. The revenue-weighted rule against which we compare weights each archetype's value of lost load by its consumption relative to the mean, the proxy for what MSEDCL's telescopic tariff (slabs from Rs 5.74 to Rs 19.15 per unit) makes it pay: to a revenue-maximising operator the richest tier is worth 4.7 times the poorest. Nothing more sinister than that is needed to produce the result in §5."));
body.push(P("Two engineering findings shaped it. A first formulation with a binary on/off per load group per timestep timed out beyond 600 s; clustering into archetypes with continuous curtailment brought it to 0.18 s. Binaries then proved unnecessary altogether: round-trip losses make simultaneous charge and discharge unprofitable, so the LP never does it (verified 0 of 96 timesteps, identical objective to the MILP). Pure LP, exactly optimal, five times faster."));
body.push(H2("1.4 The fairness ledger"));
body.push(P("Each household holds a virtual state-of-charge sub-account in the shared pack, a passbook denominated in kilowatt-hours, credited from its solar share and entitlement and debited as it draws. One rule sits above the optimiser: every household must receive at least 95% of its critical load every calendar day. When the feeder is short, the controller does not ask who pays most; it asks whose lights are about to fall below the floor and takes from somebody's flexible load to keep them on. The floor is enforced per day, not pooled over the week, because a horizon-wide constraint would let the optimiser black out the poorest tier for a day and repay later. In the rolling controller the constraint carries the energy already delivered today and requires the remainder of the day to close the balance; the naive form silently applied no constraint at all, which we caught only because we checked (§5.4)."));
body.push(H2("1.5 Key assumptions, stated"));
body.push(Tbl([["Assumption", "Basis", "Status"],
  ["Load profiles: 150 households, four tiers (1.6 / 2.6 / 4.0 / 7.5 kWh/day), critical fraction 82% to 32%", "RAMP stochastic bottom-up simulator calibrated to CEEW IRES 2020 and Prayas eMARC; 82 kWh/hh/month, peak 21:00, load factor 0.40", "Synthetic, calibrated, not metered"],
  ["Evening scarcity: DISCOM feeder-import limit 18:00 to 23:00", "Brief's intermittency window; MERC 2024 DSM regulations oblige DISCOMs to shift 7% of peak within 5 years", "Modelling choice; swept 14 to 50 kW"],
  ["Feeder model: IEEE 33-bus adapted to 11 kV / 415 V with Indian conductor and DT parameters", "No open Indian feeder topology exists; substitution table published", "Adapted standard case"],
  ["Battery 20 kWh / 10 kW LFP at Rs 18,000/kWh; 94% round trip", "Retail small-BESS pricing extrapolated", "Price unsourced for 20 to 500 kWh"],
  ["Solar 60 kWp, CUF 17.5%, credited at Rs 5.74/kWh under virtual net metering", "MSEDCL LT-I(B) FY2025-26 slab 1, MERC net metering regulations", "VNM coverage of a dispersed co-op unverified"],
  ["Forecast: perfect within a 24 h window", "Rolling controller re-solves on real data", "Forecast error not yet modelled (Stage 2)"]], [3.4, 3.6, 2.3]));
body.push(Gap());
body.push(H2("1.6 Why it fits Indian distribution-grid conditions"));
body.push(P([B("No smart-meter API. "), "Architecture is CT-clamp-first at feeder head and battery; smart-meter ingestion is opportunistic. It works on the feeders that have no meters."], { bullet: true }));
body.push(P([B("No residential time-of-day spread to arbitrage. "), "MERC's post-remand order (Case 75 of 2025, revised ToD Table 8) applies the +20% peak surcharge to commercial and industrial categories only; LT-residential reads zero. ToD revenue in our model is therefore zero, not 'probably small'."], { bullet: true }));
body.push(P([B("No demand-response market at feeder scale. "), "CERC ancillary services need 1 MW at transmission level; MERC's 2024 demand-flexibility incentive is paid to the DISCOM. We book DR revenue at zero and position the system as the feeder-side infrastructure for the obligation MERC is now writing."], { bullet: true }));
body.push(P([B("Single-phase, unbalanced LT reality. "), "Indian LT is tapped single-phase by linemen with no formal balancing; a balanced 33-bus cannot represent it. Stage 2 moves to the IEEE European LV feeder with 40/35/25% phase skew."], { bullet: true }));
body.push(P([B("Edge-only operation. "), "0.34 s per solve on a Raspberry Pi, local Mosquitto broker, no cloud dependency, so a WiFi outage does not become a power outage."], { bullet: true }));
body.push(P([B("Security and safety by construction. "), "The controller never switches a critical circuit; its two relays sit on the flexible circuit only, so a controller fault fails to 'lights on'. MQTT runs over TLS with per-device certificates on a broker that is local to the DT box; no household data leaves the village unless the cooperative exports it. Relays are installed by a licensed electrician on the existing distribution board; the Stage 2 bench node switches a 12 V lamp, not mains."], { bullet: true }));

// 2. Architecture
body.push(new Paragraph({ children: [new PageBreak()] }));
body.push(H1("2. Architecture"));
body.push(Img("fig3_architecture.png", 600));
body.push(Cap("Figure 1. Three layers on EcoStruxure's vocabulary. Data flows up (black), setpoints flow down (amber), money settles monthly through the cooperative ledger (green dashed), and the DISCOM's evening import limit enters as a demand-response signal (red)."));
body.push(P([B("Data flow. "), "Feeder-head CT, battery BMS and 150 household meters publish 15-minute readings over MQTT to the edge box. The forecaster produces a 24-hour solar and demand forecast; the LP produces a dispatch plan and per-house relay schedule; the ledger records per-house entitlement, delivered energy and floor compliance."]));
body.push(P([B("Energy flow. "), "Solar serves daytime load and charges the pack; in the evening window the pack discharges and flexible circuits are curtailed so that feeder import stays at or under the DISCOM limit while every household's critical circuit is held at or above the floor."]));
body.push(P([B("Money flow. "), "Members pay the cooperative a fee of Rs 50 fixed plus a per-unit charge; solar generation is credited on their MSEDCL bills under virtual net metering; the cooperative services the loan, pays the operator and funds the replacement reserve. The DISCOM receives feeder-stress forecasts, a technical-loss ledger and a demand-response receipt it can file against its DSM obligation."]));
body.push(P([B("Where existing products fit. "), "Nothing in the sense-and-act layer is novel hardware. A feeder-head power meter of the PowerLogic class, a hybrid inverter-charger of the Conext class as the PCS, and an upstream dispatch and monitoring layer of the EcoStruxure Microgrid Operation class are the obvious candidates, and the Stage 2 bill of materials will name specific units. What none of them carries today is the entitlement ledger: a per-household guarantee expressed as a constraint the optimiser must honour. That layer is the contribution."]));

// 3. Design artefacts
body.push(H1("3. Design artefacts"));
body.push(H2("3.1 Wireframes"));
body.push(Img("fig4_wireframes.png", 600));
body.push(Cap("Figure 2. Resident view (Marathi first; every screen answers 'what is guaranteed tonight, what waits, and why') and DISCOM view (forecast against the cap, recommended DR actions, technical-loss ledger exportable for a DSM filing)."));
body.push(H2("3.2 Data model"));
body.push(Tbl([["Entity", "Fields", "Written by"],
  ["Household", "id, tier, critical_kW_profile, flexible_kW_profile, controller_id, consent_flags", "Enrolment"],
  ["LedgerEntry (15 min)", "household_id, t, entitlement_kWh, drawn_kWh, balance_kWh, critical_served, flexible_served", "Dispatch engine"],
  ["DispatchPlan (6 h)", "t0, horizon, forecast_solar[], forecast_demand[], import_cap[], battery_setpoint[], curtail[archetype][]", "LP solver"],
  ["FloorAudit (daily)", "date, household_id, critical_required, critical_delivered, met (bool), reason_if_not", "Ledger"],
  ["DRReceipt (daily)", "feeder_id, cap_kW[], import_kW[], kWh_shifted, loss_baseline, loss_actual", "DISCOM view"],
  ["Settlement (monthly)", "household_id, units, fee, solar_credit, net, disputes[]", "Cooperative"]], [2.2, 5.4, 1.7]));
body.push(Gap());
body.push(H2("3.3 Service design: who does what"));
body.push(Tbl([["When", "Cooperative operator (local, paid honorarium)", "System", "DISCOM"],
  ["Every 6 h", "Nothing", "Re-forecast, re-solve, push relay schedule", "Publishes evening import limit (or default profile)"],
  ["Daily", "Glances at floor audit; visits any house flagged 'floor not met'", "Floor audit, DR receipt", "Receives feeder-stress forecast"],
  ["Monthly", "Reads settlement, handles disputes at panchayat meeting, banks fee", "Settlement, replacement-reserve accrual", "Bills households net of VNM credit"],
  ["Yearly", "Battery health check with vendor; controller spares", "Capacity re-estimation", "DSM filing uses loss ledger"]], [1.2, 3.4, 2.6, 2.1]));

// 4. Simulation
body.push(H1("4. Simulation prototype"));
body.push(P("The engine exists and is reproducible: Python, PuLP with the HiGHS solver, 96 steps of 15 minutes per day, seven-day runs with battery state carried across days. RAMP generates the household profiles in its own pinned environment (it is not NumPy 2 compatible; two failures documented). pandapower runs the IEEE 33-bus power flow for the voltage and loss results. Every number in this document is the output of a script in the repository:"));
body.push(Tbl([["Script", "Produces"],
  ["sim/run_week.py", "7-day ablation across five dispatch rules (headline)"],
  ["sim/human.py", "Percentages converted to minutes of dark per evening, SAIDI/SAIFI, who pays"],
  ["sim/foresight.py", "How much lookahead the controller needs"],
  ["sim/sweep.py", "Battery-size sweep: where the fairness rule binds"],
  ["sim/cap_sweep.py", "DISCOM import-limit sweep: robustness of the result to scarcity level"],
  ["sim/economics.py", "Capex, opex, financing cases and per-tier household view in §6"],
  ["bench/bench_v3.py, bench/check2.py", "LP solve-time benchmark; binary-safety check; pandapower voltage and loss"]], [2.6, 6.7]));
body.push(Gap());
body.push(Tbl([["Archetypes", "Binaries", "Variables", "Solve", "Status"],
  ["4", "yes", "1,920", "0.16 s", "optimal"], ["20", "yes", "8,064", "0.89 s", "optimal"], ["20", "no", "7,968", "0.18 s", "optimal"], ["per-group binary MILP", "yes", "—", "> 600 s", "timed out"]], [2.6, 1.4, 1.6, 1.6, 1.6], { right: true }));
body.push(Cap("HiGHS, 96 steps. The production controller (24 h lookahead, 6 h commit) solves in 0.34 s."));

// 5. Reliability improvement
body.push(new Paragraph({ children: [new PageBreak()] }));
body.push(H1("5. Measurable reliability improvement"));
body.push(H2("5.1 Baseline and headline"));
body.push(P("Baseline: no storage, no control, the DISCOM limit applied pro-rata. Every household sits at 78.5% of critical load served over the week, which is 44 minutes of dark per evening in the 18:00 to 23:00 window. Metrics follow IEEE 1366 with a stated service threshold (an outage step is one where under 50% of critical load is met), events counted by run-length encoding, energy not served summed continuously."));
body.push(Img("fig1_minutes.png", 560));
body.push(Cap("Figure 3. Minutes of dark per evening, week mean, poorest and richest households. Same pack, solar and demand in the three battery cases."));
body.push(Tbl([["Scenario (7 days, 20 kWh)", "T1 poorest (45 hh)", "T2 (45)", "T3 (40)", "T4 upper (20)", "Gap, pp", "ENS kWh"],
  ["S0 no storage, uncontrolled", "78.5", "78.6", "78.5", "78.6", "+0.1", "734.6"],
  ["S1 battery, naive greedy", "84.9", "87.9", "92.5", "99.0", "+14.0", "614.3"],
  ["S2 battery, revenue-weighted LP", "68.3", "100.0", "100.0", "100.0", "+31.7", "614.3"],
  ["S3 battery, LP + floor, perfect foresight", "95.3", "95.7", "95.9", "95.6", "+0.3", "614.3"],
  ["S3r production: rolling 24 h / 6 h MPC", "95.8", "95.5", "95.4", "96.1", "+0.2", "614.3"]], [3.3, 1.3, 0.9, 0.9, 1.3, 0.9, 1.0], { right: true }));
body.push(Cap("Critical load served, whole week, %. S3r meets the 95% floor on all seven days (worst day 95.0%). Values above the floor are degenerate: differences of ~0.5 pp there are solver tie-breaks, not results."));
body.push(P([B("Who pays. "), "The cross-subsidy is financed almost entirely from the better-off tier's flexible load: T4 flexible served falls from 74.4% to 66.4%. T4 critical falls from 100% to 96.1%, about 8 minutes per evening. The pump waits; the lights stay on."]));
body.push(P([B("What the battery adds and what the rule adds. "), "The 20 kWh pack cuts energy not served from 735 to 614 kWh a week, 16%, and it does so identically under every dispatch rule. The distribution of the remaining 614 kWh is entirely the rule's doing. This is why the fairness result is cheap: it costs no extra storage, only a constraint."]));
body.push(H2("5.2 Robustness to scarcity level"));
body.push(Img("fig2_capsweep.png", 560));
body.push(Cap("Figure 4. Poorest household's minutes of dark against the DISCOM import limit, 20 kWh pack, seven days (sim/cap_sweep.py)."));
body.push(Tbl([["Import limit (% of evening mean)", "No battery", "Revenue-weighted: T1 / T4", "Ledger: T1 / T4", "ENS, either rule"],
  ["14 kW (40%)", "45", "66 / 0", "10 / 9", "614"], ["20 kW (57%)", "33", "19 / 0", "0 / 0", "428"], ["25 kW (71%)", "24", "9 / 0", "0 / 0", "284"], ["30 kW (85%)", "17", "0 / 0", "0 / 0", "156"], ["40 kW (113%)", "5", "0 / 0", "0 / 0", "1"],
  ["50 kW (142%)", "0", "0 / 0", "0 / 0", "0"]], [2.6, 1.4, 2.2, 1.8, 1.4], { right: true }));
body.push(Cap("Minutes of dark per evening. At a 50 kWh pack the ledger delivers zero dark for every tier at every limit tested, while revenue-weighted dispatch still leaves T1 at 22 minutes under the 14 kW limit."));
body.push(Cap("Full-horizon LP (S3), which is why the ledger row reads 10 / 9 minutes at 14 kW where the summary table's production controller (S3r, rolling 24 h / 6 h) reads 8 / 8, and the no-battery case reads 45 rather than 44; the two scripts round the evening window differently."));
body.push(P("Two honest readings. The 'worse than owning no battery' result is specific to the severest limit. The general result is stronger and holds everywhere scarcity exists: revenue-weighted dispatch leaves the richest household at zero minutes of dark and puts the entire shortfall on the poorest, and the ledger equalises it at identical energy not served. A 20 kWh pack, about Rs 3.6 lakh, keeps every household's critical circuit fully lit through a 43% evening curtailment order, if and only if dispatch is rule-governed."));
body.push(H2("5.3 Foresight, loss reduction, and the trade-off we are not hiding"));
body.push(P([B("A half-day forecast is enough. "), "Rolling 12 h and 24 h lookaheads match seven-day perfect foresight exactly (ENS 614.3 / 386.7 / 58.7 kWh at 20 / 60 / 120 kWh). Below 12 h the penalty grows with pack size: at 120 kWh a 6 h lookahead costs 58.7 to 250.5 kWh. Commercially this means a cheap day-ahead weather feed, not a week-ahead pipeline."], { bullet: true }));
body.push(P([B("Storage at the weak tail cuts technical loss; the figure is a scale study, not a site result. "), "On the IEEE 33-bus test feeder at 1.6 times evening peak, minimum voltage is 0.853 pu with 23 of 33 buses below 0.95 pu; a 0.5 MW discharge at the weak tail lifts it to 0.868 pu, returns two buses to compliance and cuts line losses from 575 kW to 466 kW, 19.1%. That test feeder is a 3.7 MW system and our pack is 10 kW, so we do not carry the 19.1% to the site. The mechanism is the same (loss is I squared R, so storage near the load cuts it faster than linearly) and Stage 2 re-runs it on the IEEE European low-voltage feeder at our scale. Technical loss is the number the DISCOM is measured on, and the brief names it as a success criterion."], { bullet: true }));
body.push(P([B("Interruptions triple while total dark time falls 70%. "), "For the poorest tier, SAIDI falls from 1,785 to 540 minutes a week, but SAIFI rises from 7 to 21: one long cut becomes three short ones. Whether households prefer that is unknown. It is the first question of our field interview, and if the answer is 'long and predictable', a minimum-run-time constraint goes into the dispatcher and we report both results."], { bullet: true }));
body.push(H2("5.4 Corrections made during development"));
body.push(P("Five results were wrong at first and were fixed because they were checked. We report them because a reader should know how these numbers were earned. (1) The first LP gave every group equal critical VoLL, so the solver broke ties arbitrarily and per-tier numbers were artefacts. (2) Flexible VoLL was set at Rs 8 against a Rs 7 grid cost, producing a spurious result in which storage looked worse than no storage; raised to Rs 25 and verified stable across Rs 20 to 40. (3) A 'monsoon stress test' was meaningless at 20 kWh: the deficit sits after sunset, so solar variability only bites above about 50 kWh. (4) A daily guarantee applied over a mid-day-starting 24 h window contained no complete day and silently vanished; the controller scored 86% while appearing correct. (5) Values above the floor are degenerate; we quote the floor, not the surplus."));

// 6. Ownership and economics
body.push(new Paragraph({ children: [new PageBreak()] }));
body.push(H1("6. Ownership, operations and unit economics"));
body.push(H2("6.1 Who owns it, who runs it"));
body.push(P("A registered cooperative society of member households, structured as a group-captive consumer under Electricity Act §9; solar needs no generation licence under §7. In-state precedents for the pathway: Maharashtra sugar cooperatives (about 1,250 MW cogeneration), Gram Oorja's community-governed systems, and outside the state Dhundi/SPICE (Gujarat) and the Hukkeri cooperative (Karnataka, since 1969). Day-to-day operation is one local operator on an honorarium with a daily floor-audit screen and a monthly settlement at the panchayat meeting; the vendor holds an annual battery-health contract. The delivery channel already exists: MERC has cleared a utility-led aggregation model under PM Surya Ghar for 211,206 Maharashtra households consuming under 100 units a month (Mercom, 20 Aug 2026), which is exactly our poorest tier, aggregated exactly the way we propose."));
body.push(P("Every surviving Indian community-energy precedent is subsidy-heavy; none is fully commercially financed. We say so, and we size the first system to what a low-income community can actually carry."));
body.push(H2("6.2 Capital and operating cost (2026 INR; assumptions unless marked)"));
body.push(Tbl([["Capex item", "Rs"], ["Rooftop solar 60 kWp at Rs 48,000/kWp installed", "28,80,000"], ["Battery 20 kWh LFP at Rs 18,000/kWh (project figure)", "3,60,000"], ["10 kW hybrid grid-tied PCS", "1,50,000"], ["150 household controllers at Rs 3,000 (ESP32, PZEM-004T, two relays, box, install)", "4,50,000"], ["Feeder metering, edge controller, 4G, UPS", "60,000"], ["Protection, cabling, enclosure, civil", "2,00,000"], ["Contingency 10%", "4,10,000"], ["Total  (Rs 30,067 per household)", "45,10,000"]], [6.6, 2.7], { right: true, boldCol0: false }));
body.push(Gap(80));
body.push(Tbl([["Opex per year", "Rs"], ["Routine O&M at 1.5% of capex", "67,650"], ["Local operator honorarium, Rs 6,000/month", "72,000"], ["Connectivity, insurance, audit", "30,000"], ["Battery replacement reserve (8-year life)", "45,000"], ["Controller replacement reserve (10%/year)", "45,000"], ["Total  (Rs 21,638 per month)", "2,59,650"]], [6.6, 2.7], { right: true }));
body.push(Cap("Solar at 17.5% CUF yields about 7,665 kWh a month, 51% of the village's 14,970 units, credited at Rs 5.74/kWh (slab 1, conservative) = about Rs 44,000 a month, contingent on virtual net metering. Earlier drafts priced a 250 to 300 kWh, Rs 1 crore system at Rs 322 a month; that system is one in which the fairness rule never binds, and those figures are withdrawn."));
body.push(H2("6.3 Financing cases and what a household pays"));
body.push(Tbl([["Financing case (10-year loan at 10%)", "Grant", "Gross need / month", "Per household", "Net of solar credit / month", "Net per household"],
  ["No grant", "0", "81,237", "542", "37,240", "248"], ["PM Surya Ghar CFA only (Rs 18,000/kW)", "10,80,000", "66,965", "446", "22,968", "153"], ["60% grant (CFA + CSR or DISCOM DSM)", "27,06,000", "45,477", "303", "1,480", "10"]], [3.2, 1.3, 1.4, 1.1, 1.5, 1.1], { right: true }));
body.push(Gap(80));
body.push(P([B("Pricing, and a flaw we found in our own design. "), "We first priced a flat monthly fee, then ran it against the real MSEDCL LT-I(B) tariff and found it regressive: a flat fee was 68% of the poorest household's electricity bill and 12% of the richest's. A scrupulously fair dispatch rule with a regressive price on top. The fix mirrors the structure the state already uses (slabs from Rs 5.74 to Rs 19.15): a small fixed charge plus a per-unit charge. In the CFA-only case that is Rs 50 fixed plus Rs 3.97 per unit consumed, raising the same Rs 66,965 a month."]));
body.push(Tbl([["Tier", "Units / month", "Fee", "Solar credit on MSEDCL bill", "Net cost / month", "Net as % of bill"],
  ["T1 poorest (48 units, bill about Rs 470)", "48", "241", "141", "100", "21%"], ["T2 low", "78", "360", "229", "131", "20%"], ["T3 middle", "120", "527", "353", "174", "16%"], ["T4 upper (225 units, bill about Rs 2,639)", "225", "944", "661", "282", "11%"]], [3.4, 1.2, 0.9, 1.9, 1.3, 1.2], { right: true }));
body.push(Cap("CFA-only case. Under the 60% grant case the net cost is about Rs 10 a household and every tier is close to zero."));
body.push(Callout([B("The half that does not close. "), "In the CFA-only case the poorest household pays about Rs 100 a month net for guaranteed lights and fan. That is new spend, about a fifth of its bill, for a household that today owns at most a Rs 250 rechargeable lamp. Tiering narrows the affordability gap; it does not close it. Closing it needs the 60% grant case, or the utility-led PM Surya Ghar model carrying the solar for sub-100-unit households, which is the pathway we will pursue. Households that already own an inverter and tubular battery pay for it today. On IndiaMART on 15 September 2026, twelve listings for a 150 Ah Exide tubular battery ran from Rs 10,000 to Rs 24,900, with the tall-tubular Inva Master IMTT1500 cluster at Rs 13,400 to 14,825 and warranties of 36 to 60 months; an 850 VA pure-sine inverter listed at Rs 3,000 to 4,500. Call it Rs 16,400 to 19,300 a set, 0.9 kWh usable at 50% depth of discharge, replaced every three to five years: Rs 270 to 540 a month amortised (sim/economics.py). Those households, mostly in the two upper tiers, would pay less under the cooperative for a floor that is guaranteed rather than self-owned. The poorest tier owns no such battery, so that saving does not reach it, and the affordability case does not rest on it."]));
body.push(H2("6.4 Replication"));
body.push(P("The unit is one DT. An 11 kV rural feeder in Maharashtra carries dozens of DTs; each gets the same edge box, the same controller firmware and its own ledger, and the DISCOM view aggregates them by feeder. Controller cost is the volume item (Rs 4.5 lakh of the Rs 45 lakh), and it falls with quantity; the battery and solar are sized per DT from the metered evening deficit, not copied. The MERC-approved utility-led PM Surya Ghar model for sub-100-unit households is the channel through which a DISCOM could roll this out feeder by feeder."));

// 7. Open questions, prior art, roadmap
body.push(H1("7. What we know we do not know"));
body.push(P([B("Legal. "), "Whether a cooperative may retail-sell to its member households without triggering distribution-licensing rules, and whether MERC virtual net metering covers a dispersed feeder cooperative with storage rather than a housing society with solar only. Needs a lawyer, not another search."], { bullet: true }));
body.push(P([B("Field truth. "), "Load profiles are simulated, the feeder is an adapted standard case, and the household details in this document are a composite from published survey data, not a visited family. The field interview (15 questions, ethics protocol drafted) is scheduled for Velhe before Stage 2: battery date stickers, real bills, the transformer rating plate, and the long-versus-short-cut preference."], { bullet: true }));
body.push(P([B("Forecast error. "), "The rolling controller re-solves on real data. Adding multiplicative noise to what the optimiser sees, and reporting how the floor guarantee degrades, is the first Stage 2 code task."], { bullet: true }));
body.push(P([B("Load taxonomy. "), "If the borewell pump is not really flexible (an hour's delay means no water in the morning), the guarantee gets more expensive and we will say so. Home enterprises may need a fifth load class."], { bullet: true }));
body.push(P([B("Evidence limits. "), "The best randomised evidence on small electricity interventions in rural India (Aklin, Bayer, Harish and Urpelainen, Science Advances 2017, 1,281 households) found no systematic effect on study time, income or business creation. We therefore claim minutes of light and who gets them, nothing more. Peer-reviewed Maharashtra evidence does link outage frequency to lower facility-birth rates (BMJ Global Health 2019); we cite it as context, not as an outcome we deliver."], { bullet: true }));
body.push(H1("8. Prior art, named before a judge names it"));
body.push(P("EcoStruxure Microgrid Advisor and Operation do economic dispatch for a single owner; Feeder Flex is an India last-mile application layer for a community with heterogeneous members, and the contribution is the constraint set, not the optimiser. EU collective self-consumption schemes (France, Austria) use static and dynamic allocation keys to share community generation; they allocate surplus, not scarcity, and none has a critical-load floor. Maharashtra's MSKVY 2.0 solarises agricultural feeders at 7,000 MW scale but adds no storage or dispatch rule, so the 21:00 deficit is untouched. Chopan village in Melghat (MEDA/WISE) is an off-grid lithium micro-grid, not a shared entitlement on an existing feeder. No Indian shared-battery entitlement scheme was identified in our research; we do not claim to be first."));
body.push(H1("9. Stage 2 plan"));
body.push(P("Live re-optimising demo: drag a cloud across the forecast and watch dispatch and ledger respond in under a second. A physical node: ESP32 with PZEM-004T and an opto-isolated relay switching a 12 V lamp over MQTT (about Rs 1,700, two days, no bare mains). Forecast-error modelling. A Monte-Carlo ensemble for LOLE with a coefficient-of-variation stopping rule. Move to the IEEE European LV feeder with phase skew. Field visit to Velhe and a rewrite of the resident scenario from real notes. A Shapley fairness audit on a 10-household subset as offline validation of the live rule."));

body.push(H1("References"));
["MERC, Case No. 75 of 2025, post-remand order (Mar 2026), revised ToD Table 8; MERC Demand Flexibility & DSM Regulations 2024; MERC Net Metering Regulations 2019.",
 "MSEDCL LT-I(B) tariff FY2025-26 and FY2026-27 schedules.",
 "Prayas (Energy Group) eMARC metered household data, 2018 to 2020; CEEW India Residential Energy Survey 2020.",
 "RAMP stochastic load simulator (github.com/RAMP-project/RAMP); pvlib-python; pandapower; HiGHS via PuLP.",
 "IEEE 1366 reliability indices; CEA Distribution Planning Criteria 2024.",
 "Aklin, Bayer, Harish, Urpelainen. Science Advances 3, e1602153 (2017). doi:10.1126/sciadv.1602153.",
 "Effect of power outages on the use of maternal health services: evidence from Maharashtra. BMJ Global Health (2019). doi:10.1136/bmjgh-2018-001372.",
 "Loksatta and Times of India Nashik, 9 Jun 2026 (priority restoration after the Nashik storm); Free Press Journal, 28 Jul 2025 (Velhe outage; corroboration pending).",
 "Mercom India, 20 Aug 2026 (MERC approval of PM Surya Ghar utility-led model for 211,206 low-income households); pv-magazine India, Sep 2025 (MSKVY 2.0)."].forEach((r) => body.push(P(r, { bullet: true, size: 19, font: FONT_SANS, color: GREY })));

const doc = new Document({
  creator: "Feeder Flex team", title: "Feeder Flex — Yuva Yodha 2026 idea submission",
  styles: { default: { document: { run: { font: FONT_SERIF, size: 21, color: INK } } } },
  numbering: { config: [
    { reference: "bul", levels: [{ level: 0, format: LevelFormat.BULLET, text: "–", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 340, hanging: 340 } } } }] },
    { reference: "num", levels: [{ level: 0, format: LevelFormat.DECIMAL, text: "%1.", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 360, hanging: 240 } } } }] },
  ] },
  sections: [{
    properties: { page: { margin: { top: 1134, bottom: 1134, left: 1247, right: 1247 } } },
    footers: { default: new Footer({ children: [ new Paragraph({
      tabStops: [{ type: TabStopType.RIGHT, position: TW }],
      children: [
        new TextRun({ text: "Feeder Flex · Yuva Yodha 2026 · Challenge 03", font: FONT_SANS, size: 16, color: GREY }),
        new TextRun({ text: "\t", font: FONT_SANS, size: 16, color: GREY }),
        new TextRun({ children: [PageNumber.CURRENT], font: FONT_SANS, size: 16, color: GREY }),
      ],
    }) ] }) },
    children: body,
  }],
});
Packer.toBuffer(doc).then((buf) => { fs.writeFileSync(path.join(__dirname, "FeederFlex-Idea-Submission.docx"), buf); console.log("written FeederFlex-Idea-Submission.docx"); });
