import assert from 'node:assert/strict';
import test from 'node:test';
import {
  CELL_PICK_PREFIX,
  buildReportCard,
  cellAnchor,
  cellShapes,
  competitorShapes,
  createGeoMarketSource,
  normalizeCompetitors,
  normalizeGrid,
  summarize,
} from './index.js';

const ring = [
  [85.8, 20.3],
  [85.805, 20.3],
  [85.805, 20.305],
  [85.8, 20.305],
  [85.8, 20.3],
];
const feature = (id, score, tier, underserved = false) => ({
  type: 'Feature',
  id,
  geometry: { type: 'Polygon', coordinates: [ring] },
  properties: { grid_id: id, score, tier, competitors: 2, underserved },
});
const grid = {
  type: 'FeatureCollection',
  meta: { synthetic: true },
  features: [feature('g001_001', 80, 'high', true), feature('g001_002', 45, 'moderate'), feature('g001_003', 10, 'low')],
};
const clusters = {
  geojson: {
    features: [
      { geometry: { type: 'Point', coordinates: [85.8, 20.3] }, properties: { poi_id: 'a', name: 'KFC', cluster: 0 } },
      { geometry: { type: 'Point', coordinates: [85.81, 20.31] }, properties: { poi_id: 'b', name: 'X', cluster: -1 } },
    ],
  },
};

test('normalizeGrid keeps valid polygons and rejects malformed payloads', () => {
  assert.equal(normalizeGrid(null), null);
  assert.equal(normalizeGrid({ type: 'Nope' }), null);
  const bad = { ...grid, features: [...grid.features, { geometry: { type: 'Point' }, properties: {} }, feature('g9', 'x', 'low')] };
  const rows = normalizeGrid(bad);
  assert.equal(rows.length, 3);
  assert.equal(rows[0].underserved, true);
});

test('cellShapes are ground-clamped polygons, best first, filtered by tier', () => {
  const shapes = cellShapes(normalizeGrid(grid));
  assert.deepEqual(shapes.map((s) => s.meta.gridId), ['g001_001', 'g001_002', 'g001_003']);
  assert.equal(shapes[0].geometry.kind, 'polygon');
  assert.deepEqual(shapes[0].geometry.rings[0][0], { lon: 85.8, lat: 20.3 });
  assert.equal(shapes[0].height, 'clampGround');
  assert.ok(shapes[0].outline, 'under-served cells are outlined');
  assert.equal(shapes[1].outline, undefined);
  assert.equal(cellShapes(normalizeGrid(grid), { tiers: ['high'] }).length, 1);
  assert.equal(cellShapes(normalizeGrid(grid), { limit: 2 }).length, 2);
});

test('competitors: clusters get colours, isolated outlets grey', () => {
  const rows = normalizeCompetitors(clusters);
  const shapes = competitorShapes(rows);
  assert.equal(shapes.length, 2);
  assert.notDeepEqual(shapes[0].fill, shapes[1].fill);
  assert.equal(normalizeCompetitors({}), null);
  const s = summarize(normalizeGrid(grid), rows);
  assert.deepEqual(s, { cells: 3, high: 1, moderate: 1, underserved: 1, competitors: 2, clusters: 1 });
});

test('source requests grid and clusters and validates them together', async () => {
  const calls = [];
  const fetchImpl = async (url, init) => {
    calls.push([url, init.method]);
    const body = url.endsWith('/grid') ? grid : clusters;
    return { ok: true, json: async () => body };
  };
  const src = createGeoMarketSource({ baseUrl: 'http://x:1/', fetchImpl });
  const snap = await src.getSnapshot();
  assert.equal(snap.cells.length, 3);
  assert.equal(snap.meta.synthetic, true);
  assert.deepEqual(calls.map((c) => c[0]).sort(), ['http://x:1/api/market/clusters', 'http://x:1/api/market/grid']);
});

test('source surfaces backend errors and malformed data', async () => {
  const down = createGeoMarketSource({
    fetchImpl: async () => ({ ok: false, status: 409, json: async () => ({ detail: 'No dataset loaded' }) }),
  });
  await assert.rejects(() => down.getSnapshot(), /HTTP 409: No dataset loaded/);
  const bad = createGeoMarketSource({ fetchImpl: async () => ({ ok: true, json: async () => ({}) }) });
  await assert.rejects(() => bad.getSnapshot(), /Malformed GeoMarket response/);
  const aborted = new AbortController();
  aborted.abort();
  await assert.rejects(() => bad.getSnapshot({ signal: aborted.signal }));
});

test('source posts report and analyst requests', async () => {
  let seen;
  const src = createGeoMarketSource({
    fetchImpl: async (url, init) => {
      seen = { url, body: JSON.parse(init.body) };
      return { ok: true, json: async () => ({ ok: true }) };
    },
  });
  await src.getReport('g001_001');
  assert.deepEqual(seen.body, { grid_id: 'g001_001' });
  await src.ask('Which areas are under-served?');
  assert.ok(seen.url.endsWith('/api/market/analyst'));
});

test('cells carry the pick prefix and anchor at their centre', () => {
  const [cell] = normalizeGrid(grid);
  assert.ok(cellShapes([cell])[0].id.startsWith(CELL_PICK_PREFIX));
  const a = cellAnchor(cell);
  assert.ok(Math.abs(a.lon - 85.8025) < 1e-9 && Math.abs(a.lat - 20.3025) < 1e-9);
});

test('report card is built from the backend card and rejects malformed ones', () => {
  const card = buildReportCard({
    grid_id: 'g001_001',
    card: { title: 'GEOMARKET · 80/100', details: ['High opportunity', 7, 'Weak: x'] },
  });
  assert.equal(card.id, 'geomarket-card:g001_001');
  assert.deepEqual(card.details, ['High opportunity', 'Weak: x']);
  assert.equal(card.interactive, false);
  assert.equal(buildReportCard({}), null);
  assert.equal(buildReportCard({ card: { title: 'x', details: 'no' } }), null);
});
