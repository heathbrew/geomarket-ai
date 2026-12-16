// GeoMarket AI - infinite-canvas conference deck.
// Every slide is a camera view onto one huge canvas. Objects keep the same "!!" name on every
// slide, so PowerPoint's Morph transition flies, zooms and tilts them between views.
const fs = require("fs");
const path = require("path");
const pptxgen = require("pptxgenjs");
const React = require("react");
const RDS = require("react-dom/server");
const sharp = require("sharp");
const fa = require("react-icons/fa");
const JSZip = require("jszip");

const ROOT = path.resolve(__dirname, "..");
const A = (f) => path.join(__dirname, "assets", f);
const OUT = process.env.OUTFILE || path.join(__dirname, "GeoMarket-AI_Infinite_Canvas_Presentation.pptx");

// ---------- palette & fonts ----------
const C = { bg: "0B1626", ink: "0B1626", card: "F6F9FC", navy: "12324A", teal: "1B998B", mint: "DDF3EF",
  amber: "F5A623", coral: "E4572E", sky: "E8F1F8", grey: "5B6B7C", faint: "16304A", white: "FFFFFF" };
const HEAD = "Cambria", BODY = "Calibri";

// ---------- canvas geometry ----------
const FW = 8.8, FH = 6.8;            // frame (one slide's content area), inches
const VCX = 0.4 + FW / 2, VCY = 0.35 + FH / 2; // viewport centre on the slide
const SLIDE_W = 13.333, SLIDE_H = 7.5;
const PITCH_X = 15.2, PITCH_Y = 11.6, COLS = 4;
const NFR = 21;
const ROT = [0, -5, 6, -7, 5, -6, 7, -4, 6, -5, 4, -7, 6, -5, 7, -6, 5, -4, 6, -5, 0];
const JIT = [[0,0],[0.8,-0.6],[-0.7,0.9],[0.6,0.5],[-0.9,-0.4],[0.7,0.8],[-0.6,-0.9],[0.9,0.3],[-0.5,0.6],[0.4,-0.8],[-0.8,0.2],[0.6,0.9],[-0.4,-0.7],[0.8,-0.3],[-0.9,0.5],[0.5,0.7],[-0.6,-0.5],[0.9,-0.9],[-0.3,0.4],[0.7,-0.2],[0,0]];
const frames = [];
for (let i = 0; i < NFR; i++) {
  const row = Math.floor(i / COLS); let col = i % COLS; if (row % 2 === 1) col = COLS - 1 - col;
  frames.push({ i, rot: ROT[i], cx: col * PITCH_X + JIT[i][0], cy: row * PITCH_Y + JIT[i][1], items: [] });
}

// ---------- element helpers (local frame coordinates 0..FW x 0..FH) ----------
let uid = 0;
function add(fi, o) { o.fi = fi; o.id = o.id || ("e" + (uid++)); frames[fi].items.push(o); return o; }
const R = (fi, x, y, w, h, fill, o = {}) => add(fi, { k: "rect", x, y, w, h, fill, ...o });
const T = (fi, x, y, w, h, paras, o = {}) => add(fi, { k: "text", x, y, w, h, paras: Array.isArray(paras) ? paras : [{ t: paras }], ...o });
const IMG = (fi, file, x, y, w, h, o = {}) => add(fi, { k: "img", path: file, x, y, w, h, ...o });
const CHART = (fi, type, data, x, y, w, h, opts = {}) => add(fi, { k: "chart", type, data, x, y, w, h, opts, flat: true });
const TABLE = (fi, rows, x, y, w, opts = {}) => add(fi, { k: "table", rows, x, y, w, h: opts.h || 3, opts, flat: true });
const iconCache = {};
async function iconPng(name, color) {
  const key = name + color;
  if (!iconCache[key]) {
    const svg = RDS.renderToStaticMarkup(React.createElement(fa[name], { color: "#" + color, size: 256 }));
    iconCache[key] = "image/png;base64," + (await sharp(Buffer.from(svg)).png().toBuffer()).toString("base64");
  }
  return iconCache[key];
}
const ICONS = [];
function ICON(fi, name, x, y, d, fg, bg, o = {}) {
  R(fi, x, y, d, d, bg, { shape: "ellipse", ...o, id: undefined });
  const p = d * 0.26;
  const e = add(fi, { k: "icon", name, color: fg, x: x + p, y: y + p, w: d - 2 * p, h: d - 2 * p, ...o, id: undefined });
  ICONS.push(e);
}
function head(fi, kicker, title) {
  T(fi, 0.4, 0.28, 8, 0.3, [{ t: kicker.toUpperCase(), size: 12, bold: true, color: C.teal }], { name: "kicker" });
  T(fi, 0.4, 0.55, 8, 0.75, [{ t: title, size: 32, bold: true, color: C.ink, font: HEAD }], { name: "title" });
}
function card(fi, fill = C.card) { R(fi, 0, 0, FW, FH, fill, { r: 0.18, name: "card", layer: 1 }); }
const SPEAK = [];
function say(fi, bullets) { SPEAK[fi] = bullets; }
function bigWord(fi, word, x = -0.2, y = -2.3) {
  T(fi, x, y, 14, 1.6, [{ t: word, size: 88, bold: true, color: C.faint, font: HEAD }], { name: "word", layer: 0 });
}

// =====================================================================
// FRAMES
// =====================================================================
function buildFrames(hamsterOk) {
  // ---- 0 Title ----
  card(0, C.navy);
  bigWord(0, "GEOMARKET AI");
  ICON(0, "FaMapMarkerAlt", 0.6, 0.7, 0.9, C.navy, C.amber, { a: 1 });
  T(0, 0.6, 1.8, 7.8, 1.0, [{ t: "GeoMarket AI", size: 48, bold: true, color: C.white, font: HEAD }], { name: "t_title", a: 1 });
  T(0, 0.6, 2.85, 7.6, 1.2, [{ t: "Finding under-served quick-service restaurant locations from open data: a spatially validated study of Bhubaneswar", size: 18, color: "CFE3F1" }], { name: "t_sub", a: 1 });
  [["1,558", "grid cells"], ["149", "competitors"], ["0.913", "held-out ROC-AUC"]].forEach(([n, l], i) => {
    R(0, 0.6 + i * 2.5, 4.3, 2.3, 1.1, "1E4766", { shape: "roundRect", r: 0.12, name: "chip" + i });
    T(0, 0.75 + i * 2.5, 4.35, 2.0, 0.6, [{ t: n, size: 28, bold: true, color: C.amber }], { name: "chipn" + i, a: 1 });
    T(0, 0.75 + i * 2.5, 4.9, 2.0, 0.4, [{ t: l, size: 13, color: "CFE3F1" }], { name: "chipl" + i, a: 1 });
  });
  T(0, 0.6, 5.7, 7.8, 0.9, [
    { t: "Ayushman Pranav  |  ORCID 0009-0002-7907-0724", size: 15, bold: true, color: C.white },
    { t: "PGDM, International Management Institute (IMI) Bhubaneswar", size: 14, color: "CFE3F1" }], { name: "t_auth" });
  say(0, ["Welcome. One-line pitch: we show where a quick-service restaurant could open next, using only open data.",
    "Pilot city is Bhubaneswar, Odisha. The data, notebook, saved model and website are all public.",
    "Roadmap: problem, methodology, results, conclusion, future work. Watch the canvas: we travel across it."]);

  // ---- 1 Introduction ----
  card(1); head(1, "01 Introduction", "Where should the next outlet go?");
  [[ "FaTh", "1,558", "grid cells of 500 m over Bhubaneswar"], ["FaDatabase", "2,223", "places merged from 4 open sources"],
   ["FaStore", "149", "QSR competitors in 79 cells"], ["FaBullseye", "83", "under-served cells flagged"]].forEach(([ic, n, l], i) => {
    const x = 0.4 + (i % 2) * 4.2, y = 1.55 + Math.floor(i / 2) * 2.4;
    R(1, x, y, 3.95, 2.2, C.sky, { shape: "roundRect", r: 0.15, name: "tile" + i });
    ICON(1, ic, x + 0.25, y + 0.25, 0.7, C.white, C.teal, { a: 1 });
    T(1, x + 0.25, y + 0.95, 3.5, 0.75, [{ t: n, size: 44, bold: true, color: C.navy, font: HEAD }], { name: "tn" + i, a: 1 });
    T(1, x + 0.25, y + 1.65, 3.5, 0.45, [{ t: l, size: 14, color: C.grey }], { name: "tl" + i, a: 1 });
  });
  T(1, 0.4, 6.3, 8, 0.4, [{ t: "Site choice is costly and hard to reverse, yet open, tested tools for small cities are rare.", size: 14, italic: true, color: C.navy }], { name: "foot", a: 1 });
  say(1, ["Choosing a restaurant site is expensive and hard to undo, and chains use closed data we cannot inspect.",
    "We built a 500 m grid of 1,558 cells from four open sources: OpenStreetMap, Overture, WorldPop and WorldCover.",
    "The merged data holds 2,223 places; 149 are QSR competitors sitting in only 79 cells.",
    "83 cells look under-served: busy surroundings, no outlet yet, a competitor next door."]);

  // ---- 2 Problem statement ----
  card(2); head(2, "01 Introduction", "Problem statement");
  R(2, 0.4, 1.45, 8.0, 1.75, C.navy, { shape: "roundRect", r: 0.14, name: "pbox" });
  T(2, 0.65, 1.55, 7.5, 0.3, [{ t: "THE PROBLEM", size: 12, bold: true, color: C.amber }], { name: "plabel", a: 1 });
  T(2, 0.65, 1.88, 7.55, 1.25, [{ t: "No open, tested pipeline joins competitors, demand and land use at neighbourhood scale for a small Indian city, so siting leans on closed data and judgement.", size: 16, color: C.white }], { name: "ptext", a: 1 });
  [["Merge four open sources onto a 500 m grid"], ["Predict outlet presence from demand-side variables"], ["Validate with spatial blocks, intervals and baselines"], ["Flag under-served cells for field checks"]].forEach(([t], i) => {
    const y = 3.5 + i * 0.78;
    ICON(2, "FaCheckCircle", 0.4, y, 0.6, C.white, i % 2 ? C.teal : C.amber, { a: 1 });
    T(2, 1.25, y + 0.05, 7.1, 0.5, [{ t: (i + 1) + "   " + t, size: 16, bold: false, color: C.ink }], { name: "obj" + i, a: 1 });
  });
  say(2, ["The problem: no open, tested pipeline links competitors, demand and land use for a small city.",
    "Our answer: learn what existing outlet locations have in common, then flag cells that look like them but have none.",
    "Four objectives on screen. Being honest about what is measured is an objective too."]);

  // ---- 3 Literature -> variables ----
  card(3); head(3, "02 Methodology", "Literature behind the variables"); bigWord(3, "METHODOLOGY");
  const lit = [["Tatem 2017 (WorldPop)", "Open gridded population counts", "x1 population density, x7 its log"],
    ["Zanaga et al. 2022 (WorldCover)", "10 m land cover incl. built-up", "x6 built-up share"],
    ["Haklay & Weber 2008; Overture 2026", "Open roads and places: shops, homes, colleges", "y presence; x2, x3, x4, x5"],
    ["Huff 1964", "Attraction falls with competition", "Competitor density, negative, in the index"],
    ["Zhao 2023; Karamshuk 2013", "Predict venue presence from cell geography", "Cell-level presence as target y"],
    ["Roberts 2017; Valavi 2019", "Random validation overstates map accuracy", "3 km spatial blocks for testing"]];
  const lx = [0.4, 3.15, 6.0], lw = [2.6, 2.7, 2.4];
  ["STUDY", "WHAT IT GAVE US", "VARIABLE CHOSEN"].forEach((h, c) => T(3, lx[c], 1.4, lw[c], 0.3, [{ t: h, size: 11, bold: true, color: C.teal }], { name: "lh" + c }));
  lit.forEach((r, i) => {
    const y = 1.78 + i * 0.8;
    R(3, 0.4, y, 8.0, 0.72, i % 2 ? C.white : C.sky, { shape: "roundRect", r: 0.08, name: "lr" + i });
    r.forEach((t, c) => T(3, lx[c] + (c ? 0 : 0.1), y + 0.05, lw[c] - 0.1, 0.62, [{ t, size: 12, bold: c === 0, color: c === 2 ? C.navy : C.ink }], { name: `lc${i}_${c}`, a: 1, valign: "middle" }));
  });
  say(3, ["Each variable traces to a source in the literature, not to convenience.",
    "WorldPop gives population, WorldCover gives built-up land, OpenStreetMap and Overture give places and roads.",
    "Huff's trade-area idea puts competition into the opportunity index with a negative sign.",
    "Roberts and Valavi tell us random validation flatters map models, so we test on 3 km blocks."]);

  // ---- 4 Research design diagram ----
  card(4); head(4, "02 Methodology", "Research design and variables");
  ["OpenStreetMap (OSM)", "Overture Maps places", "WorldPop 2020 people", "ESA WorldCover 10 m"].forEach((t, i) =>
    R(4, 0.4 + i * 2.03, 1.4, 1.93, 0.6, C.sky, { shape: "roundRect", r: 0.1, name: "src" + i, text: { t, size: 12, bold: true, color: C.navy } }));
  T(4, 0.4, 2.0, 8, 0.28, [{ t: "▼", size: 14, color: C.teal, align: "center" }], { name: "ar1", a: 1 });
  R(4, 0.4, 2.3, 8.0, 0.55, C.navy, { shape: "roundRect", r: 0.1, name: "gridbox", text: { t: "500 m grid: 1,558 cells (41 x 38) with one row of features per cell", size: 14, bold: true, color: C.white } });
  T(4, 0.4, 2.85, 8, 0.28, [{ t: "▼", size: 14, color: C.teal, align: "center" }], { name: "ar2", a: 1 });
  R(4, 0.4, 3.15, 2.45, 1.75, C.amber, { shape: "roundRect", r: 0.12, name: "ybox" });
  T(4, 0.52, 3.2, 2.25, 1.65, [{ t: "DEPENDENT y", size: 12, bold: true, color: C.navy }, { t: "Outlet presence", size: 16, bold: true, color: C.ink }, { t: "1 if the cell holds at least one QSR outlet, else 0", size: 12, color: C.ink }], { name: "ytext", a: 1 });
  R(4, 3.0, 3.15, 5.4, 1.75, C.mint, { shape: "roundRect", r: 0.12, name: "xbox" });
  T(4, 3.15, 3.2, 5.1, 0.3, [{ t: "INDEPENDENT x1 to x7 (inputs)", size: 12, bold: true, color: C.teal }], { name: "xhead", a: 1 });
  T(4, 3.15, 3.5, 2.5, 1.35, [{ t: "x1 Population density", size: 12 }, { t: "x2 Commercial density", size: 12 }, { t: "x3 Residential density", size: 12 }, { t: "x4 Road density", size: 12 }].map(p => ({ ...p, color: C.ink })), { name: "xl", a: 1 });
  T(4, 5.7, 3.5, 2.6, 1.35, [{ t: "x5 Colleges (education count)", size: 12 }, { t: "x6 Built-up share", size: 12 }, { t: "x7 log(1 + x1)", size: 12 }].map(p => ({ ...p, color: C.ink })), { name: "xr", a: 1 });
  T(4, 0.4, 4.9, 8, 0.28, [{ t: "▼", size: 14, color: C.teal, align: "center" }], { name: "ar3", a: 1 });
  [["Standardise inputs (z-score)", C.sky, C.navy], ["Logistic regression (C = 0.01)", C.navy, C.white], ["Suitability probability 0 to 1", C.teal, C.white]].forEach(([t, f, c], i) =>
    R(4, 0.4 + i * 2.7, 5.2, 2.6, 0.62, f, { shape: "roundRect", r: 0.1, name: "m" + i, text: { t, size: 13, bold: true, color: c } }));
  T(4, 0.4, 5.95, 8, 0.8, [{ t: "QSR = Quick-Service Restaurant  |  OSM = OpenStreetMap  |  ROC-AUC = Receiver Operating Characteristic, Area Under the Curve  |  DBSCAN = Density-Based Spatial Clustering of Applications with Noise  |  ONNX = Open Neural Network Exchange", size: 10.5, color: C.grey }], { name: "gloss", a: 1 });
  say(4, ["Read the diagram top to bottom: four open sources feed one 500 m grid.",
    "Dependent variable y is outlet presence. Independent variables x1 to x7 describe only demand and land use.",
    "Competitor counts are excluded from inputs, because they define y: that would leak the answer.",
    "Inputs are standardised, a logistic regression gives a probability. Full forms are listed at the bottom."]);

  // ---- 5 Dataset snapshot ----
  card(5); head(5, "02 Methodology", "Dataset snapshot");
  [["539", "OSM places"], ["1,684", "Overture places added"], ["1 km", "WorldPop 2020 grid"], ["10 m", "WorldCover land cover"]].forEach(([n, l], i) => {
    const x = 0.4 + i * 2.03;
    R(5, x, 1.4, 1.93, 1.3, C.sky, { shape: "roundRect", r: 0.12, name: "s" + i });
    T(5, x + 0.12, 1.45, 1.7, 0.65, [{ t: n, size: 30, bold: true, color: C.navy, font: HEAD }], { name: "sn" + i, a: 1 });
    T(5, x + 0.12, 2.15, 1.7, 0.5, [{ t: l, size: 12, color: C.grey }], { name: "sl" + i, a: 1 });
  });
  T(5, 0.4, 2.85, 8, 0.3, [{ t: "Sample cells (real rows from the dataset)", size: 13, bold: true, color: C.teal }], { name: "tcap", a: 1 });
  const csv = fs.readFileSync(A("sample_rows.csv"), "utf8").trim().split(/\r?\n/).map(l => l.split(","));
  const hdr = ["Cell", "People/km²", "Commercial", "Road km/km²", "Colleges", "Built-up", "Outlets"];
  const rows = [hdr.map(t => ({ text: t, options: { bold: true, color: C.white, fill: { color: C.navy }, fontSize: 11, align: "center" } }))];
  csv.slice(1).forEach(r => {
    const v = [r[0], Math.round(+r[1]).toLocaleString("en-US"), (+r[2]).toFixed(0), (+r[3]).toFixed(1), r[4], (+r[5]).toFixed(2), r[6]];
    rows.push(v.map((t, c) => ({ text: String(t), options: { fontSize: 11, color: C.ink, align: "center", fill: { color: +r[6] > 0 ? "FFF1D6" : C.white }, bold: c === 6 && +r[6] > 0 } })));
  });
  TABLE(5, rows, 0.4, 3.25, 8.0, { colW: [1.15, 1.2, 1.15, 1.3, 1.0, 1.1, 1.1], rowH: 0.4, h: 2.8 });
  T(5, 0.4, 6.2, 8, 0.4, [{ t: "Shaded rows hold outlets (y = 1). Row values are per 500 m cell.", size: 11, italic: true, color: C.grey }], { name: "tnote", a: 1 });
  say(5, ["This is the real data: 539 OpenStreetMap places plus 1,684 Overture places added after de-duplication.",
    "WorldPop supplies people per km² at a 1 km grid; WorldCover supplies 10 m land cover.",
    "Each row of the table is one 500 m cell; the shaded rows are cells that already hold an outlet.",
    "High-population cells with zero outlets are exactly the candidates we later flag."]);

  // ---- 6 Proposed analysis ----
  card(6); head(6, "02 Methodology", "Proposed analysis and why");
  ["ANALYSIS", "WHY", "WHAT WE CAN DECIPHER"].forEach((h, c) => T(6, [1.25, 3.7, 6.05][c], 1.4, 2.3, 0.3, [{ t: h, size: 11, bold: true, color: C.teal }], { name: "ah" + c }));
  [["FaChartLine", "Logistic regression suitability", "Transparent; stable with only 79 outlet cells", "Which surroundings resemble existing outlets; candidate gaps"],
   ["FaCubes", "DBSCAN clustering (radius 300 m, min 3)", "Finds hotspots without fixing their number", "Saturated zones: 17 clusters hold 86 of 149 outlets"],
   ["FaLayerGroup", "K-Means segments (k = 4)", "Groups cells by demand profile", "Market types; silhouette 0.58"],
   ["FaBalanceScale", "Weighted opportunity index", "Explainable ranking users can re-weight", "83 under-served cells to field-check"]].forEach(([ic, a, w, d], i) => {
    const y = 1.8 + i * 1.22;
    R(6, 0.4, y, 8.0, 1.12, i % 2 ? C.white : C.sky, { shape: "roundRect", r: 0.1, name: "ar" + i });
    ICON(6, ic, 0.55, y + 0.25, 0.62, C.white, C.teal, { a: 1 });
    T(6, 1.25, y + 0.08, 2.35, 0.96, [{ t: a, size: 14, bold: true, color: C.navy }], { name: "aa" + i, a: 1, valign: "middle" });
    T(6, 3.7, y + 0.08, 2.2, 0.96, [{ t: w, size: 12, color: C.ink }], { name: "aw" + i, a: 1, valign: "middle" });
    T(6, 6.05, y + 0.08, 2.25, 0.96, [{ t: d, size: 12, bold: true, color: C.ink }], { name: "ad" + i, a: 1, valign: "middle" });
  });
  say(6, ["Four analyses, each with a purpose.",
    "Logistic regression is the main model: transparent and stable with 79 positive cells. It shows what outlet cells look like.",
    "DBSCAN finds competitor hotspots; K-Means groups cells into four market types.",
    "The weighted index is the explainable ranking users can re-weight; it yields the 83 under-served cells."]);

  // ---- 7 Validation design ----
  card(7); head(7, "02 Methodology", "Spatial validation design");
  IMG(7, path.join(ROOT, "Models/figures/spatial_split.png"), 0.4, 1.4, 4.5, 4.5, { name: "split", alt: "Map of spatial train and test blocks" });
  [["6 x 6", "cells per block (3 km)"], ["10 of 49", "blocks held out for test"], ["330 / 17", "test cells / positives"], ["5-fold", "grouped CV, seed 42"]].forEach(([n, l], i) => {
    const y = 1.4 + i * 1.12;
    R(7, 5.15, y, 3.25, 1.02, C.sky, { shape: "roundRect", r: 0.12, name: "vt" + i });
    T(7, 5.3, y + 0.06, 3.0, 0.5, [{ t: n, size: 24, bold: true, color: C.navy, font: HEAD }], { name: "vn" + i, a: 1 });
    T(7, 5.3, y + 0.58, 3.0, 0.35, [{ t: l, size: 12, color: C.grey }], { name: "vl" + i, a: 1 });
  });
  T(7, 0.4, 6.0, 8, 0.6, [{ t: "Whole 3 km blocks, not random cells, are held out, so the model is tested on places it has never seen.", size: 14, italic: true, color: C.navy }], { name: "vfoot", a: 1 });
  say(7, ["Neighbouring cells look alike, so a random split would flatter the model.",
    "We hold out whole 3 km blocks: 10 of 49 blocks, 330 cells with 17 positives.",
    "Tuning uses 5-fold grouped cross-validation; the seed is fixed at 42 for reproducibility."]);

  // ---- 8 Results: models ----
  card(8); head(8, "03 Results", "Held-out accuracy by model"); bigWord(8, "RESULTS");
  T(8, 0.4, 1.35, 5.6, 0.3, [{ t: "Held-out ROC-AUC (1.0 is perfect, 0.5 is chance)", size: 12, color: C.grey }], { name: "c1cap" });
  CHART(8, "bar", [{ name: "ROC-AUC", labels: ["Logistic reg.", "Random forest", "Grad. boosting", "XGBoost"], values: [0.913, 0.918, 0.899, 0.914] }], 0.4, 1.65, 5.6, 3.9, { barDir: "col", chartColors: [C.teal, "9DB4C8", "9DB4C8", "9DB4C8"], valAxisMinVal: 0, valAxisMaxVal: 1, valAxisMajorUnit: 0.25 });
  [["0.913", "ROC-AUC (CI 0.85 to 0.97)"], ["71%", "outlets in top 10% of cells"], ["7.1x", "lift over chance"]].forEach(([n, l], i) => {
    const y = 1.4 + i * 1.4;
    R(8, 6.2, y, 2.2, 1.28, C.sky, { shape: "roundRect", r: 0.12, name: "k" + i });
    T(8, 6.32, y + 0.05, 2.0, 0.6, [{ t: n, size: 30, bold: true, color: C.navy, font: HEAD }], { name: "kn" + i, a: 1 });
    T(8, 6.32, y + 0.68, 2.0, 0.55, [{ t: l, size: 12, color: C.grey }], { name: "kl" + i, a: 1 });
  });
  T(8, 0.4, 5.75, 8, 0.9, [{ t: "Selected: logistic regression (C = 0.01), the simplest model within 0.01 of the best cross-validated ROC-AUC.", size: 14, color: C.ink }], { name: "sel", a: 1 });
  say(8, ["Results. On blocks the model never saw, logistic regression reaches ROC-AUC 0.913, interval 0.85 to 0.97.",
    "71% of outlet cells fall in the top 10% of scored cells: a lift of 7.1 over chance.",
    "Random forest scores 0.918, but the rule picks the simplest model within 0.01 in cross-validation, so logistic regression stays."]);

  // ---- 9 Results: baselines ----
  card(9); head(9, "03 Results", "Beating the baselines?");
  T(9, 0.4, 1.35, 8, 0.3, [{ t: "Held-out ROC-AUC on the same blocks", size: 12, color: C.grey }], { name: "c2cap" });
  CHART(9, "bar", [{ name: "ROC-AUC", labels: ["Random", "Opportunity score*", "Population only", "Built-up only", "Demand index", "Selected model"], values: [0.484, 0.671, 0.851, 0.885, 0.898, 0.913] }], 0.4, 1.65, 8.0, 3.35, { barDir: "bar", chartColors: ["B8C4D0", "B8C4D0", "B8C4D0", "B8C4D0", "9DB4C8", C.teal], valAxisMinVal: 0, valAxisMaxVal: 1, valAxisMajorUnit: 0.25 });
  R(9, 0.4, 5.15, 8.0, 1.4, C.navy, { shape: "roundRect", r: 0.14, name: "calbox" });
  ICON(9, "FaBalanceScale", 0.6, 5.45, 0.8, C.navy, C.amber, { a: 1 });
  T(9, 1.6, 5.22, 6.6, 1.25, [{ t: "Not distinguishable from the hand-weighted demand index", size: 15, bold: true, color: C.white }, { t: "Paired difference +0.015, 95% CI -0.001 to +0.032 (includes zero).  *Score uses competitor counts.", size: 12, color: "CFE3F1" }], { name: "caltext", a: 1, valign: "middle" });
  say(9, ["Honesty slide. The model beats random, population only and built-up only.",
    "Against the hand-weighted demand index the gain is +0.015, and the interval includes zero: we cannot claim it is better.",
    "The opportunity score that uses competitors scores only 0.671, because it penalises exactly the cells where outlets sit."]);

  // ---- 10 Results: importance ----
  card(10); head(10, "03 Results", "What drives suitability");
  T(10, 0.4, 1.35, 5.4, 0.3, [{ t: "Standardised coefficients of the selected model", size: 12, color: C.grey }], { name: "c3cap" });
  CHART(10, "bar", [{ name: "Coefficient", labels: ["Residential density", "Commercial density", "Population density", "log population", "Colleges", "Road density", "Built-up share"], values: [0.005, 0.131, 0.151, 0.205, 0.226, 0.251, 0.277] }], 0.4, 1.65, 5.4, 4.3, { barDir: "bar", chartColors: [C.teal], valAxisMinVal: 0, valAxisMaxVal: 0.3, valAxisMajorUnit: 0.1 });
  [["FaCity", "Built-up share", "0.277 leads"], ["FaRoad", "Road density", "0.251 second"], ["FaUsers", "Residential", "about 0, adds nothing"]].forEach(([ic, a, b], i) => {
    const y = 1.5 + i * 1.5;
    ICON(10, ic, 6.05, y, 0.65, C.white, C.teal, { a: 1 });
    T(10, 6.8, y - 0.05, 1.7, 0.95, [{ t: a, size: 14, bold: true, color: C.navy }, { t: b, size: 12, color: C.grey }], { name: "dr" + i, a: 1 });
  });
  T(10, 0.4, 6.05, 8, 0.6, [{ t: "Urban form (built-up land, roads, colleges) matters more than raw residential counts.", size: 14, italic: true, color: C.navy }], { name: "ifoot", a: 1 });
  say(10, ["Coefficients are on standardised inputs, so they are comparable.",
    "Built-up share 0.277 and road density 0.251 lead, then colleges and population.",
    "Residential density is about zero: it adds nothing once the others are in. Associations, not causes."]);

  // ---- 11 Frontend: overview + map ----
  card(11); head(11, "03 Results", "The frontend: overview and map");
  IMG(11, A("shot_overview.jpg"), 0.4, 1.4, 5.7, 5.7 / 2.188, { name: "shotA", alt: "Overview tab screenshot", border: true });
  IMG(11, A("shot_map.jpg"), 0.4, 4.2, 5.7, 5.7 / 2.378, { name: "shotB", alt: "Opportunity map tab screenshot", border: true });
  [["66 / 263 / 1,229", "high / moderate / low tier cells"], ["83", "under-served cells"], ["8", "weight sliders re-score live"]].forEach(([n, l], i) => {
    const y = 1.4 + i * 1.78;
    R(11, 6.35, y, 2.05, 1.65, C.sky, { shape: "roundRect", r: 0.12, name: "ft" + i });
    T(11, 6.45, y + 0.08, 1.85, 0.7, [{ t: n, size: i === 0 ? 16 : 26, bold: true, color: C.navy, font: HEAD }], { name: "fn" + i, a: 1, valign: "middle" });
    T(11, 6.45, y + 0.82, 1.85, 0.75, [{ t: l, size: 12, color: C.grey }], { name: "fl" + i, a: 1 });
  });
  say(11, ["This is the live website, a static page on GitHub Pages: no server.",
    "Top: the Overview tab with dataset facts. Bottom: the opportunity map coloured by tier.",
    "Sliders re-weight the index live, so a manager can test assumptions."]);

  // ---- 12 Frontend: competitors ----
  card(12); head(12, "03 Results", "Frontend: competitor clusters");
  IMG(12, A("shot_clusters.jpg"), 0.4, 1.4, 8.0, 8.0 / 2.378, { name: "shotC", alt: "Competitor cluster map", border: true });
  [["149", "QSR competitors"], ["17", "DBSCAN clusters"], ["86", "outlets in clusters"], ["300 m", "radius, min 3"]].forEach(([n, l], i) => {
    const x = 0.4 + i * 2.03;
    R(12, x, 5.0, 1.93, 1.45, C.sky, { shape: "roundRect", r: 0.12, name: "ct" + i });
    T(12, x + 0.12, 5.08, 1.7, 0.65, [{ t: n, size: 28, bold: true, color: C.navy, font: HEAD }], { name: "cn" + i, a: 1 });
    T(12, x + 0.12, 5.78, 1.7, 0.6, [{ t: l, size: 12, color: C.grey }], { name: "cl" + i, a: 1 });
  });
  say(12, ["Competitor tab: DBSCAN runs in the browser. Move the radius and minimum-outlet sliders and clusters update.",
    "At 300 m and 3 outlets there are 17 clusters holding 86 of the 149 outlets.",
    "The remaining 63 outlets are isolated: the long tail of sparse places."]);

  // ---- 13 Frontend: models ----
  card(13); head(13, "03 Results", "Frontend: model statistics");
  IMG(13, A("shot_models.jpg"), 0.4, 1.4, 8.0, 8.0 / 2.378, { name: "shotD", alt: "Models tab", border: true });
  [["FaCheckCircle", "ONNX model runs in the browser (onnxruntime-web)"], ["FaFlask", "Matches Python within 7.6e-7 on all 1,558 cells, about 5 ms"], ["FaBalanceScale", "Baselines and 95% intervals shown beside the model"]].forEach(([ic, t], i) => {
    const y = 5.0 + i * 0.58;
    ICON(13, ic, 0.4, y, 0.46, C.white, C.teal, { a: 1 });
    T(13, 1.05, y + 0.02, 7.3, 0.45, [{ t, size: 14, color: C.ink }], { name: "mb" + i, a: 1, valign: "middle" });
  });
  say(13, ["The Models tab publishes every statistic: held-out table, baselines and cross-validation.",
    "The model is exported to ONNX and runs inside the page. Python and browser agree to 7.6e-7.",
    "Showing the weak comparison on the site itself is deliberate."]);

  // ---- 14 Frontend: what-if + analyst ----
  card(14); head(14, "03 Results", "Frontend: what-if and analyst");
  IMG(14, A("shot_whatif.jpg"), 0.4, 1.4, 5.9, 5.9 / 2.378, { name: "shotE", alt: "What-if tab", border: true });
  IMG(14, A("shot_analyst.jpg"), 0.4, 4.1, 5.9, 5.9 / 2.378, { name: "shotF", alt: "Analyst tab", border: true });
  [["1.8%", "suitability of a sparse what-if site"], ["0", "invented answers; analyst cites data or says no"]].forEach(([n, l], i) => {
    const y = 1.4 + i * 2.7;
    R(14, 6.55, y, 1.85, 2.5, C.sky, { shape: "roundRect", r: 0.12, name: "wt" + i });
    T(14, 6.65, y + 0.1, 1.65, 0.8, [{ t: n, size: 30, bold: true, color: C.navy, font: HEAD }], { name: "wn" + i, a: 1 });
    T(14, 6.65, y + 0.95, 1.65, 1.45, [{ t: l, size: 12, color: C.grey }], { name: "wl" + i, a: 1 });
  });
  say(14, ["What-if: set surroundings with sliders and the saved model returns a suitability probability.",
    "The example is a sparse site scoring 1.8%, ranked 793 of 1,558 cells.",
    "The analyst answers only from precomputed data and says so when licensed review data is missing."]);

  // ---- 15 Additional: validation optimism + segments ----
  card(15); head(15, "03 Results", "Why spatial validation matters");
  T(15, 0.4, 1.35, 5.3, 0.3, [{ t: "ROC-AUC: random folds vs spatial blocks", size: 12, color: C.grey }], { name: "c4cap" });
  CHART(15, "bar", [{ name: "Random folds", labels: ["Logistic reg.", "Random forest"], values: [0.9044, 0.9015] }, { name: "Spatial blocks", labels: ["Logistic reg.", "Random forest"], values: [0.8955, 0.8856] }], 0.4, 1.65, 5.3, 3.2, { barDir: "col", chartColors: ["9DB4C8", C.teal], valAxisMinVal: 0, valAxisMaxVal: 1, valAxisMajorUnit: 0.25, showLegend: true, legendPos: "b" });
  [["+0.009", "optimism, logistic"], ["+0.016", "optimism, forest"]].forEach(([n, l], i) => {
    R(15, 5.95, 1.5 + i * 1.7, 2.45, 1.55, C.sky, { shape: "roundRect", r: 0.12, name: "ot" + i });
    T(15, 6.07, 1.58 + i * 1.7, 2.2, 0.7, [{ t: n, size: 30, bold: true, color: C.coral, font: HEAD }], { name: "on" + i, a: 1 });
    T(15, 6.07, 2.3 + i * 1.7, 2.2, 0.6, [{ t: l, size: 12, color: C.grey }], { name: "ol" + i, a: 1 });
  });
  T(15, 0.4, 5.0, 8, 0.3, [{ t: "Market segments (K-Means, k = 4)", size: 13, bold: true, color: C.teal }], { name: "kcap", a: 1 });
  [["0.58", "silhouette"], ["0.97", "Davies-Bouldin"], ["0.98", "stability (ARI)"]].forEach(([n, l], i) => {
    const x = 0.4 + i * 2.72;
    R(15, x, 5.4, 2.55, 1.2, C.sky, { shape: "roundRect", r: 0.12, name: "kt" + i });
    T(15, x + 0.12, 5.45, 2.3, 0.6, [{ t: n, size: 26, bold: true, color: C.navy, font: HEAD }], { name: "kn" + i, a: 1 });
    T(15, x + 0.12, 6.05, 2.3, 0.45, [{ t: l, size: 12, color: C.grey }], { name: "kl" + i, a: 1 });
  });
  say(15, ["Extra analysis: how much does validation design matter on this data?",
    "Random folds give 0.904 for logistic and 0.902 for forest; spatial blocks give 0.896 and 0.886: optimism of 0.009 and 0.016.",
    "Small here, but it would be hidden without the spatial test.",
    "Segments: four market types with silhouette 0.58 and very stable across seeds."]);

  // ---- 16 Comparison with prior studies ----
  card(16); head(16, "03 Results", "Compared with prior studies");
  const cmp = [["Aspect", "Zhao et al. 2023", "Karamshuk et al. 2013", "This study"],
    ["Target", "Cell holds a coffee shop", "Rank areas by check-in popularity", "Cell holds a QSR outlet"],
    ["Sample", "5,508 cells; 922 positive", "37,442 venues in New York", "1,558 cells; 79 positive"],
    ["Validation", "70/30 split, 50 runs; spatial handling not stated", "Geographic CV reported; not assessed here", "3 km blocks; 20% held out; 5-fold grouped"],
    ["Uncertainty", "No intervals in text reviewed", "No intervals in text reviewed", "Block-bootstrap 95% CI; paired difference"],
    ["Baselines", "Two linear regressions", "Random ranker; single features", "Random, single-feature, hand-weighted"],
    ["Open code", "Not stated", "Not stated", "Data, notebook, model and site public"]];
  const crow = cmp.map((r, ri) => r.map((t, c) => ({ text: t, options: ri === 0 ? { bold: true, color: C.white, fill: { color: c === 3 ? C.teal : C.navy }, fontSize: 12, align: "center" } : { fontSize: 11, color: C.ink, bold: c === 0, fill: { color: c === 3 ? C.mint : (ri % 2 ? C.white : C.sky) } } })));
  TABLE(16, crow, 0.4, 1.45, 8.0, { colW: [1.2, 2.3, 2.3, 2.2], rowH: 0.72, h: 5.0 });
  say(16, ["Compared on design and reporting, not on accuracy: cities, targets and metrics differ.",
    "Our differences: spatially separated test blocks, intervals on every number, explicit leakage control, and open data and code.",
    "The weaker side: only 79 positive cells and one held-out split, so our intervals are wide."]);

  // ---- 17 Conclusion ----
  card(17); head(17, "04 Conclusion", "Conclusion"); bigWord(17, "CONCLUSION");
  [["0.913", "held-out ROC-AUC"], ["71%", "recall in top 10%"], ["149", "competitors found (35 in OSM alone)"]].forEach(([n, l], i) => {
    const x = 0.4 + i * 2.72;
    R(17, x, 1.45, 2.55, 1.75, C.navy, { shape: "roundRect", r: 0.14, name: "cc" + i });
    T(17, x + 0.15, 1.55, 2.3, 0.8, [{ t: n, size: 34, bold: true, color: C.amber, font: HEAD }], { name: "cn" + i, a: 1 });
    T(17, x + 0.15, 2.4, 2.3, 0.75, [{ t: l, size: 13, color: "CFE3F1" }], { name: "cl" + i, a: 1 });
  });
  [["FaMapMarkerAlt", "An open pipeline merges four sources into 1,558 scored cells."], ["FaBalanceScale", "The model matches a hand-weighted demand index; it does not clearly beat it."], ["FaBinoculars", "It predicts where outlets are, not sales: candidate gaps need field checks."]].forEach(([ic, t], i) => {
    const y = 3.55 + i * 1.0;
    ICON(17, ic, 0.4, y, 0.68, C.white, i === 1 ? C.amber : C.teal, { a: 1 });
    T(17, 1.3, y, 7.1, 0.7, [{ t, size: 15, color: C.ink }], { name: "cb" + i, a: 1, valign: "middle" });
  });
  say(17, ["Three numbers: ROC-AUC 0.913, 71% recall in the top decile, and 149 competitors found against 35 in OpenStreetMap alone.",
    "The honest finding: the model matches, but does not clearly beat, a hand-weighted demand index.",
    "Practical use: a ranked list of candidate gaps for field verification, not a sales forecast."]);

  // ---- 18 Limitations ----
  card(18); head(18, "05 Limitations", "Limitations");
  [["FaTh", "Small positives", "79 outlet cells; 17 in the test blocks, so intervals are wide"], ["FaStore", "Presence, not sales", "No revenue or footfall data; suitability is not profit"],
   ["FaDatabase", "Third-party records", "Places are not field-verified; Overture can be stale"], ["FaGlobeAsia", "One city, one snapshot", "Generalisation beyond Bhubaneswar is untested"]].forEach(([ic, a, b], i) => {
    const y = 1.5 + i * 1.3;
    R(18, 0.4, y, 8.0, 1.15, i % 2 ? C.white : C.sky, { shape: "roundRect", r: 0.1, name: "lm" + i });
    ICON(18, ic, 0.6, y + 0.25, 0.65, C.white, C.coral, { a: 1 });
    T(18, 1.5, y + 0.08, 6.8, 1.0, [{ t: a, size: 16, bold: true, color: C.navy }, { t: b, size: 14, color: C.ink }], { name: "lt" + i, a: 1, valign: "middle" });
  });
  say(18, ["Four plain limits.", "Only 79 outlet cells, 17 in the test blocks: our intervals are wide.",
    "We predict presence, not sales. Records are third-party and unverified. One city only."]);

  // ---- 19 Future work ----
  card(19); head(19, "06 Future work", "Future work"); bigWord(19, "NEXT");
  [["Field-verify a sample of the 83 under-served cells", "FaBinoculars"], ["Add outcome data (sales, footfall) to move from presence to performance", "FaChartLine"],
   ["Repeat in more cities with spatial blocks", "FaGlobeAsia"], ["Add licensed reviews and DistilBERT sentiment", "FaSearch"], ["Refresh the pipeline on a schedule and track change", "FaRocket"]].forEach(([t, ic], i) => {
    const y = 1.5 + i * 1.04;
    R(19, 0.4, y, 8.0, 0.92, i % 2 ? C.white : C.sky, { shape: "roundRect", r: 0.1, name: "fw" + i });
    T(19, 0.55, y + 0.12, 0.65, 0.65, [{ t: String(i + 1), size: 30, bold: true, color: C.teal, font: HEAD }], { name: "fnum" + i, a: 1, valign: "middle" });
    ICON(19, ic, 1.25, y + 0.14, 0.64, C.white, C.teal, { a: 1 });
    T(19, 2.1, y + 0.06, 6.2, 0.8, [{ t, size: 15, color: C.ink }], { name: "ft" + i, a: 1, valign: "middle" });
  });
  say(19, ["Each direction answers a limitation.", "First, field-verify a sample of the 83 gaps.",
    "Second, add sales or footfall to move from presence to performance. Third, more cities.",
    "Fourth, licensed reviews with a language model for sentiment. Fifth, scheduled refresh."]);

  // ---- 20 Thank you ----
  card(20, C.navy);
  T(20, 0.5, 0.6, 7.8, 1.0, [{ t: "Thank you", size: 52, bold: true, color: C.white, font: HEAD }], { name: "ty", a: 1 });
  T(20, 0.5, 1.6, 7.8, 0.6, [{ t: "Any questions?", size: 26, color: C.amber, bold: true }], { name: "q", a: 1 });
  IMG(20, A("hamster_disco.gif"), 2.4, 2.35, 4.0, 4.0, { name: "hamster", alt: "Hamster dancing in a disco" });
  T(20, 0.5, 6.35, 7.8, 0.35, [{ t: "Live site: heathbrew.github.io/geomarket-ai   |   Ayushman Pranav, IMI Bhubaneswar", size: 12, color: "CFE3F1" }], { name: "contact" });
  say(20, ["Thank you. The data, notebook, saved model and website are public, so every number can be re-run.",
    "Questions welcome: ask about validation, the baselines, or how to extend it to another city.",
    "Disco hamster is here to keep the Q&A calm."]);
}

// =====================================================================
// CAMERA / TRANSFORM
// =====================================================================
const rad = (d) => d * Math.PI / 180;
const norm = (d) => ((d % 360) + 360) % 360;
function place(F, it, cam) {
  const th = rad(F.rot), cs = Math.cos(th), sn = Math.sin(th);
  const dx = it.x + it.w / 2 - FW / 2, dy = it.y + it.h / 2 - FH / 2;
  const px = F.cx + dx * cs - dy * sn, py = F.cy + dx * sn + dy * cs;
  const ux = px - cam.cx, uy = py - cam.cy, c = rad(-cam.rot), cc = Math.cos(c), ss = Math.sin(c);
  const vx = ux * cc - uy * ss, vy = ux * ss + uy * cc;
  const sx = VCX + vx * cam.z, sy = VCY + vy * cam.z;
  return { x: sx - it.w * cam.z / 2, y: sy - it.h * cam.z / 2, w: it.w * cam.z, h: it.h * cam.z, rot: F.rot - cam.rot, cxs: sx, cys: sy };
}
function frameCentreOnScreen(F, cam) {
  const ux = F.cx - cam.cx, uy = F.cy - cam.cy, c = rad(-cam.rot), cc = Math.cos(c), ss = Math.sin(c);
  return [VCX + (ux * cc - uy * ss) * cam.z, VCY + (ux * ss + uy * cc) * cam.z];
}

// slide plan
const PLAN = [];
for (let i = 0; i <= 2; i++) PLAN.push({ kind: "frame", i });
PLAN.push({ kind: "over", set: [3, 4, 5, 6, 7], say: ["Let us zoom out. This is the methodology district of the canvas.", "Five stops: literature, research design, dataset, analysis, validation.", "The thin path shows the order we will travel."] });
for (let i = 3; i <= 7; i++) PLAN.push({ kind: "frame", i });
PLAN.push({ kind: "over", set: [8, 9, 10, 11, 12, 13, 14, 15, 16], say: ["Zoom out again: the results district.", "Model accuracy, baselines, drivers, then the working frontend, then extra analysis and prior studies."] });
for (let i = 8; i <= 16; i++) PLAN.push({ kind: "frame", i });
for (let i = 17; i <= 19; i++) PLAN.push({ kind: "frame", i });
PLAN.push({ kind: "over", set: Array.from({ length: 21 }, (_, i) => i), say: ["The whole journey on one infinite canvas.", "Every slide was a camera view of this single map.", "One last stop: questions."] });
PLAN.push({ kind: "frame", i: 20 });

function cameraFor(p) {
  if (p.kind === "frame") { const F = frames[p.i]; return { cx: F.cx, cy: F.cy, rot: F.rot, z: 1 }; }
  const xs = p.set.map(i => frames[i].cx), ys = p.set.map(i => frames[i].cy);
  const minx = Math.min(...xs) - FW / 2 - 1.5, maxx = Math.max(...xs) + FW / 2 + 1.5, miny = Math.min(...ys) - FH / 2 - 2.6, maxy = Math.max(...ys) + FH / 2 + 1.5;
  const z = Math.min(FW / (maxx - minx), FH / (maxy - miny)) * 0.94;
  return { cx: (minx + maxx) / 2, cy: (miny + maxy) / 2, rot: 0, z };
}

// =====================================================================
async function main() {
  buildFrames();
  for (const e of ICONS) e.data = await iconPng(e.name, e.color);
  const pres = new pptxgen();
  pres.layout = "LAYOUT_WIDE";
  pres.title = "GeoMarket AI - infinite canvas conference presentation";
  pres.author = "Ayushman Pranav";
  pres.theme = { headFontFace: HEAD, bodyFontFace: BODY };
  const N = PLAN.length;
  const slideMeta = [];

  PLAN.forEach((p, k) => {
    const slide = pres.addSlide();
    slide.background = { color: C.bg };
    const cam = cameraFor(p);
    const visible = new Set();
    frames.forEach(F => {
      const [sx, sy] = frameCentreOnScreen(F, cam);
      const r = Math.hypot(FW, FH) / 2 * cam.z + 1;
      if (sx + r > -1 && sx - r < SLIDE_W + 1 && sy + r > -1 && sy - r < SLIDE_H + 1) visible.add(F.i);
    });
    const own = p.kind === "frame" ? p.i : -1;
    const near = new Set(visible);
    if (own >= 0) { near.add(own); if (own > 0) near.add(own - 1); if (own < NFR - 1) near.add(own + 1); }

    // path connectors (decor, behind everything)
    for (let i = 0; i < NFR - 1; i++) {
      if (!(near.has(i) && near.has(i + 1))) continue;
      const A_ = frames[i], B_ = frames[i + 1];
      const mx = (A_.cx + B_.cx) / 2, my = (A_.cy + B_.cy) / 2, len = Math.hypot(B_.cx - A_.cx, B_.cy - A_.cy), ang = Math.atan2(B_.cy - A_.cy, B_.cx - A_.cx) * 180 / Math.PI;
      const c = rad(-cam.rot), ux = mx - cam.cx, uy = my - cam.cy;
      const vx = ux * Math.cos(c) - uy * Math.sin(c), vy = ux * Math.sin(c) + uy * Math.cos(c);
      const sx = VCX + vx * cam.z, sy = VCY + vy * cam.z, L = len * cam.z, H = 0.12 * cam.z + 0.01;
      slide.addShape(pres.ShapeType.rect, { x: sx - L / 2, y: sy - H / 2, w: L, h: H, rotate: norm(ang - cam.rot), fill: { color: "1F3F5E" }, line: { color: "1F3F5E", width: 0 }, objectName: `!!path${i}` });
    }

    // collect and draw items by layer
    const todo = [];
    near.forEach(fi => frames[fi].items.forEach(it => todo.push(it)));
    todo.sort((a, b) => (a.layer ?? 2) - (b.layer ?? 2) || a.fi - b.fi);
    const animList = [];
    let animN = 0;
    const dirs = ["L", "R", "B", "T"];
    todo.forEach(it => {
      const F = frames[it.fi];
      const pl = place(F, it, cam);
      const isOwn = it.fi === own;
      // cull: not near-sequence frames and fully off-screen
      const forced = own >= 0 && Math.abs(it.fi - own) <= 1;
      const rr = Math.hypot(pl.w, pl.h) / 2;
      if (!forced && (pl.cxs + rr < -0.5 || pl.cxs - rr > SLIDE_W + 0.5 || pl.cys + rr < -0.5 || pl.cys - rr > SLIDE_H + 0.5)) return;
      const nm = `!!f${it.fi}_${it.name || it.id}`;
      const upright = Math.abs(pl.rot) < 0.01 && Math.abs(cam.z - 1) < 0.001;
      if (it.flat && !upright) return;
      if (it.k === "rect") {
        const shape = it.shape === "ellipse" ? pres.ShapeType.ellipse : (it.shape === "roundRect" || it.r ? pres.ShapeType.roundRect : pres.ShapeType.rect);
        const o = { x: pl.x, y: pl.y, w: pl.w, h: pl.h, rotate: norm(pl.rot), fill: { color: it.fill }, line: { color: it.fill, width: 0 }, objectName: nm };
        if (shape === pres.ShapeType.roundRect) o.rectRadius = Math.min((it.r || 0.12) * cam.z, Math.min(pl.w, pl.h) / 2);
        if (it.text) {
          slide.addText(it.text.t, { ...o, shape, fontSize: Math.max(1, +(it.text.size * cam.z).toFixed(1)), bold: it.text.bold, color: it.text.color, fontFace: BODY, align: "center", valign: "middle", margin: 0, isTextBox: false });
        } else slide.addShape(shape, o);
      } else if (it.k === "text") {
        const runs = it.paras.map((pp, i, arr) => ({ text: pp.t, options: { fontSize: Math.max(1, +((pp.size || 14) * cam.z).toFixed(1)), bold: !!pp.bold, italic: !!pp.italic, color: pp.color || C.ink, fontFace: pp.font || BODY, align: pp.align || it.align || "left", breakLine: i < arr.length - 1, paraSpaceAfter: 2 * cam.z } }));
        slide.addText(runs, { x: pl.x, y: pl.y, w: pl.w, h: pl.h, rotate: norm(pl.rot), valign: it.valign || "top", margin: 0, objectName: nm, isTextBox: true, fit: "none", wrap: it.paras[0].size >= 80 ? false : true });
      } else if (it.k === "icon") {
        slide.addImage({ data: it.data, x: pl.x, y: pl.y, w: pl.w, h: pl.h, rotate: norm(pl.rot), objectName: nm, altText: "icon" });
      } else if (it.k === "img") {
        const o = { path: it.path, x: pl.x, y: pl.y, w: pl.w, h: pl.h, rotate: norm(pl.rot), objectName: nm, altText: it.alt || "image" };
        if (it.border) o.line = { color: "B8C4D0", width: 1 };
        slide.addImage(o);
      } else if (it.k === "chart") {
        slide.addChart(it.type === "bar" ? pres.charts.BAR : pres.charts.BAR, it.data, { x: pl.x, y: pl.y, w: pl.w, h: pl.h, objectName: nm,
          showTitle: false, showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: it.opts.valAxisMaxVal === 0.3 ? "0.000" : "0.000", dataLabelFontSize: 11, dataLabelColor: C.ink, dataLabelFontFace: "Calibri",
          catAxisLabelFontSize: 11, catAxisLabelColor: C.ink, catAxisLabelFontFace: "Calibri", valAxisLabelFontSize: 10, valAxisLabelColor: C.grey, valAxisLabelFontFace: "Calibri",
          valGridLine: { color: "DCE4EC", size: 0.75 }, catGridLine: { style: "none" }, showLegend: !!it.opts.showLegend, legendFontSize: 11, legendFontFace: "Calibri", legendColor: C.ink, ...it.opts, barGapWidthPct: 60 });
      } else if (it.k === "table") {
        slide.addTable(it.rows, { x: pl.x, y: pl.y, w: pl.w, colW: it.opts.colW, rowH: it.opts.rowH, fontFace: BODY, border: { type: "solid", color: "FFFFFF", pt: 1 }, margin: 0.05, valign: "middle", objectName: nm, autoPage: false });
      }
      if (isOwn && it.a) animList.push({ name: nm, dir: dirs[animN++ % 4], sp: it.k === "text" || it.k === "rect" });
    });

    // speaker panel (fixed, drawn last)
    const bullets = (p.kind === "frame" ? SPEAK[p.i] : p.say);
    slide.addShape(pres.ShapeType.roundRect, { x: 9.5, y: 0.35, w: 3.45, h: 6.8, rectRadius: 0.15, fill: { color: C.navy }, line: { color: C.navy, width: 0 }, objectName: "!!speaker_panel" });
    slide.addText(bullets.map((b, i) => ({ text: b, options: { bullet: { indent: 14 }, breakLine: i < bullets.length - 1, paraSpaceAfter: 9 } })), { x: 9.7, y: 0.6, w: 3.05, h: 6.05, fontSize: 13, color: C.white, fontFace: BODY, valign: "top", margin: 0, objectName: "!!speaker_text", isTextBox: true, fit: "none" });
    slide.addText(`${k + 1} / ${N}`, { x: 9.7, y: 6.75, w: 3.05, h: 0.3, fontSize: 10, color: "9DB4C8", align: "right", fontFace: BODY, margin: 0, objectName: "!!speaker_num", isTextBox: true });
    slide.addNotes(bullets.join("\n"));
    slideMeta.push({ anim: animList, morph: k > 0 });
  });

  await pres.writeFile({ fileName: OUT });

  // ---------- post-process: Morph transitions + fly-in animations ----------
  const zip = await JSZip.loadAsync(fs.readFileSync(OUT));
  const MORPH = `<mc:AlternateContent xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006"><mc:Choice xmlns:p159="http://schemas.microsoft.com/office/powerpoint/2015/09/main" Requires="p159"><p:transition spd="slow" xmlns:p14="http://schemas.microsoft.com/office/powerpoint/2010/main" p14:dur="1800"><p159:morph option="byObject"/></p:transition></mc:Choice><mc:Fallback><p:transition spd="slow"><p:fade/></p:transition></mc:Fallback></mc:AlternateContent>`;
  const SUB = { L: 8, R: 2, T: 1, B: 4 };
  const START = { L: ["0-#ppt_w/2", "#ppt_y"], R: ["1+#ppt_w/2", "#ppt_y"], T: ["#ppt_x", "0-#ppt_h/2"], B: ["#ppt_x", "1+#ppt_h/2"] };
  function timing(items, idOf) {
    let id = 4; const bld = [];
    const eff = items.map((it, i) => {
      const sid = idOf[it.name]; if (!sid) return "";
      const [x0, y0] = START[it.dir];
      const tgt = `<p:tgtEl><p:spTgt spid="${sid}"/></p:tgtEl>`;
      if (it.sp) bld.push(`<p:bldP spid="${sid}" grpId="0" animBg="1"/>`);
      return `<p:par><p:cTn id="${++id}" presetID="2" presetClass="entr" presetSubtype="${SUB[it.dir]}" fill="hold"${it.sp ? ' grpId="0"' : ""} nodeType="${i === 0 ? "afterEffect" : "withEffect"}"><p:stCondLst><p:cond delay="${300 + i * 140}"/></p:stCondLst><p:childTnLst>` +
        `<p:set><p:cBhvr><p:cTn id="${++id}" dur="1" fill="hold"><p:stCondLst><p:cond delay="0"/></p:stCondLst></p:cTn>${tgt}<p:attrNameLst><p:attrName>style.visibility</p:attrName></p:attrNameLst></p:cBhvr><p:to><p:strVal val="visible"/></p:to></p:set>` +
        `<p:anim calcmode="lin" valueType="num"><p:cBhvr additive="base"><p:cTn id="${++id}" dur="700" fill="hold"/>${tgt}<p:attrNameLst><p:attrName>ppt_x</p:attrName></p:attrNameLst></p:cBhvr><p:tavLst><p:tav tm="0"><p:val><p:strVal val="${x0}"/></p:val></p:tav><p:tav tm="100000"><p:val><p:strVal val="#ppt_x"/></p:val></p:tav></p:tavLst></p:anim>` +
        `<p:anim calcmode="lin" valueType="num"><p:cBhvr additive="base"><p:cTn id="${++id}" dur="700" fill="hold"/>${tgt}<p:attrNameLst><p:attrName>ppt_y</p:attrName></p:attrNameLst></p:cBhvr><p:tavLst><p:tav tm="0"><p:val><p:strVal val="${y0}"/></p:val></p:tav><p:tav tm="100000"><p:val><p:strVal val="#ppt_y"/></p:val></p:tav></p:tavLst></p:anim>` +
        `</p:childTnLst></p:cTn></p:par>`;
    }).join("");
    if (!eff) return "";
    return `<p:timing><p:tnLst><p:par><p:cTn id="1" dur="indefinite" restart="never" nodeType="tmRoot"><p:childTnLst><p:seq concurrent="1" nextAc="seek"><p:cTn id="2" dur="indefinite" nodeType="mainSeq"><p:childTnLst><p:par><p:cTn id="3" fill="hold"><p:stCondLst><p:cond delay="indefinite"/><p:cond evt="onBegin" delay="0"><p:tn val="2"/></p:cond></p:stCondLst><p:childTnLst><p:par><p:cTn id="4" fill="hold"><p:stCondLst><p:cond delay="0"/></p:stCondLst><p:childTnLst>${eff}</p:childTnLst></p:cTn></p:par></p:childTnLst></p:cTn></p:par></p:childTnLst></p:cTn><p:prevCondLst><p:cond evt="onPrev" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:prevCondLst><p:nextCondLst><p:cond evt="onNext" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:nextCondLst></p:seq></p:childTnLst></p:cTn></p:par></p:tnLst>${bld.length ? `<p:bldLst>${bld.join("")}</p:bldLst>` : ""}</p:timing>`;
  }
  let nAnim = 0;
  for (let k = 0; k < N; k++) {
    const f = `ppt/slides/slide${k + 1}.xml`;
    let xml = await zip.file(f).async("string");
    const idOf = {};
    for (const m of xml.matchAll(/<p:cNvPr id="(\d+)" name="([^"]*)"/g)) idOf[m[2]] = m[1];
    const meta = slideMeta[k];
    const tim = timing(meta.anim, idOf);
    nAnim += meta.anim.length;
    const add = ((meta.morph && !process.env.NO_MORPH) ? MORPH : "") + (process.env.NO_TIM ? "" : tim);
    xml = xml.replace(/<\/p:sld>\s*$/, add + "</p:sld>");
    zip.file(f, xml);
  }
  const clean = new JSZip();
  for (const n of Object.keys(zip.files)) { if (!zip.files[n].dir) clean.file(n, await zip.files[n].async("nodebuffer"), { createFolders: false }); }
  fs.writeFileSync(OUT, await clean.generateAsync({ type: "nodebuffer", compression: "DEFLATE" }));
  console.log("slides:", N, "animated objects:", nAnim, "->", OUT);
}
main().catch(e => { console.error(e); process.exit(1); });
