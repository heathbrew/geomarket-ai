import { normalizeCompetitors, normalizeGrid } from './model.js';

/**
 * Client for the GeoMarket AI FastAPI backend (a separate service; see
 * docs/GEOMARKET.md). The backend URL is operator configuration, never
 * user-supplied at runtime.
 */
export const DEFAULT_GEOMARKET_URL = '';

/**
 * @param {{ baseUrl?: string, fetchImpl?: typeof fetch }} [options]
 */
export function createGeoMarketSource({
  baseUrl = DEFAULT_GEOMARKET_URL,
  fetchImpl = (...args) => globalThis.fetch(...args),
} = {}) {
  const root = baseUrl.replace(/\/+$/, '');

  async function call(path, { method = 'GET', body, signal } = {}) {
    signal?.throwIfAborted();
    const response = await fetchImpl(`${root}${path}`, {
      method,
      signal,
      headers: body ? { 'Content-Type': 'application/json' } : undefined,
      body: body ? JSON.stringify(body) : undefined,
    });
    if (!response.ok) {
      let detail = '';
      try {
        detail = (await response.json())?.detail ?? '';
      } catch {
        /* non-JSON error body */
      }
      throw new Error(
        `GeoMarket HTTP ${response.status}${detail ? `: ${detail}` : ''}`,
      );
    }
    return response.json();
  }

  return {
    /** Scored grid cells plus competitor clusters, validated as one snapshot. */
    async getSnapshot({ signal, clusterEpsM = 300, minSamples = 3 } = {}) {
      const [grid, comp] = await Promise.all([
        call('/api/market/grid', { signal }),
        call('/api/market/clusters', {
          method: 'POST',
          signal,
          body: {
            method: 'dbscan',
            eps_m: clusterEpsM,
            min_samples: minSamples,
          },
        }),
      ]);
      const cells = normalizeGrid(grid);
      const competitors = normalizeCompetitors(comp);
      if (!cells || !competitors)
        throw new Error('Malformed GeoMarket response');
      return { cells, competitors, meta: grid.meta ?? {} };
    },
    /** Market intelligence report (markdown + evidence) for a cell. */
    getReport(gridId, { signal } = {}) {
      return call('/api/market/report', {
        method: 'POST',
        body: { grid_id: gridId },
        signal,
      });
    },
    /** Grounded analyst answer; backed by computed model output only. */
    ask(question, { signal } = {}) {
      return call('/api/market/analyst', {
        method: 'POST',
        body: { question },
        signal,
      });
    },
  };
}
