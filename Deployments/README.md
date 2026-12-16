# Deployments: the static website

A server-free site (HTML, CSS, JavaScript) published with GitHub Pages. It has no backend.

- `data/` precomputed real results, written by `GeoMarket-AI/scripts/export_static.py`
- `../Models/` the models saved by the training notebook; the site loads them and runs them **in the browser**
  (`qsr_suitability.onnx` through onnxruntime-web, `kmeans_segments.json` in plain JavaScript)
- `js/` ports of the Python scoring, DBSCAN, analyst, text analysis and change detection, tested against the Python
  (`node --test Deployments/tests/core.test.mjs`)
- `vendor/` Leaflet and onnxruntime-web (CPU/WebAssembly, single thread), vendored so no CDN is needed

Preview exactly as Pages serves it: `3.preview-site.bat` (Windows) or `./3.preview-site.sh`, which assembles
`Deployments/` plus `Models/` into `_site/` and serves it at http://127.0.0.1:8080/.
Opening `index.html` straight from disk does not work (browsers block `fetch` on `file://`).

Deploy: `.github/workflows/pages.yml` assembles the same `_site/` and publishes it. In the repository settings choose
Pages -> Source: **GitHub Actions**. GitHub Pages needs a public repository on the free plan.
