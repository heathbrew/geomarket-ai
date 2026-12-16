/** GeoMarket AI static site: loads precomputed real data and the models saved by the training notebook. */
import { analyse, extractEntities } from './text.js';
import { ask } from './analyst.js';
import { detectChanges } from './change.js';
import { dbscan, summarize } from './dbscan.js';
import { fromTable } from './geo.js';
import { assignSegment, loadModels, modelUrl, predict } from './model.js';
import { buildReport } from './report.js';
import { effectiveWeights, rescore } from './scoring.js';

const $ = (s, r = document) => r.querySelector(s);
const CENTER = [20.2961, 85.8245];
const TIER = { high: '#22c55e', moderate: '#facc15', low: '#94a3b8' };
const SEG = ['#3b82f6', '#f97316', '#a855f7', '#14b8a6'];
const PALETTE = ['#f43f5e', '#3b82f6', '#a855f7', '#f97316', '#14b8a6', '#ec4899', '#84cc16', '#0ea5e9', '#eab308', '#6366f1'];

/** Build DOM safely: data never goes through innerHTML. */
function el(tag, props = {}, ...kids) {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (k === 'text') n.textContent = v; else n.setAttribute(k, v);
  }
  n.append(...kids);
  return n;
}
const say = (node, text, cls = '') => node.replaceChildren(el('div', { text, class: cls }));
const fmt = (v, d = 2) => (v == null || Number.isNaN(v) ? '-' : Number(v).toFixed(d));
function fillTable(tbody, rows, onClick) {
  tbody.replaceChildren(...rows.map((cells) => {
    const tr = el('tr', onClick ? { class: 'click' } : {}, ...cells.map((c) => el('td', { text: String(c) })));
    if (onClick) tr.addEventListener('click', () => onClick(cells));
    return tr;
  }));
}
function plainTable(header, rows) {
  return el('table', {}, el('thead', {}, el('tr', {}, ...header.map((h) => el('th', { text: h })))),
    el('tbody', {}, ...rows.map((r) => el('tr', {}, ...r.map((c) => el('td', { text: String(c) }))))));
}
const ramp = (t, a, b) => {
  t = Math.max(0, Math.min(1, t));
  const h = (c) => [1, 3, 5].map((i) => parseInt(c.slice(i, i + 2), 16));
  const [x, y] = [h(a), h(b)];
  return `rgb(${x.map((v, i) => Math.round(v + (y[i] - v) * t)).join(',')})`;
};

const S = { meta: null, cells: [], scored: [], pois: [], competitors: [], models: null, overrides: {}, weights: {},
            suit: null, suitRank: null, seg: null, maps: {}, layers: {} };

async function getJson(path) {
  const r = await fetch(path);
  if (!r.ok) throw new Error(`${path}: HTTP ${r.status}`);
  return r.json();
}

// ------------------------------------------------------------------ tabs
function show(id) {
  document.querySelectorAll('.screen').forEach((s) => s.classList.toggle('on', s.id === id));
  document.querySelectorAll('#tabs button').forEach((b) => b.setAttribute('aria-selected', String(b.dataset.s === id)));
  if (id === 'opportunity') initOppMap();
  if (id === 'competitors') initCompMap();
  setTimeout(() => Object.values(S.maps).forEach((m) => m.invalidateSize()), 60);
}
$('#tabs').addEventListener('click', (e) => e.target.dataset.s && show(e.target.dataset.s));

function makeMap(id) {
  if (typeof L === 'undefined') { say($(`#${id}`), 'The map library could not be loaded.', 'err'); return null; }
  const m = L.map(id).setView(CENTER, 12);
  L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', { maxZoom: 19, attribution: '© OpenStreetMap contributors' }).addTo(m);
  S.maps[id] = m;
  return m;
}

// ------------------------------------------------------------------ scoring state
function recompute() {
  S.weights = effectiveWeights(S.meta.features, S.overrides);
  S.scored = rescore(S.cells, S.weights, S.meta.thresholds);
  const counts = { high: 0, moderate: 0, low: 0 };
  S.scored.forEach((c) => { if (c.tier in counts) counts[c.tier]++; });
  $('#tier-counts').textContent = `${counts.high} high · ${counts.moderate} moderate · ${counts.low} low · ${S.meta.underserved} under-served (flag fixed at default weights)`;
  drawCells();
  const top = [...S.scored].sort((a, b) => b.score - a.score).slice(0, 10);
  fillTable($('#top-table tbody'), top.map((c) => [c.grid_id, c.score.toFixed(1), c.tier + (c.underserved ? ' · under-served' : ''),
    S.suit ? `${(S.suit[c.idx] * 100).toFixed(1)}%` : '-']), (r) => report(r[0]));
}

function buildWeightControls() {
  const box = $('#weights');
  box.replaceChildren();
  for (const f of S.meta.features) {
    if (!f.active) {
      box.append(el('div', { class: 'wrow muted' }, el('span', { text: f.label }), el('span', { text: 'switched off (no variation in the data)' }), el('span')));
      continue;
    }
    const out = el('span', { id: `w-${f.id}`, text: '' });
    const input = el('input', { type: 'range', min: '0', max: '0.4', step: '0.01', value: String(f.weight), 'aria-label': f.label });
    input.addEventListener('input', () => { S.overrides[f.id] = Number(input.value); updateWeightLabels(); recompute(); });
    box.append(el('div', { class: 'wrow' }, el('span', { text: f.label }), input, out));
  }
  updateWeightLabels();
}
function updateWeightLabels() {
  const w = effectiveWeights(S.meta.features, S.overrides);
  for (const f of S.meta.features) { const o = $(`#w-${f.id}`); if (o) o.textContent = `${(w[f.id] * 100).toFixed(0)}%`; }
}
$('#reset-weights').addEventListener('click', () => { S.overrides = {}; buildWeightControls(); recompute(); });

// ------------------------------------------------------------------ opportunity map
function cellStyle(c, layer) {
  let fill, op = 0.55;
  if (layer === 'score') { fill = TIER[c.tier] ?? '#94a3b8'; op = c.tier === 'low' ? 0.18 : 0.55; }
  else if (layer === 'suitability') { fill = ramp((S.suit?.[c.idx] ?? 0) / S.suitMax, '#e0f2fe', '#1d4ed8'); op = 0.6; }
  else if (layer === 'gap') { const v = c.competitor_count === 0 ? (S.suit?.[c.idx] ?? 0) : 0; fill = ramp(v / S.suitMax, '#f5f3ff', '#7e22ce'); op = v > 0.02 ? 0.65 : 0.12; }
  else if (layer === 'segment') { fill = SEG[S.seg?.[c.idx] ?? 0]; op = 0.5; }
  else { fill = ramp(c.builtup_share, '#ecfccb', '#14532d'); op = 0.6; }
  return { color: c.underserved && layer === 'score' ? '#ffffff' : fill, weight: c.underserved && layer === 'score' ? 2 : 0.4, fillColor: fill, fillOpacity: op };
}
function legend(layer) {
  const items = {
    score: [['high', TIER.high], ['moderate', TIER.moderate], ['low', TIER.low]],
    suitability: [['low', '#e0f2fe'], ['high', '#1d4ed8']], gap: [['no gap', '#f5f3ff'], ['suitable, no outlet', '#7e22ce']],
    segment: (S.models?.segments?.names ?? ['0', '1', '2', '3']).map((n, i) => [n, SEG[i]]), builtup: [['0%', '#ecfccb'], ['100%', '#14532d']],
  }[layer];
  $('#legend').replaceChildren(...items.map(([n, c]) => el('span', {}, el('span', { class: 'sw', style: `background:${c}` }), n)));
  if (layer === 'score') $('#legend').append(el('span', { text: 'white outline = under-served' }));
}
function drawCells() {
  const m = S.maps['map-opp']; if (!m) return;
  const layer = $('#layer').value;
  S.layers.cells?.remove();
  S.layers.cells = L.layerGroup().addTo(m);
  for (const c of S.scored) {
    const r = L.rectangle([[c.south, c.west], [c.north, c.east]], cellStyle(c, layer));
    r.bindTooltip(`${c.grid_id}: ${c.score.toFixed(1)}${S.suit ? ` · suitability ${(S.suit[c.idx] * 100).toFixed(1)}%` : ''}`);
    r.on('click', () => report(c.grid_id));
    r.addTo(S.layers.cells);
  }
  legend(layer);
}
function drawCompetitorsOnOpp() {
  const m = S.maps['map-opp']; if (!m) return;
  S.layers.compOpp?.remove();
  if (!$('#show-comp').checked) return;
  S.layers.compOpp = L.layerGroup().addTo(m);
  for (const p of S.competitors) L.circleMarker([p.latitude, p.longitude], { radius: 4, color: '#111', weight: 1, fillColor: '#f43f5e', fillOpacity: 0.9 }).bindTooltip(p.name || p.category).addTo(S.layers.compOpp);
}
function initOppMap() {
  if (S.maps['map-opp'] || !S.meta) return;
  if (!makeMap('map-opp')) return;
  drawCells(); drawCompetitorsOnOpp();
}
$('#layer').addEventListener('change', drawCells);
$('#show-comp').addEventListener('change', drawCompetitorsOnOpp);

function report(gridId) {
  const cell = S.scored.find((c) => c.grid_id === gridId); if (!cell) return;
  const suit = S.suit ? S.suit[cell.idx] : null;
  const r = buildReport(cell, { weights: S.weights, features: S.meta.features, competitors: S.competitors, meta: S.meta,
    suitability: suit, suitabilityRank: suit != null ? S.suitRank[cell.idx] : null, nCells: S.cells.length });
  $('#report-hint').textContent = `Report for ${gridId}`;
  $('#report-card').replaceChildren(...r.card.map((t) => el('li', { text: t })));
  const pre = $('#report'); pre.textContent = r.markdown; pre.hidden = false;
  const m = S.maps['map-opp']; if (m) m.panTo([cell.latitude, cell.longitude]);
}

// ------------------------------------------------------------------ competitors
function initCompMap() {
  if (!S.meta) return;
  if (!S.maps['map-comp']) makeMap('map-comp');
  runClusters();
}
function runClusters() {
  const m = S.maps['map-comp']; if (!m) return;
  const eps = Number($('#eps').value), minPts = Number($('#minpts').value);
  $('#eps-v').textContent = eps; $('#minpts-v').textContent = minPts;
  const pts = S.competitors.map((p) => ({ lat: p.latitude, lon: p.longitude }));
  const labels = dbscan(pts, eps, minPts);
  const cl = summarize(pts, labels);
  S.layers.comp?.remove(); S.layers.comp = L.layerGroup().addTo(m);
  S.competitors.forEach((p, i) => {
    const c = labels[i];
    L.circleMarker([p.latitude, p.longitude], { radius: 6, color: '#222', weight: 1, fillColor: c >= 0 ? PALETTE[c % PALETTE.length] : '#cbd5e1', fillOpacity: 0.9 })
      .bindTooltip(`${p.name || p.category} (${c >= 0 ? `cluster ${c}` : 'isolated'})`).addTo(S.layers.comp);
  });
  for (const c of cl) L.circle([c.lat, c.lon], { radius: c.radiusM + 60, color: PALETTE[c.id % PALETTE.length], weight: 2, fill: false, dashArray: '4' }).addTo(S.layers.comp);
  $('#comp-summary').textContent = `${pts.length} QSR competitors; ${labels.filter((l) => l >= 0).length} in ${cl.length} clusters (radius ${eps} m, minimum ${minPts}).`;
  fillTable($('#cluster-table tbody'), cl.map((c) => [`#${c.id}`, c.size, Math.round(c.radiusM)]), (r) => {
    const c = cl.find((x) => `#${x.id}` === r[0]); m.setView([c.lat, c.lon], 15);
  });
}
$('#eps').addEventListener('input', runClusters);
$('#minpts').addEventListener('input', runClusters);

// ------------------------------------------------------------------ what-if (ONNX model in the browser)
const WI = [['population_density', 'Population density (people/km²)'], ['commercial_density', 'Commercial places per km²'],
  ['residential_density', 'Residential places per km²'], ['road_density', 'Road length (km/km²)'],
  ['education_count', 'Colleges/universities in the cell'], ['builtup_share', 'Built-up land share'], ['competitor_density', 'QSR outlets per km² (segment only)']];
function quantile(arr, q) { const a = [...arr].sort((x, y) => x - y); return a[Math.min(a.length - 1, Math.floor(q * a.length))]; }
function buildWhatIf() {
  const box = $('#wi-sliders'); box.replaceChildren();
  for (const [k, label] of WI) {
    const vals = S.cells.map((c) => c[k]);
    const max = k === 'builtup_share' ? 1 : Math.max(...vals);
    const step = k === 'education_count' ? '1' : 'any'; // continuous, so a loaded cell reproduces its exact values
    const out = el('span', { id: `wi-${k}-v` });
    const input = el('input', { type: 'range', min: '0', max: String(max), step: String(step), value: String(quantile(vals, 0.5)), id: `wi-${k}`, 'aria-label': label });
    input.addEventListener('input', () => runWhatIf());
    box.append(el('div', { class: 'wrow' }, el('span', { text: label }), input, out));
  }
  runWhatIf();
}
async function runWhatIf() {
  const obj = {};
  for (const [k] of WI) { const v = Number($(`#wi-${k}`).value); obj[k] = v; $(`#wi-${k}-v`).textContent = k === 'builtup_share' ? `${Math.round(v * 100)}%` : v >= 100 ? v.toFixed(0) : v.toFixed(2); }
  const out = $('#wi-out'), det = $('#wi-detail');
  if (!S.models?.session) { say(out, 'The ONNX model could not be loaded: ' + (S.models?.errors.join('; ') || 'unknown'), 'err'); det.replaceChildren(); return; }
  const [p] = await predict(S.models, [obj]);
  const rank = S.suit.filter((v) => v > p).length + 1;
  const seg = assignSegment(S.models.segments, obj);
  out.textContent = `${(p * 100).toFixed(1)}% suitability`;
  const items = [['Rank among 1,558 cells', `${rank} (top ${((rank / S.cells.length) * 100).toFixed(0)}%)`], ['Share of cells with an outlet', `${(S.meta.n_competitors ? (S.cells.filter((c) => c.competitor_count > 0).length / S.cells.length) * 100 : 0).toFixed(1)}%`],
    ['Market segment (K-Means)', seg.name]];
  det.replaceChildren(...items.flatMap(([a, b]) => [el('dt', { text: a }), el('dd', { text: b })]));
}
$('#wi-load').addEventListener('click', () => {
  const c = S.cells.find((x) => x.grid_id === $('#wi-cell').value.trim()); if (!c) return;
  for (const [k] of WI) $(`#wi-${k}`).value = c[k];
  runWhatIf();
});

// ------------------------------------------------------------------ analyst
const SUGGEST = ['Which areas have the highest restaurant concentration?', 'Which locations have relatively low competitor density?', 'Which areas have strong commercial infrastructure?', 'Why is g017_020 attractive?', 'What are customers complaining about?'];
$('#suggest').append(...SUGGEST.map((s) => { const b = el('button', { class: 'chip', type: 'button', text: s }); b.addEventListener('click', () => { $('#q').value = s; doAsk(); }); return b; }));
function doAsk() {
  const q = $('#q').value.trim(); const out = $('#answer');
  if (q.length < 3) return say(out, 'Type a question.', 'err');
  const d = ask(q, S.scored, { weights: S.weights, features: S.meta.features, meta: S.meta });
  const kids = [el('p', { text: d.answer })];
  if (d.evidence.length) { const cols = Object.keys(d.evidence[0]); kids.push(plainTable(cols, d.evidence.map((r) => cols.map((c) => r[c])))); }
  kids.push(el('p', { class: 'muted', text: `Intent: ${d.intent}` }));
  out.replaceChildren(...kids);
}
$('#ask').addEventListener('click', doAsk);

// ------------------------------------------------------------------ text and imagery
$('#analyse').addEventListener('click', () => {
  const names = S.pois.map((p) => p.name);
  const rows = $('#reviews').value.split('\n').map((t) => t.trim()).filter(Boolean).slice(0, 200).map((t) => {
    const a = analyse(t);
    return [t, `${a.label} (${a.sentiment.toFixed(2)})`, a.aspects.join(', '), extractEntities(t, names).map((e) => `${e.text} [${e.label}]`).join('; ')];
  });
  const tbl = $('#text-table'); tbl.hidden = false; fillTable($('tbody', tbl), rows);
});
async function toPixels(file, maxSide = 700) {
  const bmp = await createImageBitmap(file);
  const k = Math.min(1, maxSide / Math.max(bmp.width, bmp.height));
  const w = Math.max(1, Math.round(bmp.width * k)), h = Math.max(1, Math.round(bmp.height * k));
  const cv = document.createElement('canvas'); cv.width = w; cv.height = h;
  const ctx = cv.getContext('2d', { willReadFrequently: true }); ctx.drawImage(bmp, 0, 0, w, h);
  return { w, h, data: ctx.getImageData(0, 0, w, h).data, canvas: cv };
}
$('#run-change').addEventListener('click', async () => {
  const out = $('#change-out'), a = $('#img-before').files[0], b = $('#img-after').files[0];
  if (!a || !b) return say(out, 'Choose both images.', 'err');
  try {
    const A = await toPixels(a), B = await toPixels(b, 700);
    if (A.w !== B.w || A.h !== B.h) return say(out, `The images differ in size (${A.w}x${A.h} vs ${B.w}x${B.h}); use aligned images of equal proportions.`, 'err');
    const r = detectChanges(A.data, B.data, A.w, A.h);
    out.replaceChildren(el('p', { text: `Changed area ${(r.changedFraction * 100).toFixed(2)}% · growth index ${r.growthIndex.toFixed(2)} · ${r.regions.length} region(s)` }));
    const cv = $('#change-canvas'); cv.width = B.w; cv.height = B.h; cv.hidden = false;
    const ctx = cv.getContext('2d'); ctx.drawImage(B.canvas, 0, 0); ctx.strokeStyle = '#f43f5e'; ctx.lineWidth = 2;
    for (const g of r.regions.slice(0, 30)) { const [x0, y0, x1, y1] = g.bbox; ctx.strokeRect(x0, y0, x1 - x0, y1 - y0); }
  } catch (e) { say(out, `Could not process the images: ${e.message}`, 'err'); }
});

// ------------------------------------------------------------------ models tab
async function renderModels() {
  const M = S.models, st = $('#models-status');
  if (!M?.metrics) { say(st, 'No saved model metrics were found. ' + (M?.errors ?? []).join(' '), 'err'); return; }
  const m = M.metrics, sel = m.selected_held_out, vd = m.vs_demand_index;
  const better = vd.delta_roc_auc_ci95[0] > 0;
  st.replaceChildren(
    el('p', { text: `Selected model: ${m.selected_model} ${JSON.stringify(m.selected_params)}. Trained ${m.created.slice(0, 10)} on ${m.dataset.cells} cells (${m.dataset.cells_with_outlet} with a QSR outlet).` }),
    el('p', { text: `Held-out spatial blocks: ROC-AUC ${fmt(sel.roc_auc, 3)} (95% CI ${sel['roc_auc 95% CI']}), PR-AUC ${fmt(sel.pr_auc, 3)} (random ${fmt(m.dataset.prevalence, 3)}), top-10% recall ${fmt(sel.recall_at_10pct, 2)}, lift ${fmt(sel.lift_at_10pct, 1)}x.` }),
    el('p', { text: better ? `It beats the hand-weighted demand index (paired ROC-AUC difference ${vd.delta_roc_auc >= 0 ? '+' : ''}${fmt(vd.delta_roc_auc, 3)}, 95% CI ${fmt(vd.delta_roc_auc_ci95[0], 3)} to ${fmt(vd.delta_roc_auc_ci95[1], 3)}).`
      : `It is not distinguishable from the hand-weighted demand index (paired ROC-AUC difference ${vd.delta_roc_auc >= 0 ? '+' : ''}${fmt(vd.delta_roc_auc, 3)}, 95% CI ${fmt(vd.delta_roc_auc_ci95[0], 3)} to ${fmt(vd.delta_roc_auc_ci95[1], 3)}, which includes zero).`, class: better ? '' : 'muted' }),
    el('p', { class: 'muted', text: `ONNX file agrees with scikit-learn to ${Number(m.onnx_parity_max_abs_diff).toExponential(1)}. Running in this browser: ${M.session ? 'yes (onnxruntime-web)' : 'NO: ' + M.errors.join('; ')}.` }));
  const cols = ['model', 'roc_auc', 'pr_auc', 'recall_at_10pct', 'lift_at_10pct', 'brier', 'roc_auc 95% CI'];
  $('#m-test').replaceChildren(plainTable(['Model', 'ROC-AUC', 'PR-AUC', 'Recall@10%', 'Lift@10%', 'Brier', '95% CI'], m.held_out_test.map((r) => cols.map((c, i) => (i === 0 || c.includes('CI') ? r[c] : fmt(r[c], c === 'lift_at_10pct' ? 1 : 3))))));
  $('#m-base').replaceChildren(plainTable(['Baseline', 'ROC-AUC', 'PR-AUC', 'Recall@10%', '95% CI'], m.baselines_held_out.map((r) => [r.baseline, fmt(r.roc_auc, 3), fmt(r.pr_auc, 3), fmt(r.recall_at_10pct, 2), r['roc_auc 95% CI']])));
  $('#m-cv').replaceChildren(plainTable(['Family', 'Best parameters', 'CV ROC-AUC', 'sd', 'CV PR-AUC'], m.cv_table.map((r) => [r.family, r.params, fmt(r.cv_roc_auc, 3), fmt(r.cv_auc_sd, 3), fmt(r.cv_pr_auc, 3)])));
  $('#m-card').textContent = M.card ?? '';
  const figs = $('#m-figs'); figs.replaceChildren();
  for (const f of ['evaluation.png', 'importance.png', 'spatial_split.png', 'feature_distributions.png']) {
    const u = await modelUrl(`figures/${f}`); if (u) figs.append(el('img', { src: u, alt: f.replace('.png', '').replace('_', ' '), loading: 'lazy' }));
  }
}

// ------------------------------------------------------------------ boot
async function boot() {
  try {
    const [meta, cells, pois, seg] = await Promise.all([getJson('data/meta.json'), getJson('data/cells.json'), getJson('data/pois.json'), getJson('data/segments.json')]);
    if (meta.synthetic) throw new Error('This site refuses to display synthetic demo data.');
    S.meta = meta; S.cells = fromTable(cells).map((c, i) => ({ ...c, idx: i })); S.pois = fromTable(pois);
    S.competitors = S.pois.filter((p) => p.is_competitor);
    S.segBackend = seg;
    S.overrides = {};
    $('#banner').textContent = 'Real data: OpenStreetMap + Overture Maps places, WorldPop and ESA WorldCover. Static site: everything runs in your browser. Scores are a hand-weighted index and the model predicts where outlets are, not sales.';
    const dl = $('#ov-data');
    for (const [k, v] of [['Source', meta.source], ['Built', (meta.built_at ?? '').slice(0, 10)], ['Grid cells (500 m)', meta.n_cells], ['Places', meta.n_pois], ['QSR competitors', meta.n_competitors],
      ['Tiers (high / moderate / low)', `${meta.tier_counts.high} / ${meta.tier_counts.moderate} / ${meta.tier_counts.low}`], ['Under-served cells', meta.underserved], ['Features switched off', meta.inactive_features.join(', ') || 'none']]) dl.append(el('dt', { text: k }), el('dd', { text: String(v) }));
    $('#attrib').replaceChildren(...meta.attribution.map((a) => el('li', { text: a })));
    $('#notes').textContent = meta.notes;
    $('#foot').textContent = 'Data © OpenStreetMap contributors (ODbL) · Overture Maps · WorldPop · ESA WorldCover. Map tiles © OpenStreetMap contributors.';
    buildWeightControls();

    S.models = await loadModels();
    if (S.models.session) {
      S.suit = await predict(S.models, S.cells);
      S.suitMax = Math.max(...S.suit, 0.01);
      const order = S.suit.map((v, i) => [v, i]).sort((a, b) => b[0] - a[0]);
      S.suitRank = new Array(S.cells.length); order.forEach(([, i], r) => { S.suitRank[i] = r + 1; });
    } else S.suitMax = 1;
    if (S.models.segments) S.seg = S.cells.map((c) => assignSegment(S.models.segments, c).index);
    const mo = $('#ov-model'), mm = S.models.metrics;
    if (mm) {
      for (const [k, v] of [['Model', `${mm.selected_model} (ONNX, runs in your browser)`], ['Held-out ROC-AUC', `${fmt(mm.selected_held_out.roc_auc, 3)} (95% CI ${mm.selected_held_out['roc_auc 95% CI']})`],
        ['Segments (K-Means k=4)', `silhouette ${fmt(S.models.segments?.metrics.silhouette, 2)}`], ['Model loaded', S.models.session ? 'yes' : 'no']]) mo.append(el('dt', { text: k }), el('dd', { text: String(v) }));
      $('#ov-model-note').textContent = 'It predicts where QSR outlets already are. See the Models tab for baselines and limits.';
    } else say($('#ov-model-note'), 'Saved models not found: ' + S.models.errors.join(' '), 'err');
    recompute(); buildWhatIf(); await renderModels();
    if (S.models.errors.length) $('#banner').textContent += ' Model warnings: ' + S.models.errors.join(' | ');
  } catch (e) {
    $('#banner').textContent = `Could not load the site data: ${e.message}. If you opened index.html directly from disk, serve the folder over HTTP instead (see the README).`;
    $('#banner').classList.add('err');
  }
}
boot();
