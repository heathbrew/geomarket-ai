# GeoMarket AI

Competitor intelligence and market-opportunity detection for quick service restaurants (QSR). Pilot city:
**Bhubaneswar, Odisha**. The repository bundles two parts and the **real dataset**, so a fresh clone runs locally
with two commands.

| Folder | What it is |
|---|---|
| `GeoMarket-AI/` | Python backend (FastAPI): data pipeline, clustering, scoring, NLP/vision modules, five-screen web app, tests |
| `gods-eye-view/` | Fork of the open-source [God's Eye View](https://github.com/bilawalsidhu/gods-eye-view) 3D globe with the added `geomarket-intelligence` layer (MIT, see its `LICENSE`) |
| `GeoMarket-AI/data/` | Real data used by the app: `raw/` (downloads) and `processed/` (grid, POIs, roads) |
| `paper/` | Term paper (research-paper format) |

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
.venv\Scripts\python -m pytest -q GeoMarket-AI          # Windows   (57 tests)
.venv/bin/python -m pytest -q GeoMarket-AI              # macOS / Linux
```

## Hosting note

GitHub Pages serves static files only. It cannot run the Python backend or God's Eye View's server-side data
proxies, and Pages from a *private* repository needs a paid GitHub plan.
