/** Rule-based, evidence-linked analyst (port of MarketService.ask). No generated text beyond templates over computed data. */
import { explain } from './scoring.js';

const GRID_ID = /\bg\d{3}_\d{3}\b/;
const round = (v, n = 2) => Math.round(v * 10 ** n) / 10 ** n;

export function ask(question, cells, ctx) {
  const q = question.toLowerCase();
  const usable = cells.filter((c) => c.tier !== 'insufficient_data');
  const byScore = [...usable].sort((a, b) => b.score - a.score);
  const rows = (list, cols) => list.map((c) => ({ grid_id: c.grid_id, latitude: round(c.latitude, 5), longitude: round(c.longitude, 5),
    ...Object.fromEntries(cols.map((k) => [k, round(c[k] ?? 0)])) }));
  const m = q.match(GRID_ID);

  if (m || q.includes('why')) {
    const cell = m ? cells.find((c) => c.grid_id === m[0]) : byScore[0];
    if (!cell) return { intent: 'explain_cell', answer: `Unknown cell ${m?.[0]}.`, evidence: [] };
    const ex = explain(cell, ctx.weights, ctx.features);
    const top = ex.drivers.map((d) => `${d.label} (+${d.points.toFixed(1)})`).join(', ');
    const weak = ex.weaknesses.map((d) => d.label).join(', ') || 'none';
    return { intent: 'explain_cell', answer: `Cell ${cell.grid_id} scores ${cell.score.toFixed(1)}/100 (${cell.tier}). Main drivers: ${top}. Weakest areas: ${weak}.`,
             evidence: ex.items.slice(0, 5).map((i) => ({ feature: i.label, weight: round(i.weight, 3), points: round(i.points) })) };
  }
  if (['complain', 'complaint', 'dislike', 'negative'].some((w) => q.includes(w))) {
    return { intent: 'complaints', answer: ctx.meta.n_reviews ? 'Review analysis is not available in the static site.' :
      'No review data is loaded, so customer complaints cannot be analysed. Licensed reviews are needed (see the About tab).', evidence: [] };
  }
  if (['low competitor', 'underserved', 'under-served', 'less competition', 'gap', 'opportunit'].some((w) => q.includes(w))) {
    const u = byScore.filter((c) => c.underserved).slice(0, 5);
    const total = usable.filter((c) => c.underserved).length;
    return { intent: 'underserved', answer: u.length ? `${total} under-served cells found (top-decile demand, no outlet in the cell, outlets within 1.5 km). Best: ${u.map((c) => `${c.grid_id} (${c.score.toFixed(0)})`).join(', ')}` :
      'No cells combine high demand with low competition.', evidence: rows(u, ['score', 'competitor_count', 'demand_index']) };
  }
  if (['commercial', 'infrastructure', 'shopping'].some((w) => q.includes(w))) {
    const t = [...usable].sort((a, b) => b.commercial_density - a.commercial_density).slice(0, 5);
    return { intent: 'commercial', answer: `Strongest commercial infrastructure: ${t.map((c) => `${c.grid_id} (${c.commercial_density.toFixed(0)}/km²)`).join(', ')}`,
             evidence: rows(t, ['commercial_density', 'score']) };
  }
  if (['concentration', 'highest', 'most restaurants', 'dense', 'crowded', 'competitor'].some((w) => q.includes(w))) {
    const t = [...usable].sort((a, b) => b.restaurant_count - a.restaurant_count).slice(0, 5);
    return { intent: 'concentration', answer: `Highest restaurant concentration: ${t.map((c) => `${c.grid_id} (${c.restaurant_count} outlets, ${c.competitor_count} QSR)`).join(', ')}`,
             evidence: rows(t, ['restaurant_count', 'competitor_count']) };
  }
  return { intent: 'unsupported', answer: 'I can answer: restaurant concentration, low-competition/under-served areas, commercial infrastructure, why a cell (for example g017_020) scores as it does, and customer complaints.', evidence: [] };
}
