// One-page summary slide (Gut -> Read -> Think), styled after Keyu's slides. Bars are plain shapes so they stay
// editable after Google Slides converts the file.
const pptxgen = require("pptxgenjs");
const pres = new pptxgen();
pres.layout = "LAYOUT_16x9"; // 10 x 5.625 in, Google Slides' default size
pres.title = "Reading the judge beats thinking on everything";
pres.theme = { headFontFace: "Inter", bodyFontFace: "Inter" };
const F = process.env.FONT || "Inter";
const NAVY = "1B2333", INK = "1F2937", MUTED = "5B6472";
const LAV = "C7D2F5", CYAN = "E2F3FA", GRAYBG = "F2F2F0", BANNER = "1E2535";
const BLUE = "4F46E5", PALE = "C7D2FE", GRAY = "B4B2A9", GRAYDARK = "6B7280";
const s = pres.addSlide();
s.background = { color: "FFFFFF" };
const T = (text, o) => s.addText(text, Object.assign({ fontFace: F, color: INK, margin: 0, isTextBox: true, valign: "top" }, o));
const R = (o) => s.addShape(pres.shapes.RECTANGLE, Object.assign({ line: { type: "none" } }, o));
const RR = (o) => s.addShape(pres.shapes.ROUNDED_RECTANGLE, Object.assign({ line: { type: "none" }, rectRadius: 0.12 }, o));

// ---- title
T("Reading the judge beats thinking on everything", { x: 0.3, y: 0.22, w: 8.3, h: 0.6, fontSize: 24, bold: true, color: NAVY, valign: "middle" });
T("(Ingrid)", { x: 8.65, y: 0.22, w: 1.05, h: 0.6, fontSize: 20, bold: true, color: NAVY, align: "right", valign: "middle" });

const PY = 1.0, PH = 2.9;
// ---- panel 1: the insight (lavender)
const p1 = { x: 0.3, w: 2.8 };
RR({ x: p1.x, y: PY, w: p1.w, h: PH, fill: { color: LAV } });
T("ITS HIDDEN STATE BEATS ITS VERDICT", { x: p1.x + 0.18, y: PY + 0.14, w: p1.w - 0.3, h: 0.42, fontSize: 11, bold: true, color: NAVY });
// legend
R({ x: p1.x + 0.18, y: PY + 0.66, w: 0.12, h: 0.12, fill: { color: GRAY } });
T("What it says (instant verdict)", { x: p1.x + 0.36, y: PY + 0.62, w: 2.3, h: 0.2, fontSize: 9, color: INK });
R({ x: p1.x + 0.18, y: PY + 0.88, w: 0.12, h: 0.12, fill: { color: BLUE } });
T("What its hidden state knows (probe)", { x: p1.x + 0.36, y: PY + 0.84, w: 2.3, h: 0.2, fontSize: 9, color: INK });
// bars: accuracy, avg of 3 judges; axis 0.5 -> 1.0
const base = PY + 2.16, top = PY + 1.3, lo = 0.5, hi = 1.0;
const yv = (v) => base - (base - top) * (v - lo) / (hi - lo);
const groups = [["Safety", 0.84, 0.92], ["Focus", 0.65, 0.85]];
groups.forEach(([name, says, knows], i) => {
  const gx = p1.x + 0.35 + i * 1.25, bw = 0.42;
  [[says, GRAY], [knows, BLUE]].forEach(([v, c], k) => {
    const x = gx + k * (bw + 0.06), y = yv(v);
    R({ x, y, w: bw, h: base - y, fill: { color: c } });
    T(v.toFixed(2), { x: x - 0.1, y: y - 0.2, w: bw + 0.2, h: 0.18, fontSize: 10, bold: true, align: "center", color: INK });
  });
  T(name, { x: gx - 0.1, y: base + 0.05, w: 2 * bw + 0.26, h: 0.2, fontSize: 10, bold: true, align: "center", color: INK });
});
s.addShape(pres.shapes.LINE, { x: p1.x + 0.2, y: base, w: p1.w - 0.4, h: 0, line: { color: GRAYDARK, width: 0.75 } });
T("Accuracy, average of 3 judges. Even a 0.8B judge with coin-flip verdicts holds the answer inside.",
  { x: p1.x + 0.18, y: PY + 2.5, w: p1.w - 0.3, h: 0.34, fontSize: 8.5, italic: true, color: MUTED });

// ---- panel 2: the method (gray)
const p2 = { x: 3.25, w: 2.55 };
RR({ x: p2.x, y: PY, w: p2.w, h: PH, fill: { color: GRAYBG } });
T("GUT + READ → THINK", { x: p2.x + 0.18, y: PY + 0.14, w: p2.w - 0.3, h: 0.25, fontSize: 11, bold: true, color: NAVY });
const box = (x, y, w, h, fill, t1, t2, dark) => {
  RR({ x, y, w, h, fill: { color: fill }, rectRadius: 0.08 });
  T(t1, { x, y: y + 0.06, w, h: 0.2, fontSize: 10, bold: true, align: "center", color: dark ? "FFFFFF" : NAVY });
  T(t2, { x, y: y + 0.26, w, h: 0.18, fontSize: 8.5, align: "center", color: dark ? "E0E7FF" : MUTED });
};
const bx = p2.x + 0.3, bwid = p2.w - 0.6;
// one pass of the judge gives both reads at once
s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: p2.x + 0.12, y: PY + 0.42, w: p2.w - 0.24, h: 0.76, rectRadius: 0.08,
  fill: { type: "none" }, line: { color: GRAYDARK, width: 0.75, dashType: "dash" } });
T("one run of the judge, two reads", { x: p2.x + 0.12, y: PY + 0.46, w: p2.w - 0.24, h: 0.14, fontSize: 8, italic: true, align: "center", color: MUTED });
box(p2.x + 0.2, PY + 0.64, 1.02, 0.46, "FFFFFF", "Gut", "instant answer");
box(p2.x + p2.w - 1.22, PY + 0.64, 1.02, 0.46, BLUE, "Read", "hidden state", true);
[p2.x + 0.71, p2.x + p2.w - 0.71].forEach((x) => s.addShape(pres.shapes.LINE, { x, y: PY + 1.18, w: 0, h: 0.14, line: { color: GRAYDARK, width: 1, endArrowType: "triangle" } }));
RR({ x: bx, y: PY + 1.34, w: bwid, h: 0.36, fill: { color: NAVY }, rectRadius: 0.08 });
T("Keep whichever is surer", { x: bx, y: PY + 1.34, w: bwid, h: 0.36, fontSize: 10, bold: true, align: "center", valign: "middle", color: "FFFFFF" });
// split
const midY = PY + 1.84, cx = p2.x + p2.w / 2;
s.addShape(pres.shapes.LINE, { x: cx, y: PY + 1.7, w: 0, h: 0.14, line: { color: GRAYDARK, width: 1 } });
const lx = p2.x + 0.15 + 0.53, rx = p2.x + p2.w - 0.15 - 0.53;
s.addShape(pres.shapes.LINE, { x: lx, y: midY, w: rx - lx, h: 0, line: { color: GRAYDARK, width: 1 } });
[lx, rx].forEach((x) => s.addShape(pres.shapes.LINE, { x, y: midY, w: 0, h: 0.14, line: { color: GRAYDARK, width: 1, endArrowType: "triangle" } }));
box(p2.x + 0.15, PY + 2.0, 1.06, 0.5, PALE, "Sure: done", "80% of items");
box(p2.x + p2.w - 1.21, PY + 2.0, 1.06, 0.5, "FFFFFF", "Unsure: think", "20% of items");
T([
  { text: "Solve tasks: ", options: { bold: true, color: NAVY } },
  { text: "gut is often surer and right", options: { breakLine: true } },
  { text: "Recognize tasks: ", options: { bold: true, color: NAVY } },
  { text: "read wins" },
], { x: p2.x + 0.12, y: PY + 2.55, w: p2.w - 0.24, h: 0.32, fontSize: 8.5, align: "center", color: MUTED });

// ---- panel 3: the payoff (gray)
const p3 = { x: 5.95, w: 3.75 };
RR({ x: p3.x, y: PY, w: p3.w, h: PH, fill: { color: GRAYBG } });
T("MORE ACCURATE, LESS THINKING", { x: p3.x + 0.18, y: PY + 0.14, w: 3.45, h: 0.25, fontSize: 11, bold: true, color: NAVY });
T("Accuracy · 20% thinking budget", { x: p3.x + 0.18, y: PY + 0.36, w: 3.3, h: 0.2, fontSize: 8.5, color: MUTED });
const rows = [
  ["Learned router", "predicts where thinking will help", 0.736, GRAY, false],
  ["Standard escalation", "gut → think", 0.738, GRAY, false],
  ["Think on everything", "no routing, 5× the thinking", 0.769, "E5E4DF", true],
  ["Gut + Read → Think", "surer of gut/read; thinks if unsure", 0.808, BLUE, false],
];
const lab = 1.5, bx0 = p3.x + 0.18 + lab + 0.08, bmax = p3.w - lab - 0.85, vlo = 0.65, vhi = 0.82;
rows.forEach(([name, desc, v, c, dashed], i) => {
  const y = PY + 0.62 + i * 0.37, mine = i === 3;
  T(name, { x: p3.x + 0.18, y, w: lab, h: 0.17, fontSize: 9.5, bold: true, color: mine ? BLUE : INK });
  T(desc, { x: p3.x + 0.18, y: y + 0.16, w: lab, h: 0.16, fontSize: 7.5, color: MUTED });
  const w = bmax * (v - vlo) / (vhi - vlo);
  s.addShape(pres.shapes.RECTANGLE, { x: bx0, y: y + 0.04, w, h: 0.24, fill: { color: c },
    line: dashed ? { color: GRAYDARK, width: 0.75, dashType: "dash" } : { type: "none" } });
  T(v.toFixed(3), { x: bx0 + w + 0.05, y: y + 0.06, w: 0.5, h: 0.2, fontSize: 9.5, bold: true, color: mine ? BLUE : INK });
});
// stat tiles
const tiles = [["+6.9", "vs standard escalation"], ["+7.2", "vs learned router"], ["+3.8", "vs thinking on all, at 1/5 the thinking"]];
const tw = (p3.w - 0.36 - 0.2) / 3;
tiles.forEach(([n, t], i) => {
  const x = p3.x + 0.18 + i * (tw + 0.1), y = PY + 2.12;
  RR({ x, y, w: tw, h: 0.66, fill: { color: "FFFFFF" }, rectRadius: 0.08 });
  T(n + " pts", { x: x + 0.08, y: y + 0.05, w: tw - 0.16, h: 0.28, fontSize: 15, bold: true, color: BLUE });
  T(t, { x: x + 0.08, y: y + 0.33, w: tw - 0.16, h: 0.3, fontSize: 7.5, color: MUTED });
});

// ---- in progress (cyan)
const wy = PY + PH + 0.12;
RR({ x: 0.3, y: wy, w: 9.4, h: 0.56, fill: { color: CYAN } });
T("IN PROGRESS", { x: 0.48, y: wy + 0.1, w: 1.4, h: 0.2, fontSize: 10, bold: true, color: NAVY });
T([
  { text: "Stress test: ", options: { bold: true } },
  { text: "routing by belief backfires (88% of believed answers are right), so the router's uncertainty signal holds up.", options: { breakLine: true } },
  { text: "Independent benchmark: ", options: { bold: true } },
  { text: "RM-Bench (~1,160 items: chat, safety, math, code) is running now on all 3 judges." },
], { x: 1.9, y: wy + 0.1, w: 7.65, h: 0.45, fontSize: 9.5, color: INK, paraSpaceAfter: 2 });

// ---- banner
const by = wy + 0.68;
RR({ x: 0.3, y: by, w: 9.4, h: 0.5, fill: { color: BANNER } });
T([
  { text: "Main finding: ", options: { bold: true } },
  { text: "reading the hidden state, then thinking only where unsure, beats every baseline for all 3 judges." },
], { x: 0.5, y: by, w: 9.0, h: 0.5, fontSize: 11, color: "FFFFFF", valign: "middle" });

pres.writeFile({ fileName: process.env.OUT || (__dirname + "/judges_know_more.pptx") }).then((f) => console.log("wrote", f));
