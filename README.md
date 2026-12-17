# GeoMarket AI

### **Open the live site: https://heathbrew.github.io/geomarket-ai/**

> Runs entirely in your browser (no server). Every tab starts with an "In plain words" panel that explains what it shows.

Competitor intelligence and market-opportunity detection for quick service restaurants (QSR). Pilot city:
**Bhubaneswar, Odisha**. The repository bundles two parts and the **real dataset**, so a fresh clone runs locally
with two commands.

| Folder | What it is |
|---|---|
| `Notebook/ModelTraining.ipynb` | imports the downloaded dataset, trains and evaluates the models, saves them to `Models/` (committed with outputs) |
| `Models/` | the saved models (`qsr_suitability.onnx`, `kmeans_segments.json`), metrics, model card and figures |
| `Deployments/` | **static website** (HTML/CSS/JS, no server) that loads `Models/` and runs them in the browser; deployed with GitHub Pages |
| `GeoMarket-AI/` | Python backend (FastAPI): data pipeline, scoring, NLP/vision modules, five-screen web app, tests, **the real dataset in `data/`** |
| `gods-eye-view/` | Fork of the open-source [God's Eye View](https://github.com/bilawalsidhu/gods-eye-view) 3D globe with the added `geomarket-intelligence` layer (MIT, see its `LICENSE`) |
| `paper/` | Term paper (research-paper format) |

Two ways to run it:

1. **Full local stack** (globe + API): `1.start` then `2.run`, below.
2. **Static site** (no server, what GitHub Pages serves): `3.preview-site.bat` / `./3.preview-site.sh`.

## Quick start

Requirements: **Python 3.11+** and **Node.js 24+**.

| Step | Windows | macOS / Linux |
|---|---|---|
| 1. Setup (creates `.venv`, installs `requirements.txt`, installs and builds the globe) | `1.start.bat` | `./1.start.sh` |
| 2. Run (starts both servers and opens the browser) | `2.run.bat` | `./2.run.sh` |

After step 2:
- Globe (God's Eye View, production build): http://127.0.0.1:4173 (GeoMarket layer on; click a cell for its report)
- Web app with five screens: http://127.0.0.1:8000/ui/
- API docs: http://127.0.0.1:8000/docs

The globe's first load needs internet (satellite basemap tiles); the web app map uses OpenStreetMap tiles.

## Model training and the static site

`Notebook/ModelTraining.ipynb` trains a **site-suitability model**: where QSR outlets already are in Bhubaneswar, from
demand-side features, validated with spatial blocks and compared with simple baselines (selected model: logistic
regression, held-out ROC-AUC 0.913, 95% CI 0.85-0.97, not distinguishable from the hand-weighted demand index).
It is not a sales model. See `Models/MODEL_CARD.md`. The site in `Deployments/` runs the saved ONNX model in the browser.
GitHub Pages publishing is defined in `.github/workflows/pages.yml` and needs a public repository on the free plan.

## Real data only

The backend loads `GeoMarket-AI/data/processed` at start and **never falls back to synthetic demo data**
(`GEOMARKET_BOOT_SOURCE=processed`; synthetic builds are never written to disk). Sources:

| Data | Licence |
|---|---|
| OpenStreetMap points of interest and roads (Overpass, queried Nov 2026) | ODbL 1.0, © OpenStreetMap contributors |
| Overture Maps places, release 2026-11-18.0 (Bhubaneswar slice) | CDLA-Permissive-2.0 / Apache-2.0 / CC0-1.0 per record |
| WorldPop 2020 1 km population | CC BY 4.0 |
| ESA WorldCover 2021 v200 land cover | CC BY 4.0 |

Current dataset: 2,223 points of interest (539 OSM + 1,684 Overture), 149 QSR competitors, 1,558 cells of 500 m.
Overture records are third-party and **not field-verified**. Merging with OpenStreetMap makes the combined database
subject to ODbL share-alike. Rebuild from raw sources with `requirements-data.txt` and
`GeoMarket-AI/scripts/build_dataset.py --source osm`.

## Honest status

- Scores are a **hand-weighted index**, not a prediction of sales. Features with no variation (customer sentiment,
  infrastructure growth) are switched off and the weights rescaled; each report names them.
- No reviews, outlet-sales data or trained YOLO / SegFormer / DistilBERT / XGBoost models are included; those
  endpoints answer 503 or 409 instead of faking results. See `GeoMarket-AI/docs/proposal/`.
- God's Eye View's own documentation says its `build` + `preview` mode is not a hardened production server. For a
  public deployment put both services behind a proper reverse proxy (see `GeoMarket-AI/deployment/`).
- Docker, PostGIS and MLflow files are written but were not run.

## Tests

```
.venv\Scripts\python -m pytest -q GeoMarket-AI          # Windows   (63 tests)
.venv/bin/python -m pytest -q GeoMarket-AI              # macOS / Linux
```

## Hosting note

GitHub Pages serves static files only. It cannot run the Python backend or God's Eye View's server-side data
proxies, and Pages from a *private* repository needs a paid GitHub plan.
