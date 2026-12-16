/**
 * Client-side port of models/prediction/scoring.py: the transparent weighted opportunity index.
 * Cells arrive with their robust-normalised features (norm_*), so re-weighting is a dot product.
 */
export const DEFAULT_THRESHOLDS = { high: 60, moderate: 40 };

/** Effective weights: active features only, rescaled to sum to one. `overrides` maps feature id -> raw weight. */
export function effectiveWeights(features, overrides = {}) {
  const active = features.filter((f) => f.active);
  const raw = Object.fromEntries(active.map((f) => [f.id, Math.max(0, overrides[f.id] ?? f.weight)]));
  const total = Object.values(raw).reduce((s, v) => s + v, 0) || 1;
  return Object.fromEntries(features.map((f) => [f.id, f.active ? raw[f.id] / total : 0]));
}

export function tierOf(score, th = DEFAULT_THRESHOLDS) {
  return score >= th.high ? 'high' : score >= th.moderate ? 'moderate' : 'low';
}

/** 0-100 score of one cell under the given effective weights. */
export function scoreCell(cell, weights) {
  let s = 0;
  for (const [id, w] of Object.entries(weights)) if (w > 0) s += w * (cell[`norm_${id}`] ?? 0);
  return 100 * s;
}

/** Returns new cell objects with `score` and `tier` recomputed. */
export function rescore(cells, weights, th = DEFAULT_THRESHOLDS) {
  return cells.map((c) => {
    const score = c.tier === 'insufficient_data' ? 0 : scoreCell(c, weights);
    return { ...c, score, tier: c.tier === 'insufficient_data' ? c.tier : tierOf(score, th) };
  });
}

/** Ranked evidence for one cell: strengths (largest contributions) and weaknesses (normalised value below 0.7). */
export function explain(cell, weights, features) {
  const items = features
    .filter((f) => weights[f.id] > 0)
    .map((f) => {
      const norm = cell[`norm_${f.id}`] ?? 0;
      return { id: f.id, label: f.label, weight: weights[f.id], normalised: norm, points: 100 * weights[f.id] * norm,
               raw: cell[f.id] };
    });
  const drivers = [...items].sort((a, b) => b.points - a.points).slice(0, 3);
  const weaknesses = items.filter((i) => i.normalised < 0.7).sort((a, b) => a.normalised - b.normalised).slice(0, 3);
  return { items, drivers, weaknesses };
}
