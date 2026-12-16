# GeoMarket opportunity map

A layer that draws scored 500 m market-opportunity cells and QSR competitor
clusters from an operator-run **GeoMarket AI** backend (a separate FastAPI
service, repository `GeoMarket-AI`).

- Layer id `geomarket-intelligence`, share token `03`, panel group
  Infrastructure, voice-off (the Realtime prompt is at its budget).
- Code: `src/layers/geomarket/` (`model.js` record shaping, `source.js` API
  client, `index.js` layer), wired in `src/app/layers/geomarket.js`,
  `src/app/constructCatalog.js`, `src/app/sourceComposition.js` and
  `src/standalone/layerSources.js`.
- The page's CSP blocks plain-http origins, so the layer calls same-origin
  `/api/{market,nlp,vision,data}/…`. The dev server proxies those to
  `GEOMARKET_PROXY_TARGET` (default `http://127.0.0.1:8000`); in production
  nginx does. Override the base with `VITE_GEOMARKET_API_URL` (https only).
- Cells are green (high), yellow (moderate), faint grey (low); a white outline
  marks under-served cells. Competitors are ground discs coloured by DBSCAN
  cluster; grey discs are isolated outlets.
- Clicking a cell asks `/api/market/report` for that cell and shows its `card`
  (score, strengths, weaknesses, nearest competitor, top complaint) as an
  overlay card.
- When the backend serves synthetic demo data, `getStats().synthetic` is true.
  Scores are a hand-weighted index, not a revenue forecast.

Gates run for this change: `node --test src/layers/geomarket/*.test.mjs`,
`npm run i18n`, `npm run format:check`, `npm run check:boundaries`,
`npm run layer-token:check`, plus the `src/data`, `src/app`, `src/voice`,
`src/ui` and `src/i18n` suites. `npm run test:track` and the browser gates were
not run.
