// Builds docs/pitch/OrbitShield_pitch.pptx (A6.1). Every number comes from the repo's own outputs:
// benchmarks/results.json, scenarios/output/*.json, notebooks/mani/iridium_replay.md.
// Run: NODE_PATH=<folder with pptxgenjs> node docs/pitch/build_deck.js
const fs = require("fs");
const path = require("path");
const pptxgen = require("pptxgenjs");

const ROOT = path.resolve(__dirname, "..", "..");
const read = (p) => JSON.parse(fs.readFileSync(path.join(ROOT, p), "utf8"));
const bench = read("benchmarks/results.json");
const scen = (n) => read(`scenarios/output/${n}.json`);
const threat = (d) => d.conjunctions.conjunctions.find((c) => c.secondary.norad_id >= 90000);
const syn = scen("synthetic-threat-cartosat3");
const dec = scen("deceptive-miss-cartosat3");
const synC = threat(syn), decC = threat(dec);
const plan = Object.values(syn.maneuvers)[0];
const iridium = ["iridium-cosmos-2009", "iridium-cosmos-2009-t2d", "iridium-cosmos-2009-t1d", "iridium-cosmos-2009-t12h"]
  .map((n) => scen(n).conjunctions.conjunctions[0]);

const THEME = {
  name: "OrbitShield", headFontFace: "Calibri", bodyFontFace: "Calibri",
  colors: { dk1: "0E1626", lt1: "FFFFFF", dk2: "1B2A44", lt2: "C9D4E5", accent1: "FF8A3D", accent2: "46C8FF",
    accent3: "4CC38A", accent4: "F5C542", accent5: "FF3B5C", accent6: "8B97AB", hlink: "46C8FF", folHlink: "8B97AB" },
};
const HEX = THEME.colors;
const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE"; // 13.33 x 7.5 in
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
pres.title = "OrbitShield";
const C = pres.SchemeColor;
const W = 13.33;

pres.defineSlideMaster({
  title: "TITLE", background: { color: HEX.dk1 },
  objects: [{ placeholder: { options: { name: "title", type: "title", x: 0.8, y: 2.3, w: 11.7, h: 1.4, fontSize: 54, bold: true,
    color: C.background1, valign: "bottom", align: "left" }, text: "" } },
  { placeholder: { options: { name: "body", type: "body", x: 0.8, y: 3.8, w: 11.7, h: 1.6, fontSize: 22, color: C.background2,
    valign: "top" }, text: "" } }],
});
pres.defineSlideMaster({
  title: "CONTENT", background: { color: HEX.dk1 },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.6, y: 0.4, w: 12.1, h: 0.9, fontSize: 36, bold: true,
      color: C.background1, valign: "middle" }, text: "" } },
    { text: { text: "OrbitShield · AICUXORA 2027 · Space Technology PS1", options: { x: 0.6, y: 7.0, w: 8, h: 0.3,
      fontSize: 10, color: C.accent6 } } },
  ],
  slideNumber: { x: 12.2, y: 7.0, w: 0.5, h: 0.3, fontSize: 10, color: C.accent6, align: "right" },
});

const sci = (v, d = 1) => v.toExponential(d).replace("e-", "e−");
const oneIn = (pc) => `1 in ${Number((1 / pc).toPrecision(2)).toLocaleString("en-US")}`;

function stat(slide, x, y, w, value, label, color, name) {
  slide.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h: 1.9, rectRadius: 0.12, fill: { color: C.text2 },
    line: { type: "none" }, objectName: `${name} card` });
  slide.addText(value, { x: x + 0.25, y: y + 0.2, w: w - 0.5, h: 0.9, fontSize: 40, bold: true, color, margin: 0,
    isTextBox: true, objectName: `${name} value`, fit: "shrink" });
  slide.addText(label, { x: x + 0.25, y: y + 1.1, w: w - 0.5, h: 0.65, fontSize: 14, color: C.background2, margin: 0,
    valign: "top", isTextBox: true, objectName: `${name} label` });
}

function bullets(slide, items, opts) {
  slide.addText(items.map((t, i) => ({ text: t, options: { bullet: true, breakLine: i < items.length - 1 } })),
    { fontSize: 16, color: C.background1, paraSpaceAfter: 8, valign: "top", isTextBox: true, ...opts });
}

// 1. Title
pres.addSection({ title: "Opening" });
let s = pres.addSlide({ masterName: "TITLE", sectionTitle: "Opening" });
s.addText("OrbitShield", { placeholder: "title" });
s.addText([{ text: "Predict the collision. Price the dodge.", options: { bold: true, color: C.accent1, breakLine: true } },
  { text: "Space debris collision prediction and avoidance for one protected satellite · Mani & teammate" }],
{ placeholder: "body" });
s.addShape(pres.shapes.OVAL, { x: 10.3, y: 0.6, w: 2.2, h: 2.2, fill: { type: "none" }, line: { color: C.accent2, width: 2 },
  objectName: "orbit ring" });
s.addShape(pres.shapes.OVAL, { x: 11.25, y: 1.55, w: 0.3, h: 0.3, fill: { color: C.accent4 }, line: { type: "none" },
  objectName: "planet" });
s.addShape(pres.shapes.OVAL, { x: 12.3, y: 1.0, w: 0.18, h: 0.18, fill: { color: C.accent5 }, line: { type: "none" },
  objectName: "debris" });
s.addNotes("Open with the one-line pitch: OrbitShield protects a chosen satellite. It predicts close approaches days ahead, computes the real collision probability with its uncertainty, and recommends the cheapest safe avoidance burn.");

// 2. Problem
pres.addSection({ title: "Problem and solution" });
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Problem and solution" });
s.addText("Orbit is crowded, and miss distance alone misleads", { placeholder: "title" });
stat(s, 0.6, 1.7, 3.8, bench.catalog.objects.toLocaleString("en-US"), "tracked objects in today's public catalog (Space-Track)", C.accent2, "catalog");
stat(s, 4.75, 1.7, 3.8, String(bench.screen.events), "close approaches within 5 km of Cartosat-3 in one week", C.accent1, "events");
stat(s, 8.9, 1.7, 3.8, "2009", "Iridium 33 and Cosmos 2251 collide: the first accidental collision of two intact satellites", C.accent5, "iridium");
bullets(s, [
  "Operators get many alerts; most are harmless, a few are not. Ranking them needs a probability, not a distance.",
  "Public TLE data has km-level errors and no covariance, so the uncertainty has to be modelled.",
  "A good answer is a decision: burn or not, when, which way, how much fuel, and is the new orbit safe?",
], { x: 0.6, y: 4.0, w: 12.1, h: 2.7 });
s.addNotes("The numbers come from our own run on the current Space-Track catalogue snapshot.");

// 3. Solution pipeline
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Problem and solution" });
s.addText("One pipeline, from raw TLEs to a verified burn", { placeholder: "title" });
const steps = [
  ["Ingest", "Space-Track / CelesTrak TLEs, cached, offline snapshot"],
  ["Propagate", "Vectorised SGP4, TEME → Earth-fixed"],
  ["Screen", "7 days at 60 s, refined to the exact closest approach"],
  ["Uncertainty", "Covariance from TLE age, calibrated on real data"],
  ["Probability", "Foster 2D Pc, Monte Carlo cross-check, confidence"],
  ["Avoid", "Smallest burn that meets Pc ≤ 1e−6, then re-screen"],
];
steps.forEach(([h, d], i) => {
  const x = 0.6 + i * 2.05;
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y: 1.9, w: 1.85, h: 2.9, rectRadius: 0.12, fill: { color: C.text2 },
    line: { type: "none" }, objectName: `step ${i + 1} card` });
  s.addShape(pres.shapes.OVAL, { x: x + 0.62, y: 2.1, w: 0.6, h: 0.6, fill: { color: i === 5 ? C.accent3 : C.accent2 },
    line: { type: "none" }, objectName: `step ${i + 1} dot` });
  s.addText(String(i + 1), { x: x + 0.62, y: 2.1, w: 0.6, h: 0.6, fontSize: 18, bold: true, color: C.text1, align: "center",
    valign: "middle", margin: 0, isTextBox: true, objectName: `step ${i + 1} number` });
  s.addText(h, { x: x + 0.12, y: 2.9, w: 1.61, h: 0.5, fontSize: 18, bold: true, color: C.background1, align: "center",
    margin: 0, isTextBox: true, objectName: `step ${i + 1} name` });
  s.addText(d, { x: x + 0.12, y: 3.45, w: 1.61, h: 1.75, fontSize: 14, color: C.background2, align: "center", valign: "top",
    margin: 0, isTextBox: true, objectName: `step ${i + 1} text` });
});
s.addText("Shown on a 3D mission-control dashboard: CesiumJS globe, ranked alerts, encounter view, manoeuvre planner.",
  { x: 0.6, y: 5.2, w: 12.1, h: 0.6, fontSize: 16, italic: true, color: C.accent4, isTextBox: true });
s.addNotes("Mani's engine does steps 1 to 6 in Python; the browser dashboard shows the results through a small REST API.");

// 4. Small miss != high risk
pres.addSection({ title: "What it shows" });
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "What it shows" });
s.addText("Same 0.20 km miss, 100 times different risk", { placeholder: "title" });
const col = (x, title, c, color, note, name) => {
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y: 1.6, w: 5.9, h: 4.6, rectRadius: 0.12, fill: { color: C.text2 },
    line: { type: "none" }, objectName: `${name} card` });
  s.addText(title, { x: x + 0.35, y: 1.8, w: 5.2, h: 0.5, fontSize: 20, bold: true, color: C.background1, margin: 0,
    isTextBox: true, objectName: `${name} title` });
  s.addText(c.risk_level, { x: x + 0.35, y: 2.45, w: 5.2, h: 0.9, fontSize: 48, bold: true, color, margin: 0, isTextBox: true,
    objectName: `${name} level` });
  s.addText([
    { text: `Collision probability ${sci(c.pc)} (${oneIn(c.pc)})`, options: { breakLine: true } },
    { text: `Miss ${c.miss_distance_km.toFixed(2)} km · uncertainty ${c.encounter_plane.sigma_major_km.toFixed(1)} km (1σ)`, options: { breakLine: true } },
    { text: `Confidence ${c.confidence.toFixed(2)}` },
  ], { x: x + 0.35, y: 3.45, w: 5.2, h: 1.3, fontSize: 16, color: C.background1, margin: 0, valign: "top", paraSpaceAfter: 4,
    isTextBox: true, objectName: `${name} facts` });
  s.addText(note, { x: x + 0.35, y: 4.85, w: 5.2, h: 1.2, fontSize: 14, italic: true, color: C.background2, margin: 0,
    valign: "top", isTextBox: true, objectName: `${name} note` });
};
col(0.6, "Fresh tracking data (TLEs ~1.5 days old)", synC, C.accent1, "Tight uncertainty overlaps the 20 m collision zone: burn recommended.", "fresh");
col(6.8, "Same geometry, data 7 days older", decC, C.accent4, "The ellipse spreads the probability thin. Low confidence: wait for fresher tracking, don't trust the low number.", "stale");
s.addNotes("This is the judges' 'why' moment: a small miss is not automatically high risk, and a low Pc from old data is not automatically safe. Confidence tells them apart. The threat object is synthetic (SYNTHETIC DEBRIS (DEMO)), placed among the real catalogue for the demo.");

// 5. Cheapest safe dodge
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "What it shows" });
s.addText("The cheapest burn that is actually safe", { placeholder: "title" });
const opts = plan.options.filter((o) => o.pc_after > 1e-12);
s.addChart(pres.charts.SCATTER, [
  { name: "Δv (m/s)", values: opts.map((o) => Math.abs(o.delta_v_ms)) },
  { name: "Pc after the burn", values: opts.map((o) => o.pc_after) },
], {
  x: 0.6, y: 1.5, w: 7.2, h: 5.2, objectName: "fuel vs risk chart",
  valAxisLogScaleBase: 10, valAxisMinVal: 1e-12, valAxisMaxVal: 1e-3, valAxisCrossesAt: 1e-12,
  showTitle: true, title: "Fuel vs risk: every option searched", titleColor: HEX.lt1, titleFontSize: 14, titleFontFace: "+mn-lt",
  chartColors: [HEX.accent2], lineSize: 0, lineDataSymbolSize: 8, showLegend: false,
  catAxisTitle: "|Δv| (m/s)", showCatAxisTitle: true, valAxisTitle: "Pc after burn (log)", showValAxisTitle: true,
  catAxisLabelColor: HEX.lt2, valAxisLabelColor: HEX.lt2, catAxisTitleColor: HEX.lt2, valAxisTitleColor: HEX.lt2,
  catAxisLabelFontFace: "+mn-lt", valAxisLabelFontFace: "+mn-lt", catAxisLabelFontSize: 11, valAxisLabelFontSize: 11,
  valAxisLabelFormatCode: "0E+0", valGridLine: { color: HEX.dk2, size: 1 }, catGridLine: { style: "none" },
});
const r = plan.recommended;
stat(s, 8.2, 1.5, 4.5, `${Math.abs(r.delta_v_ms).toFixed(4)} m/s`, `${r.direction} burn, ${r.hours_before_tca.toFixed(1)} h before closest approach`, C.accent3, "burn");
stat(s, 8.2, 3.6, 4.5, `${sci(plan.pc_before)} → ${sci(r.pc_after)}`, `collision probability; miss ${synC.miss_distance_km.toFixed(2)} → ${r.miss_distance_after_km.toFixed(2)} km`, C.accent2, "pc");
s.addText(`Re-screened: 0 new high-risk conjunctions · altitude change ${plan.constraints.altitude_change_km.toFixed(2)} km · total ${plan.total_delta_v_ms.toFixed(4)} m/s with the return burn`,
  { x: 8.2, y: 5.7, w: 4.5, h: 1.0, fontSize: 14, color: C.background2, valign: "top", margin: 0, isTextBox: true });
s.addNotes("The planner searches burn time, direction and size, picks the smallest burn that meets the 1e-6 target, then re-screens the new orbit against the whole catalogue so the dodge does not create a new conflict.");

// 6. Validation: Iridium replay
pres.addSection({ title: "Proof" });
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Proof" });
s.addText("Iridium–Cosmos 2009: flagged 3 days ahead", { placeholder: "title" });
s.addChart(pres.charts.BAR, [{ name: "Pc", labels: ["T−3 days", "T−2 days", "T−1 day", "T−12 h"], values: iridium.map((c) => c.pc) }], {
  x: 0.6, y: 1.5, w: 7.2, h: 5.2, objectName: "iridium replay chart", barDir: "col",
  valAxisLogScaleBase: 10, valAxisMinVal: 1e-7, valAxisMaxVal: 1e-2, valAxisCrossesAt: 1e-7,
  showTitle: true, title: "Pc from the public TLEs available at each time", titleColor: HEX.lt1, titleFontSize: 14, titleFontFace: "+mn-lt",
  chartColors: iridium.map((c) => (c.risk_level === "HIGH" ? HEX.accent1 : HEX.accent4)), showLegend: false,
  showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0.0E+0", dataLabelColor: HEX.lt1, dataLabelFontSize: 12,
  dataLabelFontFace: "+mn-lt",
  catAxisLabelColor: HEX.lt2, valAxisLabelColor: HEX.lt2, catAxisLabelFontFace: "+mn-lt", valAxisLabelFontFace: "+mn-lt",
  catAxisLabelFontSize: 12, valAxisLabelFontSize: 11, valAxisLabelFormatCode: "0E+0",
  valGridLine: { color: HEX.dk2, size: 1 }, catGridLine: { style: "none" },
});
bullets(s, [
  `Predicted closest approach within 0.25 s of the real 16:56 UTC collision, every time.`,
  `HIGH risk (orange) at T−3 d and T−1 d; a burn under 1 cm/s each time.`,
  `Honest limit: TLE-only predictions said 0.58–1.04 km miss; the real miss was ~0. Reliable warnings need better data or a more cautious covariance.`,
], { x: 8.2, y: 1.6, w: 4.5, h: 5.0 });
s.addNotes("Data: Space-Track's archived element sets for NORAD 24946 and 22675, using only what was available at each analysis time. Details in notebooks/mani/iridium_replay.md.");

// 7. Numbers
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Proof" });
s.addText("Fast enough to run every orbit, checked against NASA", { placeholder: "title" });
const worst = Math.max(...bench.pc_vs_mc.map((x) => x.log10_diff));
stat(s, 0.6, 1.7, 5.9, `${Math.round(bench.screen.seconds)} s`, `full 7-day screen of Cartosat-3 against all ${bench.catalog.objects.toLocaleString("en-US")} objects, with Pc and Monte Carlo (one laptop)`, C.accent2, "speed");
stat(s, 6.8, 1.7, 5.9, "12 / 12", "NASA CARA Foster-2D Pc test cases pass", C.accent3, "cara");
stat(s, 0.6, 4.0, 5.9, `≤ ${worst.toFixed(2)}`, `orders of magnitude between our Pc formula and Monte Carlo, over ${bench.pc_vs_mc.length} events`, C.accent4, "mc");
stat(s, 6.8, 4.0, 5.9, `${bench.plan.seconds} s`, `to plan a burn, ${bench.plan.options} options searched and the new orbit re-screened`, C.accent1, "plan");
s.addNotes(`Source: benchmarks/results.md (python benchmarks/run_benchmarks.py). Machine: ${bench.machine}.`);

// 8. Limits and next
pres.addSection({ title: "Close" });
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Close" });
s.addText("What it can't do yet, and what's next", { placeholder: "title" });
const box = (x, title, items, color, name) => {
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y: 1.6, w: 5.9, h: 3.6, rectRadius: 0.12, fill: { color: C.text2 },
    line: { type: "none" }, objectName: `${name} card` });
  s.addText(title, { x: x + 0.35, y: 1.8, w: 5.2, h: 0.5, fontSize: 20, bold: true, color, margin: 0, isTextBox: true,
    objectName: `${name} title` });
  bullets(s, items, { x: x + 0.35, y: 2.45, w: 5.2, h: 2.6, margin: 0, objectName: `${name} list` });
};
box(0.6, "Limits we state openly", [
  "TLEs are km-accurate with no covariance; NASA CARA says TLEs alone are not enough for real decisions.",
  "Our covariance is calibrated on 2026 data and too confident for 2009 TLEs.",
  "One protected satellite; one hard-body radius; impulsive burns only.",
], C.accent1, "limits");
box(6.8, "Next", [
  "Plug in operator ephemerides and conjunction data messages with real covariance.",
  "Cautious covariance for old or unvalidated sources, and a minimum-miss rule in the planner.",
  "Fleet mode for ISRO's constellations; a deployed link for operators.",
], C.accent3, "next");
s.addNotes("teammate answers: limitations and what we would build next.");

// 9. Close
s = pres.addSlide({ masterName: "TITLE", sectionTitle: "Close" });
s.addText("OrbitShield", { placeholder: "title" });
s.addText([{ text: "Find the threat days ahead. Know how sure we are. Dodge for centimetres per second.", options: { color: C.accent1, bold: true, breakLine: true } },
  { text: "Mani (engine) · teammate (product and demo) · Thank you" }], { placeholder: "body" });
s.addNotes("Close and invite questions. Judge Q&A owners are in PROJECT_CONTEXT.md Section 16.");

const OUT = path.join(__dirname, "OrbitShield_pitch.pptx");
pres.writeFile({ fileName: OUT }).then(async () => {
  const skill = process.env.PPTX_SKILL;
  if (skill) await require(path.join(skill, "scripts", "apply_theme.js")).applyTheme(OUT, THEME);
  console.log("wrote", OUT);
});
