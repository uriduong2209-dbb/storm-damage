// Build the storytelling presentation: slides/storm-damage-slides.pptx and .pdf
// Run from the repository root:  node slides/build-slides.js   (add --no-pdf to skip the PDF)
// PDF export uses PowerPoint on Windows, or LibreOffice on other platforms.
// Model results are read from figures/final-results.csv, final-subgroups.csv and
// final-calibration.csv (written by analysis/06_evaluate.py). Data and EDA figures
// come from data_processed/cleaning_log.txt and figures/eda_tables.txt (copied below).
const fs = require("fs");
const path = require("path");
const pptxgen = require("pptxgenjs");

const ROOT = path.resolve(__dirname, "..");
const OUT = path.join(__dirname, "storm-damage-slides.pptx");

// ---------- read CSVs ----------
function parseCSV(file) {
  const text = fs.readFileSync(path.join(ROOT, "figures", file), "utf8").trim();
  const split = (line) => {
    const cells = []; let cur = ""; let q = false;
    for (const ch of line) {
      if (ch === '"') q = !q;
      else if (ch === "," && !q) { cells.push(cur); cur = ""; }
      else cur += ch;
    }
    cells.push(cur); return cells;
  };
  const [head, ...rows] = text.split(/\r?\n/).map(split);
  return rows.map((r) => Object.fromEntries(head.map((h, i) => [h, r[i]])));
}
const results = parseCSV("final-results.csv");
const R = (scenario, model) => results.find((r) => r.scenario === scenario && r.model === model);
const subgroups = parseCSV("final-subgroups.csv").filter((r) => r.field === "event_type" && r.model === "random_forest");
const SG = (g) => subgroups.find((r) => r.group === g);
const calib = parseCSV("final-calibration.csv").filter((r) => r.model === "random_forest");

const pct = (x, d = 1) => (100 * Number(x)).toFixed(d) + "%";
const num = (x) => Number(x).toLocaleString("en-US");

// ---------- data / EDA facts (from cleaning_log.txt and eda_tables.txt) ----------
const DATA = { raw: 965331, kept: 924753, dropped: 40578, known: 746251, serious: 26841,
  blank: 178502, zero: 540804 };
const EF = [["EF0", 6.9], ["EF1", 37.2], ["EF2", 73.0], ["EF3", 83.2], ["EF4", 81.7], ["EF5", 90.9]];
// Training CART leaves for tornadoes (figures/cart_rules.txt): serious share by duration
const CART = [["Under 2 min", 8.7], ["2-5 min", 23.5], ["5-16 min", 40.6], ["Over 16 min", 59.9]];
// West hold-out diagnostic (wildfire): from the per-type check of west_holdout scores
const WEST_FIRE = { serious: 179, baseline: 179, forest: 107, otherGain: 68 };

// ---------- theme ----------
const C = { paper: "172826", ink: "F4F1E7", gold: "EFBB88", muted: "BFCBC2", line: "50675B",
  card: "1F3431", sage: "7FA68E" };
const HEAD = "Cambria", BODY = "Calibri";

const pres = new pptxgen();
pres.layout = "LAYOUT_16x9"; // 10 x 5.625 in
pres.title = "Which storm reports should inspectors visit first?";
pres.author = "Duong Hue Linh, Zhang Yakun, Nguyen Le Quynh Nhu";
pres.theme = { headFontFace: HEAD, bodyFontFace: BODY };

pres.defineSlideMaster({
  title: "STORY",
  background: { color: C.paper },
  objects: [
    { text: { text: "42.510  ·  Storm-damage triage  ·  LS02 Group 1",
      options: { x: 0.5, y: 0.18, w: 6, h: 0.3, fontFace: BODY, fontSize: 10, color: C.muted, margin: 0 } } },
    { placeholder: { options: { name: "title", type: "title", x: 0.5, y: 0.5, w: 9, h: 0.85,
      fontFace: HEAD, fontSize: 26, color: C.ink, align: "left", valign: "top", margin: 0 }, text: "" } },
  ],
  slideNumber: { x: 9.1, y: 5.22, w: 0.4, h: 0.25, fontFace: BODY, fontSize: 10, color: C.muted, align: "right" },
});

let n = 0;
function newSlide(section, title, speaker) {
  n += 1;
  const s = pres.addSlide({ masterName: "STORY", sectionTitle: section });
  s.addText(title, { placeholder: "title" });
  s.addText(speaker, { x: 0.5, y: 5.22, w: 5, h: 0.25, fontFace: BODY, fontSize: 10, color: C.muted, margin: 0, isTextBox: true });
  return s;
}
function txt(s, text, o) {
  s.addText(text, Object.assign({ fontFace: BODY, fontSize: 14, color: C.ink, margin: 0, valign: "top", isTextBox: true }, o));
}
function card(s, x, y, w, h, name) {
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, fill: { color: C.card }, line: { color: C.line, width: 0.75 }, rectRadius: 0.08, objectName: name });
}
// Horizontal bar with optional 95% whiskers, on a 0..max scale
function hbar(s, { x, y, w, h, value, lo, hi, max, color, label, valueText }) {
  txt(s, label, { x, y: y - 0.02, w: 1.9, h: h + 0.04, fontSize: 14, valign: "middle" });
  const bx = x + 2.0, scale = w / max;
  s.addShape(pres.shapes.RECTANGLE, { x: bx, y, w: Math.max(0.02, value * scale), h, fill: { color }, line: { color, width: 0 } });
  if (lo != null) {
    const cy = y + h / 2;
    s.addShape(pres.shapes.LINE, { x: bx + lo * scale, y: cy, w: (hi - lo) * scale, h: 0, line: { color: C.ink, width: 1.5 } });
    for (const v of [lo, hi]) s.addShape(pres.shapes.LINE, { x: bx + v * scale, y: cy - 0.09, w: 0, h: 0.18, line: { color: C.ink, width: 1.5 } });
  }
  txt(s, valueText, { x: bx + (hi != null ? hi : value) * scale + 0.12, y: y - 0.02, w: 2.6, h: h + 0.04, fontSize: 14, valign: "middle" });
}

// Cover uses the existing deck palette and typography; analytical slides follow unchanged.
pres.addSection({ title: "Cover" });
{
  const s = pres.addSlide({ sectionTitle: "Cover" });
  s.background = { color: C.paper };
  txt(s, "42.510 Statistical Learning for Data Science", {
    x: 0.65, y: 0.55, w: 8.7, h: 0.35, fontSize: 14, color: C.muted,
  });
  txt(s, "Storm Damage Triage", {
    x: 0.65, y: 1.45, w: 8.7, h: 0.8, fontFace: HEAD, fontSize: 42,
    color: C.gold, objectName: "Title",
  });
  txt(s, "Which storm reports should inspectors visit first?", {
    x: 0.65, y: 2.45, w: 8.7, h: 0.6, fontSize: 24, objectName: "Subtitle",
  });
  txt(s, "US storm events, 2010-2024", {
    x: 0.65, y: 3.25, w: 8.7, h: 0.35, fontSize: 16, color: C.muted,
  });
  txt(s, "Duong Hue Linh (1011370)\nZhang Yakun (1011371)\nNguyen Le Quynh Nhu (1011367)", {
    x: 0.65, y: 4.05, w: 7.1, h: 0.85, fontSize: 15,
  });
  txt(s, "LS02 Group 1", {
    x: 7.7, y: 4.85, w: 1.65, h: 0.3, fontSize: 13, color: C.muted, align: "right",
  });
  s.addNotes("About 15 seconds. Introduce the team and our question: how should emergency managers prioritise storm reports when inspectors can visit only a small share? Then move directly to the inspection-budget example. Sources: Project_Proposal_5.2.pdf for the research question; report/storm-damage-report.tex for the current author list. The team must confirm the roster change separately before submission.");
}

// ======================= ACT 1: Linh =======================
pres.addSection({ title: "Act 1: The problem and the data" });

// 1. Hook
{
  const s = newSlide("Act 1: The problem and the data", "300 storm reports, 15 inspections: which first?", "Duong Hue Linh");
  // 300 dots, 15 highlighted
  const cols = 20, rows = 15, d = 0.13, gap = 0.055, x0 = 0.55, y0 = 1.65;
  const pick = new Set([7, 23, 41, 58, 66, 90, 112, 131, 150, 177, 199, 214, 238, 261, 287]);
  for (let i = 0; i < cols * rows; i++) {
    const r = Math.floor(i / cols), c = i % cols, on = pick.has(i);
    s.addShape(pres.shapes.OVAL, { x: x0 + c * (d + gap), y: y0 + r * (d + gap), w: d, h: d,
      fill: { color: on ? C.gold : C.line }, line: { color: on ? C.gold : C.line, width: 0 } });
  }
  txt(s, "15 of 300", { x: 5.0, y: 1.6, w: 4.5, h: 0.8, fontFace: HEAD, fontSize: 44, color: C.gold });
  txt(s, [
    { text: "After a night of storms, a county emergency office has 300 damage reports and inspectors for 15 visits: 5 in every 100.", options: { breakLine: true } },
    { text: " ", options: { breakLine: true, fontSize: 8 } },
    { text: "Can the basic facts in a storm report show which storms caused at least $100,000 of property damage, so inspectors go there first?" },
  ], { x: 5.0, y: 2.55, w: 4.5, h: 2.0, fontSize: 16 });
  s.addNotes("About 1 minute. Picture a county emergency office after a night of storms: 300 damage reports and inspectors for only 15 visits, 5 in every 100. Somewhere in the pile are the serious cases, $100,000 or more in 2024 dollars. Our question: can the basic facts in a storm report help the office choose which 15 to visit first?");
}

// 2. Data pipeline
{
  const s = newSlide("Act 1: The problem and the data", "From 965,331 raw reports to one clean table", "Duong Hue Linh");
  const steps = [
    ["965,331", "storm reports", "NOAA, 2010-2024"],
    ["924,753", "in the 50 states + DC", "40,578 marine / territory removed"],
    ["746,251", "damage recorded", "178,502 left blank"],
    ["26,841", "serious (3.6%)", "≥ $100,000 in 2024 dollars"],
  ];
  steps.forEach(([big, what, note], i) => {
    const x = 0.5 + i * 2.3;
    card(s, x, 1.6, 2.05, 1.75, `step${i + 1}`);
    txt(s, big, { x: x + 0.15, y: 1.75, w: 1.8, h: 0.55, fontFace: HEAD, fontSize: 26, color: i === 3 ? C.gold : C.ink });
    txt(s, what, { x: x + 0.15, y: 2.33, w: 1.8, h: 0.4, fontSize: 14 });
    txt(s, note, { x: x + 0.15, y: 2.78, w: 1.8, h: 0.5, fontSize: 11, color: C.muted });
    if (i < 3) txt(s, "›", { x: x + 2.06, y: 2.2, w: 0.22, h: 0.4, fontSize: 24, color: C.muted, align: "center", valign: "middle" });
  });
  card(s, 0.5, 3.65, 9.0, 1.3, "cpi-example");
  txt(s, "Making years comparable", { x: 0.7, y: 3.78, w: 3, h: 0.3, fontSize: 13, color: C.muted });
  txt(s, [
    { text: "California wind, 2010: \"70.00K\"  →  $70,000  →  ", options: {} },
    { text: "$100,694 in 2024 dollars", options: { color: C.gold, bold: true } },
    { text: "  →  serious", options: {} },
  ], { x: 0.7, y: 4.1, w: 8.6, h: 0.38, fontSize: 15 });
  txt(s, "One row per storm event; county population from the Census; dollars adjusted with CPI-U.", { x: 0.7, y: 4.5, w: 8.6, h: 0.35, fontSize: 12, color: C.muted });
  s.addNotes("About 1.5 minutes. We used the US weather agency's public storm records, 2010 to 2024. We kept the 50 states and DC, turned damage text like '70.00K' into dollars, and adjusted for inflation so every storm is measured in 2024 dollars: $70,000 in 2010 is $100,694 today, so it counts as serious. Census population was added as a measure of how much property was nearby. In the end 26,841 storms, 3.6% of those with a damage figure, were serious: needles in a haystack.");
}

// 3. Two traps
{
  const s = newSlide("Act 1: The problem and the data", "Two traps in the data: blank damage and EF rating", "Duong Hue Linh");
  card(s, 0.5, 1.55, 4.3, 3.4, "trap-blank");
  txt(s, "Trap 1: a blank is not zero", { x: 0.7, y: 1.7, w: 4, h: 0.35, fontFace: HEAD, fontSize: 18, color: C.gold });
  txt(s, "1 in 5", { x: 0.7, y: 2.15, w: 4, h: 0.6, fontFace: HEAD, fontSize: 36 });
  txt(s, `reports leave damage blank (${num(DATA.blank)}).`, { x: 0.7, y: 2.8, w: 3.9, h: 0.35, fontSize: 14 });
  txt(s, [
    { text: "It depends on who reports: the typical office leaves 8% blank, the worst 10% of offices over 45%, one office 94%.", options: { breakLine: true } },
    { text: " ", options: { breakLine: true, fontSize: 6 } },
    { text: "So we never guessed: blanks were left out, then re-tested as $0." },
  ], { x: 0.7, y: 3.25, w: 3.9, h: 1.6, fontSize: 13, color: C.muted });

  card(s, 5.1, 1.55, 4.4, 3.4, "trap-ef");
  txt(s, "Trap 2: rated from the damage", { x: 5.3, y: 1.7, w: 4.1, h: 0.35, fontFace: HEAD, fontSize: 18, color: C.gold });
  txt(s, "Share serious, by EF rating (training years)", { x: 5.3, y: 2.08, w: 4.1, h: 0.3, fontSize: 11, color: C.muted });
  s.addChart(pres.charts.BAR, [{ name: "Serious %", labels: EF.map((e) => e[0]), values: EF.map((e) => e[1]) }], {
    x: 5.2, y: 2.35, w: 4.2, h: 1.95, barDir: "col", chartColors: [C.gold], showValue: true, dataLabelFormatCode: "0\"%\"",
    dataLabelColor: C.ink, dataLabelFontSize: 10, dataLabelFontFace: BODY, dataLabelPosition: "outEnd",
    catAxisLabelColor: C.muted, catAxisLabelFontSize: 11, catAxisLabelFontFace: BODY, valAxisHidden: true,
    valGridLine: { style: "none" }, catGridLine: { style: "none" }, catAxisLineShow: false, showLegend: false, valAxisMaxVal: 110,
  });
  txt(s, "Experts rate tornadoes after inspecting the damage, so we left EF out.", { x: 5.3, y: 4.35, w: 4.1, h: 0.5, fontSize: 13, color: C.muted });
  s.addNotes("About 1 minute. Two traps. First, one report in five has an empty damage box, and how often depends on the office: a typical office leaves 8% blank, one leaves 94%. An empty box is not proof of no damage, so the main analysis leaves blanks out and we re-test with blanks counted as $0. Second, tornadoes get an EF strength rating, but experts assign it after surveying the damage. EF2 tornadoes are serious 73% of the time: using it would be like predicting an exam score from the grade already written on the paper. We left it out. Yakun will explain how the models choose which reports to visit.");
}

// ======================= ACT 2: Yakun =======================
pres.addSection({ title: "Act 2: The contest" });

// 4. How it works
{
  const s = newSlide("Act 2: The contest", "How a storm report gets on the inspection shortlist", "Zhang Yakun");
  const flow = [
    ["1  Read the report", "type, place, season, hour, duration, strength, population"],
    ["2  Give a risk score", "estimated chance of serious damage, 0 to 1"],
    ["3  Sort all storms", "highest score first"],
    ["4  Visit the top 5%", "count the serious storms reached"],
  ];
  flow.forEach(([t, d], i) => {
    const x = 0.5 + i * 2.3;
    card(s, x, 1.45, 2.05, 1.2, `flow${i + 1}`);
    txt(s, t, { x: x + 0.15, y: 1.55, w: 1.8, h: 0.35, fontSize: 15, bold: true, color: i === 3 ? C.gold : C.ink });
    txt(s, d, { x: x + 0.15, y: 1.93, w: 1.8, h: 0.65, fontSize: 12, color: C.muted });
    if (i < 3) txt(s, "›", { x: x + 2.06, y: 1.85, w: 0.22, h: 0.4, fontSize: 24, color: C.muted, align: "center", valign: "middle" });
  });
  const prev = R("main", "baseline");
  txt(s, [
    { text: "Why not accuracy? ", options: { bold: true, color: C.gold } },
    { text: `Only ${pct(prev.prevalence)} of 2022-2024 storms were serious, so saying "never serious" is ${pct(1 - prev.prevalence, 0)} accurate and useless. We count the serious storms that a fixed number of visits reaches.` },
  ], { x: 0.5, y: 2.78, w: 9, h: 0.5, fontSize: 13 });
  txt(s, "A fair test: learn from the past, predict the future", { x: 0.5, y: 3.38, w: 9, h: 0.35, fontFace: HEAD, fontSize: 17 });
  const tl = [["2010-2019", "train", 4.5, C.line], ["2020-21", "tune settings", 1.8, C.sage], ["2022-2024", "final test, used once", 2.7, C.gold]];
  let x = 0.5;
  for (const [yrs, what, w, col] of tl) {
    s.addShape(pres.shapes.RECTANGLE, { x, y: 3.78, w: w - 0.05, h: 0.42, fill: { color: col }, line: { color: col, width: 0 } });
    txt(s, yrs, { x: x + 0.1, y: 3.82, w: w - 0.2, h: 0.34, fontSize: 13, bold: true, color: col === C.gold ? C.paper : C.ink, valign: "middle" });
    txt(s, what, { x, y: 4.25, w, h: 0.28, fontSize: 12, color: C.muted });
    x += w;
  }
  txt(s, "Tuning: we tried several Lasso penalties and forest tree depths / leaf sizes, and kept the version that found the most serious storms in 2020-21. The test years were never used to choose.",
    { x: 0.5, y: 4.6, w: 9, h: 0.5, fontSize: 12, color: C.muted });
  s.addNotes("About 1.5 minutes. Every method does the same four things: read the facts on a report, give it a risk score (its estimated chance of serious damage), sort all storms by score, and send inspectors to the top 5%. We then count how many truly serious storms were reached. Why not accuracy? Only about 3 storms in 100 are serious, so a model that always says 'not serious' is 97% accurate and finds nothing; counting serious storms found with a fixed budget matches the real decision. To keep it fair, every method learns from 2010-2019, its settings are chosen on 2020-21, and it is tested once on 2022-2024 storms it has never seen. Tuning means trying a few settings (for the Lasso, how hard it pushes unhelpful facts to zero; for the forest, how deep each tree grows and how many storms each final leaf must hold) and keeping the one that found the most serious storms in 2020-21. No damage figures or survey-based ratings are used as inputs.");
}

// 5. Three ranking methods
{
  const s = newSlide("Act 2: The contest", "Three ways to rank storm reports", "Zhang Yakun");
  const adv = [
    ["Simple rule", "Looks only at storm type: \"26% of tornadoes were serious, so every tornado scores 0.26.\""],
    ["Lasso", "A points system: each fact adds or removes points; facts that do not help get zero."],
    ["Random forest", "100 decision trees ask yes/no questions and vote; can spot combinations."],
  ];
  adv.forEach(([t, d], i) => {
    const y = 1.55 + i * 1.12;
    card(s, 0.5, y, 4.3, 0.98, `adviser${i + 1}`);
    txt(s, t, { x: 0.7, y: y + 0.1, w: 3.9, h: 0.3, fontSize: 16, bold: true, color: i === 2 ? C.gold : C.ink });
    txt(s, d, { x: 0.7, y: y + 0.42, w: 3.95, h: 0.52, fontSize: 12, color: C.muted });
  });
  card(s, 5.1, 1.55, 4.4, 3.22, "tree-example");
  txt(s, "One small tree: tornado duration", { x: 5.3, y: 1.68, w: 4.1, h: 0.3, fontFace: HEAD, fontSize: 16, color: C.gold });
  txt(s, "Share of training tornadoes that were serious", { x: 5.3, y: 2.0, w: 4.1, h: 0.3, fontSize: 11, color: C.muted });
  CART.forEach(([lab, v], i) => {
    hbar(s, { x: 5.3, y: 2.4 + i * 0.5, w: 1.55, h: 0.28, value: v, max: 65, color: i === 3 ? C.gold : C.sage, label: lab, valueText: v.toFixed(1) + "%" });
  });
  txt(s, "A ranking pattern, not a cause: duration goes with tornado size and path.", { x: 5.3, y: 4.35, w: 4.05, h: 0.4, fontSize: 11, color: C.muted });
  s.addNotes("About 1.5 minutes. Three ranking methods. The simple rule looks only at storm type. The Lasso is a points system: tornado, long duration or a big town add points, and facts that do not help are set to zero. The random forest is 100 decision trees voting; each asks yes/no questions. Example from a small readable tree: among training tornadoes, those under 2 minutes were serious 9% of the time, those over 16 minutes 60%. This is association, not cause: duration goes together with tornado size and path length, so it helps rank, but it does not explain why damage happens. Settings were chosen by how many serious storms each version found in its top 5% on 2020-21: Lasso C = 1, forest depth 24 with at least 10 storms per leaf.");
}

// 6. Main result
{
  const s = newSlide("Act 2: The contest", `Same visits: the forest found ${num(R("main", "random_forest").hits - R("main", "baseline").hits)} more serious storms`, "Zhang Yakun");
  const f = R("main", "random_forest"), b = R("main", "baseline"), l = R("main", "lasso");
  txt(s, `Share of the ${num(f.positives)} serious storms in 2022-2024 reached by ${num(f.shortlist)} visits (top 5%), with 95% intervals`, { x: 0.5, y: 1.5, w: 9, h: 0.3, fontSize: 12, color: C.muted });
  const rows = [["Random visits", 0.05, null, null, C.line, "about 5%"], ["Simple rule", +b.recall_top5, +b.recall_top5_lo, +b.recall_top5_hi, C.sage, `${pct(b.recall_top5)}  (${num(b.hits)})`],
    ["Lasso", +l.recall_top5, +l.recall_top5_lo, +l.recall_top5_hi, C.sage, `${pct(l.recall_top5)}  (${num(l.hits)})`], ["Random forest", +f.recall_top5, +f.recall_top5_lo, +f.recall_top5_hi, C.gold, `${pct(f.recall_top5)}  (${num(f.hits)})`]];
  rows.forEach(([lab, v, lo, hi, col, vt], i) => hbar(s, { x: 0.5, y: 1.95 + i * 0.55, w: 4.6, h: 0.32, value: v, lo, hi, max: 0.6, color: col, label: lab, valueText: vt }));
  txt(s, "Average precision", { x: 8.05, y: 1.72, w: 1.45, h: 0.25, fontSize: 11, color: C.muted, align: "right" });
  [f.prevalence, b.pr_auc, l.pr_auc, f.pr_auc].forEach((v, i) =>
    txt(s, Number(v).toFixed(2), { x: 8.05, y: 1.93 + i * 0.55, w: 1.45, h: 0.36, fontSize: 14, align: "right", valign: "middle", color: i === 3 ? C.gold : C.ink }));
  card(s, 0.5, 4.2, 9.0, 0.8, "gain");
  txt(s, [
    { text: `Forest vs simple rule: +${(100 * (f.recall_top5 - b.recall_top5)).toFixed(1)} points`, options: { bold: true, color: C.gold } },
    { text: `  (95% interval ${(100 * f.recall_top5_gain_lo).toFixed(1)} to ${(100 * f.recall_top5_gain_hi).toFixed(1)}): a real gain, not luck. 1 in 4 forest visits finds serious damage, against 1 in 37 at random.` },
  ], { x: 0.7, y: 4.3, w: 8.6, h: 0.6, fontSize: 13, valign: "middle" });
  s.addNotes(`About 1.5 minutes. With the same ${num(f.shortlist)} visits in 2022-2024, the simple rule reached ${pct(b.recall_top5)} of serious storms, the Lasso ${pct(l.recall_top5)} and the forest ${pct(f.recall_top5)}: ${num(f.hits - b.hits)} more serious storms than the simple rule. Random visits would reach about 5%. The black whiskers are 95% intervals from 500 resamples of whole storm episodes; the forest's gain over the simple rule stays between ${(100 * f.recall_top5_gain_lo).toFixed(1)} and ${(100 * f.recall_top5_gain_hi).toFixed(1)} points. Average precision, on the right, scores the whole ranking at every cut-off, not just the top 5%: ${Number(b.pr_auc).toFixed(2)} for the simple rule, ${Number(l.pr_auc).toFixed(2)} for the Lasso, ${Number(f.pr_auc).toFixed(2)} for the forest, against ${Number(f.prevalence).toFixed(2)} for random order; it tells the same story. Nhu will show who is still missed.`);
}

// ======================= ACT 3: Nhu =======================
pres.addSection({ title: "Act 3: The twists and the lesson" });

// 7. Who is missed
{
  const s = newSlide("Act 3: The twists and the lesson", "Tornadoes are found, but most other hazards are not", "Nguyen Le Quynh Nhu");
  txt(s, "Serious storms in 2022-2024 by hazard: gold = reached by the forest's visits, grey = missed", { x: 0.5, y: 1.5, w: 9, h: 0.3, fontSize: 12, color: C.muted });
  const types = ["Thunderstorm Wind", "Hail", "Flash Flood", "High Wind", "Tornado"].map(SG).filter(Boolean)
    .sort((a, b) => (b.positive - b.found) - (a.positive - a.found));
  const max = Math.max(...types.map((t) => +t.positive)), scale = 4.6 / max;
  types.forEach((t, i) => {
    const y = 1.95 + i * 0.5, found = +t.found, pos = +t.positive;
    txt(s, t.group, { x: 0.5, y, w: 1.9, h: 0.3, fontSize: 14, valign: "middle" });
    s.addShape(pres.shapes.RECTANGLE, { x: 2.5, y, w: found * scale, h: 0.3, fill: { color: C.gold }, line: { color: C.gold, width: 0 } });
    s.addShape(pres.shapes.RECTANGLE, { x: 2.5 + found * scale, y, w: (pos - found) * scale, h: 0.3, fill: { color: C.line }, line: { color: C.line, width: 0 } });
    txt(s, `${num(found)} of ${num(pos)} reached (${pct(found / pos, 0)})`, { x: 7.25, y, w: 2.3, h: 0.3, fontSize: 13, valign: "middle" });
  });
  const tor = SG("Tornado"), f = R("main", "random_forest");
  txt(s, `Tornadoes take ${num(tor.shortlist)} of the ${num(f.shortlist)} visits. Communities that mostly face hail, wind or floods are served less well by one national shortlist.`, { x: 0.5, y: 4.55, w: 9, h: 0.5, fontSize: 13, color: C.muted });
  s.addNotes(`About 1 minute. The forest still missed ${num(f.positives - f.hits)} serious storms, and not evenly. It reaches 9 in 10 serious tornadoes but only about 1 in 5 serious hail storms; the biggest numbers missed are thunderstorm wind, hail and flash floods. Tornadoes take ${num(tor.shortlist)} of the ${num(f.shortlist)} visits. A community whose risk is mostly hail or flooding would be served less well by a single national list.`);
}

// 8. Calibration
{
  const s = newSlide("Act 3: The twists and the lesson", "The ranking works, but its percentages are a bit high", "Nguyen Le Quynh Nhu");
  txt(s, "Forest, 2022-2024: predicted chance vs share that turned out serious (each point is a group of storms)", { x: 0.5, y: 1.5, w: 9, h: 0.3, fontSize: 12, color: C.muted });
  const xs = calib.map((r) => +(100 * r.predicted).toFixed(1)), ys = calib.map((r) => +(100 * r.observed).toFixed(1));
  s.addChart(pres.charts.SCATTER, [
    { name: "X", values: [0, 55, ...xs] },
    { name: "Perfect match", values: [0, 55, ...xs.map(() => null)] },
    { name: "Forest", values: [null, null, ...ys] },
  ], {
    x: 0.4, y: 1.8, w: 5.0, h: 3.25, chartColors: [C.muted, C.gold], lineSize: 1, lineDataSymbolSize: 7,
    valAxisMinVal: 0, valAxisMaxVal: 55, catAxisMinVal: 0, catAxisMaxVal: 55,
    valAxisTitle: "Actually serious (%)", catAxisTitle: "Predicted chance (%)", showValAxisTitle: true, showCatAxisTitle: true,
    valAxisTitleColor: C.muted, catAxisTitleColor: C.muted, valAxisTitleFontSize: 11, catAxisTitleFontSize: 11,
    valAxisLabelColor: C.muted, catAxisLabelColor: C.muted, valAxisLabelFontSize: 10, catAxisLabelFontSize: 10,
    valAxisLabelFontFace: BODY, catAxisLabelFontFace: BODY, valAxisTitleFontFace: BODY, catAxisTitleFontFace: BODY,
    valGridLine: { color: C.line, size: 0.5 }, catGridLine: { style: "none" }, showLegend: true, legendPos: "t",
    legendColor: C.muted, legendFontSize: 10, legendFontFace: BODY,
  });
  const band = calib.find((r) => r.band.startsWith("(0.1,"));
  const fire = SG("Wildfire");
  card(s, 5.7, 1.85, 3.8, 1.45, "too-high");
  txt(s, "Usually a little too high", { x: 5.9, y: 1.97, w: 3.5, h: 0.3, fontSize: 15, bold: true, color: C.gold });
  txt(s, `Storms rated 10-20%: predicted ${pct(band.predicted)}, actually ${pct(band.observed)} (${num(band.events)} storms). Serious damage became rarer after 2019.`, { x: 5.9, y: 2.32, w: 3.45, h: 0.95, fontSize: 12, color: C.muted });
  card(s, 5.7, 3.45, 3.8, 1.45, "too-low");
  txt(s, "Too low for wildfires", { x: 5.9, y: 3.57, w: 3.5, h: 0.3, fontSize: 15, bold: true, color: C.gold });
  txt(s, `Wildfires: predicted ${pct(fire.predicted)}, actually ${pct(fire.observed)}. Keep that in mind for the next slide.`, { x: 5.9, y: 3.92, w: 3.45, h: 0.95, fontSize: 12, color: C.muted });
  s.addNotes(`About 1 minute. Can an emergency manager trust a '14% chance'? Points below the grey line mean the forest predicted more risk than actually happened. Storms it rated 10-20% averaged ${pct(band.predicted)} predicted but only ${pct(band.observed)} were serious, because serious damage became rarer after 2019 (4.0% of storms in training years, 2.7% in test years). Wildfires go the other way: ${pct(fire.predicted)} predicted, ${pct(fire.observed)} actual. So use the ranking to decide the order of visits; check the percentages locally.`);
}

// 9. West
{
  const w = { b: R("west_holdout", "baseline"), f: R("west_holdout", "random_forest"), l: R("west_holdout", "lasso") };
  const s = newSlide("Act 3: The twists and the lesson", "In the unseen West, the forest lost its lead", "Nguyen Le Quynh Nhu");
  txt(s, `Western US hidden during learning, then tested: share of ${num(w.b.positives)} serious western storms reached by ${num(w.b.shortlist)} visits`, { x: 0.5, y: 1.5, w: 9, h: 0.3, fontSize: 12, color: C.muted });
  [["Simple rule", w.b, C.sage], ["Random forest", w.f, C.gold], ["Lasso", w.l, C.sage]].forEach(([lab, r, col], i) =>
    hbar(s, { x: 0.5, y: 1.95 + i * 0.55, w: 1.85, h: 0.32, value: +r.recall_top5, lo: +r.recall_top5_lo, hi: +r.recall_top5_hi, max: 0.6, color: col, label: lab, valueText: `${pct(r.recall_top5)} (${num(r.hits)})` }));
  txt(s, `Forest minus simple rule: ${(100 * (w.f.recall_top5 - w.b.recall_top5)).toFixed(1)} points (95% interval ${(100 * w.f.recall_top5_gain_lo).toFixed(1)} to +${(100 * w.f.recall_top5_gain_hi).toFixed(1)}): no clear difference.`, { x: 0.5, y: 3.7, w: 4.6, h: 0.75, fontSize: 12, color: C.muted });
  card(s, 5.3, 1.85, 4.2, 3.1, "wildfire");
  txt(s, "Why? Wildfires", { x: 5.5, y: 1.98, w: 3.9, h: 0.35, fontFace: HEAD, fontSize: 18, color: C.gold });
  txt(s, `${WEST_FIRE.serious} of ${num(w.b.positives)}`, { x: 5.5, y: 2.38, w: 3.9, h: 0.55, fontFace: HEAD, fontSize: 30 });
  txt(s, "serious western losses were wildfires.", { x: 5.5, y: 2.92, w: 3.9, h: 0.3, fontSize: 13 });
  txt(s, [
    { text: `Simple rule reached ${WEST_FIRE.baseline} of ${WEST_FIRE.serious}; the forest ${WEST_FIRE.forest}, though it found ${WEST_FIRE.otherGain} more cases of other types, mostly wind and flood.`, options: { breakLine: true } },
    { text: " ", options: { breakLine: true, fontSize: 6 } },
    { text: "The forest learned wildfire risk where wildfires are rare." },
  ], { x: 5.5, y: 3.3, w: 3.85, h: 1.55, fontSize: 12, color: C.muted });
  s.addNotes(`About 1.5 minutes. Our biggest twist. We hid the whole western US during learning, refitted all three methods without it (and without region information, which has no meaning for an unseen region), and tested on the West. The simple rule reached ${pct(w.b.recall_top5)}, the forest ${pct(w.f.recall_top5)}, the Lasso ${pct(w.l.recall_top5)}. The forest-minus-rule interval includes zero, so there is no clear winner: the forest's national advantage disappeared. Why? A third of serious western losses were wildfires. The simple rule simply says wildfires are risky and caught all ${WEST_FIRE.serious}; the forest learned about wildfires from regions where they are rare and reached ${WEST_FIRE.forest}. (Wildfire counts come from a per-type check of the hold-out scores.)`);
}

// 10. Sensitivity
{
  const s = newSlide("Act 3: The twists and the lesson", "The forest still leads under two other assumptions", "Nguyen Le Quynh Nhu");
  const sc = [["main", "Main setup"], ["with_ef", "Allow EF rating"], ["missing_as_zero", "Blank damage = $0"]];
  s.addChart(pres.charts.BAR, [
    { name: "Simple rule", labels: sc.map((x) => x[1]), values: sc.map(([k]) => +(100 * R(k, "baseline").recall_top5).toFixed(1)) },
    { name: "Random forest", labels: sc.map((x) => x[1]), values: sc.map(([k]) => +(100 * R(k, "random_forest").recall_top5).toFixed(1)) },
  ], {
    x: 0.4, y: 1.5, w: 5.4, h: 3.5, barDir: "col", barGrouping: "clustered", barGapWidthPct: 60, chartColors: [C.sage, C.gold],
    showValue: true, dataLabelFormatCode: "0.0\"%\"", dataLabelColor: C.ink, dataLabelFontSize: 11, dataLabelFontFace: BODY, dataLabelPosition: "outEnd",
    catAxisLabelColor: C.ink, catAxisLabelFontSize: 12, catAxisLabelFontFace: BODY, valAxisHidden: true, valAxisMaxVal: 60,
    valGridLine: { style: "none" }, catGridLine: { style: "none" }, showLegend: true, legendPos: "t", legendColor: C.muted, legendFontSize: 11, legendFontFace: BODY,
  });
  const items = [["Allowing the EF rating", `barely helps: forest ${pct(R("main", "random_forest").recall_top5)} → ${pct(R("with_ef", "random_forest").recall_top5)}. Leaving it out costs almost nothing.`],
    ["Counting blanks as $0", `adds ${num(+R("missing_as_zero", "baseline").events - +R("main", "baseline").events)} storms and raises the budget to ${num(R("missing_as_zero", "baseline").shortlist)} visits; the forest's lead stays.`]];
  items.forEach(([t, d], i) => {
    const y = 1.6 + i * 1.6;
    card(s, 6.1, y, 3.4, 1.4, `sens${i + 1}`);
    txt(s, t, { x: 6.3, y: y + 0.12, w: 3.1, h: 0.3, fontSize: 14, bold: true, color: C.gold });
    txt(s, d, { x: 6.3, y: y + 0.48, w: 3.05, h: 0.85, fontSize: 12, color: C.muted });
  });
  s.addNotes("About 1 minute. Does the ending change if we change our choices? Allowing the survey-based EF rating barely helps, so excluding it to avoid cheating costs almost nothing. Counting blank damage as $0 enlarges the pool and the 5% budget, and the forest still leads by about the same margin. The main conclusion holds in every version.");
}

// 11. Recommendation
{
  const f = R("main", "random_forest"), b = R("main", "baseline");
  const s = newSlide("Act 3: The twists and the lesson", "Our answer, and what we recommend", "Nguyen Le Quynh Nhu");
  txt(s, [
    { text: "Yes, partly. ", options: { bold: true, color: C.gold } },
    { text: `With 5% of visits, report facts reached ${pct(f.recall_top5, 0)} of serious storms vs ${pct(b.recall_top5, 0)} by storm type alone. But the advantage disappeared in a region the model never saw (the West).` },
  ], { x: 0.5, y: 1.4, w: 9, h: 0.6, fontSize: 15 });
  const steps = [["Use the ranking", "to choose the order of first visits, with the forest's list as the default."],
    ["Protect blind spots", "check which hazards the model under-ranks in their area, such as wildfires in the West."],
    ["Test locally first", "record when each report arrives and compare with the simple rule before relying on it."]];
  steps.forEach(([t, d], i) => {
    const x = 0.5 + i * 3.05;
    card(s, x, 2.15, 2.85, 1.85, `advice${i + 1}`);
    txt(s, String(i + 1), { x: x + 0.2, y: 2.22, w: 0.6, h: 0.5, fontFace: HEAD, fontSize: 28, color: C.gold });
    txt(s, t, { x: x + 0.2, y: 2.74, w: 2.5, h: 0.33, fontSize: 16, bold: true });
    txt(s, d, { x: x + 0.2, y: 3.1, w: 2.5, h: 0.85, fontSize: 12, color: C.muted });
  });
  txt(s, "Data can help send inspectors faster, but only if we know where it is blind.", { x: 0.5, y: 4.15, w: 9, h: 0.45, fontFace: HEAD, fontSize: 18, color: C.gold, align: "center" });
  txt(s, "The model ranks risk; it does not explain what causes damage, so it should not guide building or spending decisions.", { x: 0.5, y: 4.65, w: 9, h: 0.3, fontSize: 12, color: C.muted, align: "center" });
  s.addNotes("About 1 minute. Our direct answer to the question: yes, partly. The facts in a storm report find more serious damage than storm type alone, but the advantage disappeared in a region the model never saw. Our recommendation: use the forest's ranking to choose the first visits: it reaches about a third more serious damage than going by storm type alone. But check which hazards it under-ranks in each area, like wildfires in the West, and test it locally with recorded report times before relying on it. Data can help send inspectors faster, but only if we know where it is blind. And the model ranks risk; it does not tell us what causes damage. Thank you; we are happy to take questions.");
}


pres.writeFile({ fileName: OUT }).then(async () => {
  const theme = { name: "Storm triage", headFontFace: HEAD, bodyFontFace: BODY,
    colors: { dk1: C.paper, lt1: C.ink, dk2: C.card, lt2: C.muted, accent1: C.gold, accent2: C.sage, accent3: C.line,
      accent4: "D98E73", accent5: "8FB3C9", accent6: "C9B27C", hlink: C.gold, folHlink: C.muted } };
  try {
    const { applyTheme } = require(process.env.PPTX_APPLY_THEME || "./apply_theme.js");
    await applyTheme(OUT, theme);
  } catch (e) { /* theme helper optional: colours are set explicitly */ }
  console.log("Wrote " + OUT);

  // Also export a PDF with LibreOffice (headless). Skip with --no-pdf.
  if (process.argv.includes("--no-pdf")) return;
  const { execFileSync } = require("child_process");
  const soffice = process.env.SOFFICE || "soffice";
  const pdf = OUT.replace(/\.pptx$/, ".pdf");
  const temporaryPdf = OUT.replace(/\.pptx$/, ".export.pdf");
  let powerPointError;
  if (process.platform === "win32") {
    // Pass paths through the environment, never interpolate them into shell code.
    const command = [
      "$ErrorActionPreference = 'Stop'",
      "$app = $null; $deck = $null",
      "try {",
      "  $app = New-Object -ComObject PowerPoint.Application",
      "  $deck = $app.Presentations.Open($env:STORM_PPTX_INPUT, -1, 0, 0)",
      "  $deck.SaveAs($env:STORM_PDF_OUTPUT, 32)",
      "} finally {",
      "  if ($null -ne $deck) { $deck.Close() }",
      "  if ($null -ne $app) { $app.Quit() }",
      "}",
    ].join("\n");
    try {
      execFileSync("powershell.exe", ["-NoProfile", "-NonInteractive", "-Command", command], {
        env: { ...process.env, STORM_PPTX_INPUT: OUT, STORM_PDF_OUTPUT: temporaryPdf },
        stdio: "pipe", timeout: 180000, windowsHide: true,
      });
      if (!fs.existsSync(temporaryPdf) || fs.statSync(temporaryPdf).size === 0) {
        throw new Error("PowerPoint did not create the PDF");
      }
      fs.copyFileSync(temporaryPdf, pdf);
      fs.unlinkSync(temporaryPdf);
      console.log("Wrote " + pdf + " (PowerPoint)");
      return;
    } catch (e) {
      powerPointError = e;
      if (fs.existsSync(temporaryPdf)) fs.unlinkSync(temporaryPdf);
    }
  }
  try {
    const exportDir = fs.mkdtempSync(path.join(require("os").tmpdir(), "storm-slides-"));
    try {
      execFileSync(soffice, ["--headless", "--convert-to", "pdf", "--outdir", exportDir, OUT], {
        stdio: "pipe", timeout: 180000, windowsHide: true,
      });
      const exportedPdf = path.join(exportDir, path.basename(pdf));
      if (!fs.existsSync(exportedPdf) || fs.statSync(exportedPdf).size === 0) {
        throw new Error("LibreOffice did not create the PDF");
      }
      fs.copyFileSync(exportedPdf, pdf);
    } finally {
      const exportedPdf = path.join(exportDir, path.basename(pdf));
      if (fs.existsSync(exportedPdf)) fs.unlinkSync(exportedPdf);
      fs.rmdirSync(exportDir);
    }
    console.log("Wrote " + pdf + " (LibreOffice)");
  } catch (e) {
    throw new Error("Slide PDF export failed. Any existing PDF is from an earlier build. " +
      "Install PowerPoint or LibreOffice, or export the current PPTX manually. " +
      (powerPointError ? "PowerPoint: " + powerPointError.message + "; " : "") + e.message);
  }
}).catch((error) => {
  console.error(error.message);
  process.exitCode = 1;
});
