/** Small geometry and table helpers shared by the site's modules. Pure functions, no DOM. */
export const EARTH_RADIUS_M = 6371008.8;

/** Great-circle distance in metres. */
export function haversine(lat1, lon1, lat2, lon2) {
  const rad = Math.PI / 180;
  const dLat = (lat2 - lat1) * rad;
  const dLon = (lon2 - lon1) * rad;
  const a = Math.sin(dLat / 2) ** 2 + Math.cos(lat1 * rad) * Math.cos(lat2 * rad) * Math.sin(dLon / 2) ** 2;
  return 2 * EARTH_RADIUS_M * Math.asin(Math.sqrt(a));
}

/** {columns, rows} (compact JSON) -> array of plain objects. */
export function fromTable(t) {
  const { columns, rows } = t;
  return rows.map((r) => Object.fromEntries(columns.map((c, i) => [c, r[i]])));
}

export const clamp = (v, lo, hi) => Math.min(hi, Math.max(lo, v));
export const mean = (a) => a.reduce((s, v) => s + v, 0) / (a.length || 1);
