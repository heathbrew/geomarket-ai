import { haversine } from './geo.js';

/** DBSCAN on lat/lon points with a metre radius. Label -1 is noise. min_samples counts the point itself. */
export function dbscan(points, epsM, minSamples) {
  const n = points.length;
  const neigh = Array.from({ length: n }, () => []);
  for (let i = 0; i < n; i++) {
    neigh[i].push(i);
    for (let j = i + 1; j < n; j++) {
      if (haversine(points[i].lat, points[i].lon, points[j].lat, points[j].lon) <= epsM) {
        neigh[i].push(j);
        neigh[j].push(i);
      }
    }
  }
  const core = neigh.map((a) => a.length >= minSamples);
  const labels = new Array(n).fill(null);
  let cluster = 0;
  for (let i = 0; i < n; i++) {
    if (labels[i] !== null) continue;
    if (!core[i]) { labels[i] = -1; continue; }
    labels[i] = cluster;
    const queue = [...neigh[i]];
    while (queue.length) {
      const q = queue.pop();
      if (labels[q] === -1) labels[q] = cluster; // noise reached from a core point becomes a border point
      if (labels[q] !== null) continue;
      labels[q] = cluster;
      if (core[q]) queue.push(...neigh[q]);
    }
    cluster++;
  }
  return labels.map((l) => (l === null ? -1 : l));
}

/** One row per cluster: size, centroid and radius in metres. */
export function summarize(points, labels) {
  const groups = new Map();
  labels.forEach((l, i) => { if (l >= 0) (groups.get(l) ?? groups.set(l, []).get(l)).push(points[i]); });
  return [...groups.entries()].map(([id, g]) => {
    const lat = g.reduce((s, p) => s + p.lat, 0) / g.length;
    const lon = g.reduce((s, p) => s + p.lon, 0) / g.length;
    return { id, size: g.length, lat, lon, radiusM: Math.max(...g.map((p) => haversine(lat, lon, p.lat, p.lon))) };
  });
}
