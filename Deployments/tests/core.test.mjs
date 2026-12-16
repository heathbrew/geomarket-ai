// Parity tests: the JavaScript ports must reproduce the Python implementation on the real exported data.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { fromTable, haversine } from '../js/geo.js';
import { effectiveWeights, rescore, scoreCell, tierOf, explain } from '../js/scoring.js';
import { dbscan, summarize } from '../js/dbscan.js';
import { analyse, classifyAspects, extractEntities, lexiconScore } from '../js/text.js';
import { detectChanges } from '../js/change.js';
import { ask } from '../js/analyst.js';
import { buildReport } from '../js/report.js';
import { assignSegment } from '../js/model.js';

const load = (p) => JSON.parse(readFileSync(new URL(p, import.meta.url), 'utf8'));
const meta = load('../data/meta.json');
const cells = fromTable(load('../data/cells.json'));
const pois = fromTable(load('../data/pois.json'));
const clusters = load('../data/clusters.json');
const segments = load('../data/segments.json');
const model = load('../../Models/kmeans_segments.json');
const weights = effectiveWeights(meta.features);

test('the exported dataset is the real one', () => {
  assert.equal(meta.synthetic, false);
  assert.equal(cells.length, meta.n_cells);
  assert.equal(pois.length, meta.n_pois);
  assert.ok(pois.every((p) => !p.source_name.startsWith('synthetic')));
});

test('effective weights: active features rescaled to one, switched-off features zero', () => {
  assert.ok(Math.abs(Object.values(weights).reduce((s, v) => s + v, 0) - 1) < 1e-9);
  for (const id of meta.inactive_features) assert.equal(weights[id], 0);
  const doubled = effectiveWeights(meta.features, { population_density: 0.4 });
  assert.ok(doubled.population_density > weights.population_density);
  assert.ok(Math.abs(Object.values(doubled).reduce((s, v) => s + v, 0) - 1) < 1e-9);
});

test('JS scoring reproduces the Python score for every cell', () => {
  let maxErr = 0, tierMismatch = 0;
  for (const c of cells) {
    const s = scoreCell(c, weights);
    maxErr = Math.max(maxErr, Math.abs(s - c.location_attractiveness));
    if (tierOf(s) !== c.tier) tierMismatch++;
  }
  assert.ok(maxErr < 0.02, `max score error ${maxErr}`);
  assert.ok(tierMismatch <= 2, `${tierMismatch} tier mismatches (only rounding at a threshold is allowed)`);
  const re = rescore(cells, weights);
  assert.equal(re.filter((c) => c.tier === 'high').length, meta.tier_counts.high);
});

test('changing a weight moves scores the right way', () => {
  const base = rescore(cells, weights);
  const heavy = rescore(cells, effectiveWeights(meta.features, { competitor_density: 0.6 }));
  const c = cells.findIndex((x) => x.competitor_count > 0);
  assert.ok(heavy[c].score < base[c].score, 'a cell with competitors loses points when competition is weighted up');
});

const comp = pois.filter((p) => p.is_competitor).map((p) => ({ lat: p.latitude, lon: p.longitude, id: p.poi_id }));
function samePartition(a, b) {
  const map = new Map();
  for (let i = 0; i < a.length; i++) {
    if ((a[i] === -1) !== (b[i] === -1)) return false;
    if (a[i] === -1) continue;
    if (map.has(a[i]) && map.get(a[i]) !== b[i]) return false;
    map.set(a[i], b[i]);
  }
  return new Set(map.values()).size === map.size;
}
test('DBSCAN reproduces scikit-learn on the real competitors', () => {
  assert.deepEqual(comp.map((p) => p.id), clusters.order);
  for (const [key, eps] of [['dbscan_300_3', 300], ['dbscan_500_3', 500]]) {
    const js = dbscan(comp, eps, 3);
    assert.ok(samePartition(js, clusters[key]), `${key} partitions differ`);
  }
  const s = summarize(comp, dbscan(comp, 300, 3));
  assert.equal(s.length, 17);
  assert.ok(s.every((c) => c.size >= 3 && c.radiusM >= 0));
});

test('haversine matches a known distance', () => {
  assert.ok(Math.abs(haversine(20, 85, 20.01, 85) - 1111.9) < 2);
});

test('sentiment, aspects and entities reproduce the Python implementation', () => {
  const expected = [
    ['Great food, friendly staff', 1.0, ['quality', 'service']], ['Terrible, slow and rude', -1.0, ['service']],
    ['not good at all', -0.5, ['other']], ['No parking available and too expensive', -1.0, ['pricing', 'parking']],
    ['The burger was cold and stale but the price is cheap', -0.301511, ['pricing', 'quality']],
    ['Easy to reach, plenty of parking, nice ambience', 1.0, ['parking', 'accessibility', 'ambience']],
    ['long wait and rude waiter', -1.0, ['service']], ['zzz', 0.0, ['other']],
  ];
  for (const [text, score, aspects] of expected) {
    assert.ok(Math.abs(lexiconScore(text) - score) < 1e-5, text);
    assert.deepEqual(classifyAspects(text), aspects, text);
  }
  assert.equal(analyse('Great value').label, 'positive');
  const ents = extractEntities('KFC in Saheed Nagar charged Rs. 450, better than Kalinga Bites', ['Kalinga Bites']);
  assert.deepEqual(ents.map((e) => [e.text, e.label]), [['KFC', 'BRAND'], ['Saheed Nagar', 'LOCALITY'], ['Rs. 450', 'PRICE'], ['Kalinga Bites', 'BUSINESS']]);
});

test('change detection finds a new building and ignores a uniform exposure shift', () => {
  const w = 100, h = 100;
  const mk = (v) => { const a = new Uint8ClampedArray(w * h * 4); for (let i = 0; i < w * h; i++) a.set([v, v, v, 255], i * 4); return a; };
  const before = mk(100);
  const after = mk(100);
  for (let y = 40; y < 60; y++) for (let x = 40; x < 60; x++) after.set([255, 255, 255, 255], (y * w + x) * 4);
  const r = detectChanges(before, after, w, h);
  assert.equal(r.regions.length, 1);
  const [x0, y0, x1, y1] = r.regions[0].bbox;
  assert.ok(x0 >= 35 && x0 <= 45 && x1 >= 55 && x1 <= 65 && y0 >= 35 && y1 <= 65);
  assert.equal(detectChanges(before, mk(140), w, h).regions.length, 0, 'a global brightness change is not a change');
});

const features = meta.features;
const poiCtx = pois.filter((p) => p.is_competitor);
test('reports reproduce the Python cards for two real cells', () => {
  const scored = rescore(cells, weights);
  const find = (id) => scored.find((c) => c.grid_id === id);
  const a = buildReport(find('g017_020'), { weights, features, competitors: poiCtx, meta });
  assert.equal(a.card[0], 'High opportunity · under-served');
  assert.equal(a.card[1], 'Strengths: population density, competitor density, residential density');
  assert.equal(a.card[2], 'Weak: commercial activity, nearby colleges/universities, built-up land share');
  assert.match(a.card[3], /^3 QSR within 1 km; nearest Tiki Bhai Garam Masala 28[5-9] m$/);
  const b = buildReport(find('g019_017'), { weights, features, competitors: poiCtx, meta });
  assert.equal(b.card[1], 'Strengths: population density, competitor density, nearby colleges/universities');
  assert.match(b.card[3], /^2 QSR within 1 km; nearest FuseOn 66[6-9] m$/);
});

test('the analyst answers from data and refuses what it cannot support', () => {
  const scored = rescore(cells, weights);
  const ctx = { weights, features, meta };
  assert.equal(ask('Which areas have the highest restaurant concentration?', scored, ctx).intent, 'concentration');
  const u = ask('Which locations have low competitor density?', scored, ctx);
  assert.equal(u.intent, 'underserved');
  assert.match(u.answer, new RegExp(`^${meta.underserved} under-served cells`));
  assert.match(ask('Why is g017_020 attractive?', scored, ctx).answer, /^Cell g017_020 scores 6\d\.\d\/100 \(high\)/);
  assert.match(ask('What are customers complaining about?', scored, ctx).answer, /No review data is loaded/);
  assert.equal(ask('tell me a joke', scored, ctx).intent, 'unsupported');
});

test('the saved K-Means model assigns every cell to the same segments as the backend', () => {
  const js = cells.map((c) => assignSegment(model, c).index);
  const py = segments.labels;
  const pairs = new Map();
  js.forEach((j, i) => { if (py[i] >= 0) { pairs.set(j, new Set([...(pairs.get(j) ?? []), py[i]])); } });
  for (const s of pairs.values()) assert.equal(s.size, 1, 'a JS segment maps to more than one backend segment');
  assert.equal(model.names.length, 4);
});
