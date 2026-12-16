/** Finish unmatched API requests before Vite's HTML fallback. Install last. */
const GEOMARKET_PATH = /^\/(market|nlp|vision|data)\//;

export function apiNotFoundPlugin() {
  const install = (server) => {
    server.middlewares.use('/api', (req, res, next) => {
      // The GeoMarket AI backend is proxied by the dev server's own proxy.
      if (server.config?.server?.proxy && GEOMARKET_PATH.test(req.url ?? ''))
        return next();
      res.writeHead(404, {
        'Content-Type': 'application/json',
        'Cache-Control': 'no-store',
      });
      res.end(JSON.stringify({ error: 'Unknown API route' }));
    });
  };
  return {
    name: 'api-not-found',
    configureServer: install,
    configurePreviewServer: install,
  };
}
