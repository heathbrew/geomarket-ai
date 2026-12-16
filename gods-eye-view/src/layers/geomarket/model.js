/**
 * GeoMarket intelligence: pure record shaping for the globe. No Cesium, Vue or
 * network access here; the layer, source and tests share these helpers.
 */

/** Renderer colours are linear [r, g, b, a] in 0..1. */
const rgb = (r, g, b, a = 1) => [r / 255, g / 255, b / 255, a];

/** Fill colours per opportunity tier. */
export const TIER_FILL = Object.freeze({
  high: rgb(34, 197, 94, 0.55),
  moderate: rgb(250, 204, 21, 0.4),
  low: rgb(148, 163, 184, 0.12),
});
export const UNDERSERVED_OUTLINE = rgb(255, 255, 255, 0.95);
const CLUSTER_PALETTE = [
  [244, 63, 94],
  [59, 130, 246],
  [168, 85, 247],
  [249, 115, 22],
  [20, 184, 166],
  [236, 72, 153],
];
const NOISE_COLOR = rgb(203, 213, 225, 0.85);

/** Draw-item id prefix of a cell; picks read the grid id after it. */
export const CELL_PICK_PREFIX = 'geomarket:cell:';

/** Cap on drawn cells so a city-scale grid never floods the draw set. */
export const MAX_CELLS = 4000;

const isNum = (v) => typeof v === 'number' && Number.isFinite(v);

/**
 * Validate and normalise the `/api/market/grid` GeoJSON payload.
 * @returns {Array|null} cell rows, or null when the payload is malformed.
 */
export function normalizeGrid(payload) {
  if (!payload || payload.type !== 'FeatureCollection') return null;
  if (!Array.isArray(payload.features)) return null;
  const rows = [];
  for (const f of payload.features) {
    const ring = f?.geometry?.coordinates?.[0];
    const p = f?.properties;
    if (
      f?.geometry?.type !== 'Polygon' ||
      !Array.isArray(ring) ||
      ring.length < 4
    )
      continue;
    if (!p || typeof p.grid_id !== 'string' || !isNum(p.score)) continue;
    if (!ring.every((c) => Array.isArray(c) && isNum(c[0]) && isNum(c[1])))
      continue;
    rows.push({
      gridId: p.grid_id,
      score: p.score,
      tier: p.tier,
      competitors: Number.isFinite(p.competitors) ? p.competitors : 0,
      underserved: p.underserved === true,
      ring,
    });
  }
  return rows;
}

/** Validate competitor points from `/api/market/clusters`. */
export function normalizeCompetitors(payload) {
  const feats = payload?.geojson?.features;
  if (!Array.isArray(feats)) return null;
  const rows = [];
  for (const f of feats) {
    const [lon, lat] = f?.geometry?.coordinates ?? [];
    if (!isNum(lon) || !isNum(lat)) continue;
    rows.push({
      id: String(f.properties?.poi_id ?? `${lon},${lat}`),
      name: f.properties?.name ?? '',
      cluster: Number.isInteger(f.properties?.cluster)
        ? f.properties.cluster
        : -1,
      lon,
      lat,
    });
  }
  return rows;
}

/** Draw-set shapes for scored cells (polygons clamped to the ground). */
export function cellShapes(
  rows,
  { tiers = ['high', 'moderate', 'low'], limit = MAX_CELLS } = {},
) {
  const want = new Set(tiers);
  return rows
    .filter((r) => want.has(r.tier))
    .sort((a, b) => b.score - a.score)
    .slice(0, limit)
    .map((r) => ({
      id: `${CELL_PICK_PREFIX}${r.gridId}`,
      geometry: {
        kind: 'polygon',
        rings: [r.ring.map(([lon, lat]) => ({ lon, lat }))],
      },
      fill: TIER_FILL[r.tier] ?? TIER_FILL.low,
      ...(r.underserved
        ? { outline: UNDERSERVED_OUTLINE, outlineWidth: 2 }
        : {}),
      height: 'clampGround',
      clampTo: 'both',
      pickable: true,
      meta: {
        gridId: r.gridId,
        score: r.score,
        tier: r.tier,
        underserved: r.underserved,
      },
    }));
}

/** Small ground discs for competitors, coloured by cluster (grey = isolated). */
export function competitorShapes(rows, radiusM = 70) {
  return rows.map((r) => {
    const c =
      r.cluster >= 0
        ? rgb(...CLUSTER_PALETTE[r.cluster % CLUSTER_PALETTE.length], 0.9)
        : NOISE_COLOR;
    return {
      id: `geomarket:competitor:${r.id}`,
      geometry: {
        kind: 'ellipse',
        center: { lon: r.lon, lat: r.lat },
        semiMajor: radiusM,
        semiMinor: radiusM,
      },
      fill: c,
      height: 'clampGround',
      clampTo: 'both',
      pickable: true,
      meta: { name: r.name, cluster: r.cluster },
    };
  });
}

/** Counts shown in the layer panel row. */
export function summarize(cells, competitors) {
  const by = { high: 0, moderate: 0, low: 0 };
  for (const c of cells) if (c.tier in by) by[c.tier]++;
  return {
    cells: cells.length,
    high: by.high,
    moderate: by.moderate,
    underserved: cells.filter((c) => c.underserved).length,
    competitors: competitors.length,
    clusters: new Set(
      competitors.filter((c) => c.cluster >= 0).map((c) => c.cluster),
    ).size,
  };
}

/** Centre of a cell's ring, where its report card anchors. */
export function cellAnchor(cell) {
  const pts = cell.ring.slice(0, -1);
  return {
    lon: pts.reduce((a, p) => a + p[0], 0) / pts.length,
    lat: pts.reduce((a, p) => a + p[1], 0) / pts.length,
  };
}

/**
 * World-overlay card (without `position`) for a `/api/market/report`
 * response, or null when the response carries no card.
 */
export function buildReportCard(report) {
  const card = report?.card;
  if (!card || typeof card.title !== 'string' || !Array.isArray(card.details))
    return null;
  return {
    id: `geomarket-card:${report.grid_id}`,
    selected: true,
    interactive: false,
    title: card.title,
    details: card.details.filter((d) => typeof d === 'string').slice(0, 8),
    accent: '#22c55e',
    priority: Number.MAX_SAFE_INTEGER,
    gapPx: 15,
    verticalOnly: true,
    placement: 'above',
  };
}
