/** Per-cell market report: score evidence, nearby competitors and (optionally) the trained model's suitability. */
import { haversine } from './geo.js';
import { explain } from './scoring.js';

export function nearbyCompetitors(cell, competitors, radiusM = 1000) {
  return competitors
    .map((p) => ({ ...p, distanceM: haversine(cell.latitude, cell.longitude, p.latitude, p.longitude) }))
    .filter((p) => p.distanceM <= radiusM)
    .sort((a, b) => a.distanceM - b.distanceM);
}

const cap = (s) => s.charAt(0).toUpperCase() + s.slice(1);

export function buildReport(cell, ctx) {
  const ex = explain(cell, ctx.weights, ctx.features);
  const near = nearbyCompetitors(cell, ctx.competitors);
  const card = [`${cap(cell.tier)} opportunity${cell.underserved ? ' · under-served' : ''}`];
  if (ex.drivers.length) card.push(`Strengths: ${ex.drivers.map((d) => d.label).join(', ')}`);
  if (ex.weaknesses.length) card.push(`Weak: ${ex.weaknesses.map((d) => d.label).join(', ')}`);
  card.push(near.length ? `${near.length} QSR within 1 km; nearest ${near[0].name || near[0].category} ${Math.round(near[0].distanceM)} m` : 'No QSR competitor within 1 km');
  if (ctx.suitability != null) card.push(`Model suitability ${(ctx.suitability * 100).toFixed(1)}% (similarity to cells that host a QSR outlet)${ctx.suitabilityRank ? `, rank ${ctx.suitabilityRank} of ${ctx.nCells}` : ''}`);
  card.push('Hand-weighted index, not a revenue forecast');

  const md = [`# Market report: cell ${cell.grid_id}`,
    `Location ${cell.latitude.toFixed(4)}, ${cell.longitude.toFixed(4)} | Score ${cell.score.toFixed(1)}/100 (${cell.tier})${cell.underserved ? ' | Under-served' : ''}`, '', 'Why this score'];
  for (const d of ex.drivers) md.push(`- Strength: ${d.label} contributes ${d.points.toFixed(1)} pts (raw ${Number(d.raw).toFixed(2)}, weight ${d.weight.toFixed(2)}).`);
  for (const d of ex.weaknesses) md.push(`- Weak: ${d.label} contributes only ${d.points.toFixed(1)} of ${(d.weight * 100).toFixed(0)} possible pts.`);
  md.push('', `Competition within 1 km: ${near.length} QSR competitor(s)`);
  for (const c of near.slice(0, 5)) md.push(`- ${c.name || c.category}: ${Math.round(c.distanceM)} m (${c.source_name})`);
  md.push('', 'Caveats', '- Score is a transparent weighted index, not a validated revenue forecast.',
    '- Place records are third-party and not field-verified.');
  if (ctx.meta.inactive_features.length) md.push(`- Switched off (no variation in the data, weights rescaled): ${ctx.meta.inactive_features.join(', ')}.`);
  return { title: `${cell.grid_id}: ${cell.score.toFixed(0)}/100`, card, markdown: md.join('\n'), nearby: near.slice(0, 10) };
}
