import { fromDegrees } from '../../geo/ellipsoid.js';
import { drawOf } from '../../render/rendererOf.js';
import { inputFor as defaultInputFor } from '../../input/dispatcher.js';
import {
  CELL_PICK_PREFIX,
  buildReportCard,
  cellAnchor,
  cellShapes,
  competitorShapes,
  summarize,
} from './model.js';
export * from './model.js';
export { createGeoMarketSource, DEFAULT_GEOMARKET_URL } from './source.js';

// A portable package (no i18n): the error stays English data and the layer
// panel shows it translated.
const msg = (text) => text;

export const GEOMARKET_CELL_SET_ID = 'geomarket-cells';
export const GEOMARKET_COMPETITOR_SET_ID = 'geomarket-competitors';
export const GEOMARKET_OVERLAY_SOURCE_ID = 'geomarket-intelligence';
const CARD_HOST_OPTIONS = Object.freeze({
  cohortLimit: 1,
  collisionCapacity: 1,
  moving: false,
});
let instances = 0;

/**
 * Own the GeoMarket opportunity map: scored 500 m cells and competitor
 * clusters from the GeoMarket AI backend, drawn as two renderer draw sets.
 * Clicking a cell asks the backend for that cell's market report and shows it
 * as an overlay card. Given a Cesium viewer with no renderer bound, the
 * caller loads the package's `./render/cesium/unbound` export first.
 */
export function createGeoMarketLayer({
  source,
  overlayHost = null,
  inputFor = defaultInputFor,
  picking = null,
} = {}) {
  if (typeof source?.getSnapshot !== 'function')
    throw new TypeError('GeoMarket requires a snapshot source');
  let _viewer = null;
  let _request = null;
  let _cells = null;
  let _competitors = null;
  let _setIds = new Set();
  let _enabled = false;
  let _stats = { count: 0, lastUpdate: null, error: null, summary: null };
  let _rows = { cells: [], competitors: [] };
  let _anchors = new Map();
  let _clickSubscription = null;
  let _reportRequest = null;
  let _selectedId = null;
  let _selectedCardId = null;

  const canSelect = () =>
    overlayHost &&
    inputFor &&
    picking &&
    typeof source.getReport === 'function';

  function clearCard() {
    _reportRequest?.abort();
    _reportRequest = null;
    _selectedId = null;
    _selectedCardId = null;
    overlayHost?.setEntries(GEOMARKET_OVERLAY_SOURCE_ID, [], CARD_HOST_OPTIONS);
  }

  async function selectCell(gridId) {
    _reportRequest?.abort();
    const request = new AbortController();
    _reportRequest = request;
    _selectedId = gridId;
    try {
      const report = await source.getReport(gridId, { signal: request.signal });
      if (request.signal.aborted || _selectedId !== gridId || !_enabled) return;
      const anchor = _anchors.get(gridId);
      const card = buildReportCard(report);
      if (!anchor || !card) return;
      _selectedCardId = card.id;
      overlayHost.setEntries(
        GEOMARKET_OVERLAY_SOURCE_ID,
        [{ ...card, position: fromDegrees(anchor.lon, anchor.lat) }],
        CARD_HOST_OPTIONS,
      );
      overlayHost.setVisible?.(GEOMARKET_OVERLAY_SOURCE_ID, true);
    } catch (e) {
      if (request.signal.aborted) return;
      console.warn('[Data:GeoMarket] Report error:', e);
      _stats = {
        ..._stats,
        error: e?.message || msg('GeoMarket report failed'),
      };
    } finally {
      if (_reportRequest === request) _reportRequest = null;
    }
  }

  function pickedCellId(hit) {
    if (!hit || hit.surface || !_setIds.has(hit.set)) return null;
    if (typeof hit.id !== 'string' || !hit.id.startsWith(CELL_PICK_PREFIX))
      return null;
    const gridId = hit.id.slice(CELL_PICK_PREFIX.length);
    return _anchors.has(gridId) ? gridId : null;
  }

  function installClickHandler() {
    if (!canSelect() || _clickSubscription || !_viewer) return;
    // Like fire perimeters and drone airspace, ground polygons are NOT claimed
    // in the pick-ownership registry, so sibling layers' cards keep working.
    _clickSubscription = inputFor(_viewer).onClick((event) => {
      const cardHit = overlayHost.hitTest?.(
        event.screenPosition?.x,
        event.screenPosition?.y,
        { sourceId: GEOMARKET_OVERLAY_SOURCE_ID },
      );
      if (cardHit && cardHit.entryId === _selectedCardId) return;
      const picked = event.topHit;
      const gridId = picked ? pickedCellId(event.drawHit) : null;
      if (gridId) {
        selectCell(gridId);
        return;
      }
      if (picked) {
        const pickId = picking.resolvePickId(picked);
        if (pickId && picking.isOwnedByOtherLayer(layer.id, pickId)) return;
      }
      if (_selectedId) clearCard();
    });
  }

  function removeClickHandler() {
    _clickSubscription?.();
    _clickSubscription = null;
  }

  const layer = {
    id: 'geomarket-intelligence',
    name: 'GeoMarket opportunity map',
    icon: '📍',
    source: 'GeoMarket AI',
    updateInterval: 300000,

    init(viewer) {
      if (_viewer) throw new Error('GeoMarket layer is already initialized');
      const n = ++instances;
      _cells = drawOf(viewer).shapes({
        id: `${GEOMARKET_CELL_SET_ID}:${n}`,
        show: false,
      });
      _competitors = drawOf(viewer).shapes({
        id: `${GEOMARKET_COMPETITOR_SET_ID}:${n}`,
        show: false,
      });
      _setIds = new Set([_cells.id]);
      _viewer = viewer;
      _enabled = false;
      _stats = { count: 0, lastUpdate: null, error: null, summary: null };
      overlayHost?.setVisible?.(GEOMARKET_OVERLAY_SOURCE_ID, false);
    },

    enable() {
      _enabled = true;
      if (_cells) _cells.show = true;
      if (_competitors) _competitors.show = true;
      installClickHandler();
    },

    disable() {
      _request?.abort();
      _request = null;
      _enabled = false;
      removeClickHandler();
      clearCard();
      overlayHost?.clearSource?.(GEOMARKET_OVERLAY_SOURCE_ID);
      overlayHost?.setVisible?.(GEOMARKET_OVERLAY_SOURCE_ID, false);
      if (_cells) _cells.show = false;
      if (_competitors) _competitors.show = false;
    },

    async update() {
      if (!_enabled || !_cells) return false;
      _request?.abort();
      const request = new AbortController();
      _request = request;
      try {
        const snap = await source.getSnapshot({ signal: request.signal });
        if (request.signal.aborted || _request !== request || !_enabled)
          return false;
        _cells.set(cellShapes(snap.cells));
        _competitors.set(competitorShapes(snap.competitors));
        _rows = { cells: snap.cells, competitors: snap.competitors };
        _anchors = new Map(snap.cells.map((c) => [c.gridId, cellAnchor(c)]));
        if (_selectedId && !_anchors.has(_selectedId)) clearCard();
        _stats = {
          count: snap.cells.length,
          lastUpdate: Date.now(),
          error: null,
          // Demo data must never read as real market data.
          synthetic: snap.meta?.synthetic === true,
          summary: summarize(snap.cells, snap.competitors),
        };
        return true;
      } catch (e) {
        if (request.signal.aborted || _request !== request || !_enabled)
          return false;
        console.warn('[Data:GeoMarket] Fetch error:', e);
        _stats = {
          ..._stats,
          error: e?.message || msg('GeoMarket backend unavailable'),
        };
        return false;
      } finally {
        if (_request === request) _request = null;
      }
    },

    destroy() {
      _request?.abort();
      _request = null;
      removeClickHandler();
      clearCard();
      overlayHost?.clearSource?.(GEOMARKET_OVERLAY_SOURCE_ID);
      _viewer = null;
      _enabled = false;
      _cells?.dispose();
      _competitors?.dispose();
      _cells = _competitors = null;
      _setIds = new Set();
      _anchors = new Map();
      _rows = { cells: [], competitors: [] };
      _stats = { count: 0, lastUpdate: null, error: null, summary: null };
    },

    /** Plain JSON-safe records for the analyst query engine; [] while off. */
    getAnalystRecords(maxCount = 2000) {
      if (!_enabled) return [];
      const limit = Number.isFinite(maxCount)
        ? Math.max(1, Math.floor(maxCount))
        : 2000;
      return [..._rows.cells]
        .sort((a, b) => b.score - a.score)
        .slice(0, limit)
        .map((c) => ({
          id: c.gridId,
          score: c.score,
          tier: c.tier,
          competitors: c.competitors,
          underserved: c.underserved,
        }));
    },

    getStats() {
      return { ..._stats };
    },
  };
  return layer;
}
