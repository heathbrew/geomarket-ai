# GeoMarket AI

AI-powered competitor intelligence and geospatial market-opportunity detection.
Pilot: **Quick Service Restaurants in Bhubaneswar, Odisha**. The 3D globe is a
fork of [God's Eye View](https://github.com/bilawalsidhu/gods-eye-view) (kept in
`../gods-eye-view`); this repository is the independent ML/API backend that
feeds it.

## What works today, and what does not

| Capability | State |
|---|---|
| 500 m grid, feature engineering (Dataset C), data-quality checks | **Working, tested** |
| OSM/Overpass collector (POIs + roads) | **Run live** for Bhubaneswar (539 POIs, 106,832 road segments); raw results cached in `data/raw/business/` |
| Overture Maps places (`data_collection/overture_collector.py`) | **Downloaded and merged**: 1,781 usable places in the box, 1,684 added after de-duplication, taking POIs from 539 to 2,223 and restaurants from 66 to 738. Third-party records: confidence-filtered (≥ 0.5) but **not field-verified** |
| ESA WorldCover land cover | **Downloaded** (Bhubaneswar window) and turned into a built-up-share feature (`builtup_share`) in the score |
| DBSCAN / HDBSCAN competitor clusters, K-Means segments + silhouette / Davies-Bouldin / stability | **Working, tested** |
| Transparent weighted location score with per-feature evidence | **Working, tested** (a hand-weighted index, *not* a trained predictor) |
| Review sentiment + aspect classification (pricing, quality, service, parking, accessibility, ambience) | Lexicon engine works offline; DistilBERT path implemented, **needs `requirements-ml.txt` and was not run here** |
| Topic discovery | TF-IDF/NMF works; BERTopic path optional and unrun |
| Bi-temporal change detection | **Working, tested** (classical image differencing) |
| YOLO infrastructure detection | Training/inference code written; **no trained weights ship**. `/api/vision/detect` returns 503 until you train some |
| SegFormer land-use segmentation | Inference + fine-tuning code and `/api/vision/segment`; post-processing is unit-tested, **no checkpoint ships and nothing was trained** (503 until you supply one) |
| Qdrant review search (`/api/nlp/search`) | **Working, tested** (in-process Qdrant, TF-IDF + SVD embeddings); needs reviews loaded, otherwise 409 |
| Entity recognition (`/api/nlp/entities`) | Gazetteer + pattern matcher **working, tested**; spaCy path optional and unrun; GLiNER not wired |
| Experiment tracking | JSON-lines log **working, tested**; MLflow path used when `MLFLOW_TRACKING_URI` is set, **not run** |
| Five-screen web UI (`/ui/`) | **Working**: Market Explorer, Competitor Intelligence, Infrastructure Detection, Opportunity Map, AI Market Analyst; map tiles need internet |
| XGBoost supervised scoring | Training with spatial hold-out CV works on any labelled CSV; **needs real outlet-performance data** you must supply |
| PostGIS sync | Schema + code written; **untested against a live server** |
| Docker/nginx deployment | Files written; **not built or run here** |
| God's Eye View layer (`geomarket-intelligence`) | Layer, source, registry wiring and tests added to the fork; **verified rendering on the live globe in dev** |

The API boots on **synthetic demo data** (`source: "synthetic"`, flagged in every
response and report). Scores computed from it are not real market intelligence.
Review text from public sites is **not scraped**; supply licensed reviews via
`data_collection/review_collector.py`.

## Quick start (Windows PowerShell)

```powershell
cd GeoMarket-AI
python -m venv .venv ; .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m pytest -q                       # 56 tests
uvicorn api.main:app --port 8000          # web UI http://localhost:8000/ui/  ·  API docs /docs
```

Frontend (separate terminal):

```powershell
cd ..\gods-eye-view
npm install
npm run dev                               # http://localhost:4173
# /api/market etc. are proxied to http://127.0.0.1:8000 (GEOMARKET_PROXY_TARGET)
```

In the layer panel (Infrastructure group) switch on **GeoMarket opportunity map**.

Real data instead of synthetic:

```powershell
# needs network; also place a grid_id,population_density CSV at data/processed/population.csv
python scripts/build_dataset.py --source osm
```

## API

| Endpoint | Purpose |
|---|---|
| `GET /api/health` | status, dataset metadata |
| `POST /api/data/collect` `{source}` | build dataset: `synthetic`, `osm`, `processed` |
| `GET /api/market/grid?tier=&min_score=` | scored cells as GeoJSON polygons |
| `POST /api/market/clusters` `{method,eps_m,min_samples}` | competitor clusters (DBSCAN/HDBSCAN) + GeoJSON points |
| `GET /api/market/segments?k=` | K-Means market segments + metrics |
| `POST /api/market/score` `{grid_id \| lat,lon}` | score, tier, ranked evidence |
| `POST /api/market/report` | markdown report with caveats |
| `POST /api/market/analyst` `{question}` | grounded Q&A over computed outputs (rule-based; no free-text generation) |
| `POST /api/nlp/sentiment` `{texts}` | sentiment + aspects |
| `POST /api/vision/change` | before/after change detection (base64 images) |
| `POST /api/vision/detect` | YOLO detections (503 until weights exist) |
| `POST /api/vision/segment` | land-use shares from SegFormer (503 until a checkpoint exists) |
| `POST /api/nlp/entities`, `POST /api/nlp/search` | entities in text; semantic review search |

## Scoring model

`models/prediction/scoring.py`: weighted sum of robust-min-max-normalised features
(population 0.22, commercial 0.15, competitor density 0.15 inverted, residential
0.10, education 0.10, road 0.10, competitor-review sentiment 0.10 inverted,
infrastructure growth 0.08). A feature with no variation across the city (for example sentiment when no reviews are loaded) is switched off and the remaining weights are rescaled; `meta.inactive_features` and every report say which. Scores are **relative within the study area**, so
they rank cells; they do not forecast revenue. Replace with the XGBoost model
only after you hold a validated target (outlet revenue or footfall).

## Layout

```
core/ data_collection/ preprocessing/ models/{clustering,nlp,computer_vision,prediction}/
api/{routes,services}/ database/ deployment/ scripts/ tests/ docs/
```

## Deployment

```powershell
copy .env.example .env     # set POSTGRES_PASSWORD
# put TLS certs in deployment/certs (fullchain.pem, privkey.pem)
docker compose -f deployment/docker-compose.yml --env-file .env up --build
```

Training (YOLO, DistilBERT, XGBoost) runs on a separate machine; copy artifacts
into `artifacts/`. See [docs/LICENSING.md](docs/LICENSING.md) before commercial use.

## Open data used and how to refresh it

| Data | File | Licence | Refresh |
|---|---|---|---|
| OpenStreetMap | `data/raw/business/osm_*.csv` | ODbL | `python scripts/build_dataset.py --source osm` (add `refresh_osm=True` in code to re-query Overpass) |
| Overture places `2026-11-18.0` | `data/raw/overture/places_bhubaneswar_2026-11-18.0.parquet` | CDLA-Permissive-2.0 / Apache-2.0 / CC0-1.0 per record | `overture_collector.download_slice()` (needs `pip install duckdb`) |
| ESA WorldCover 2021 v200 | `data/raw/landcover/esa_worldcover_2021_v200_bhubaneswar.tif` | CC BY 4.0 | `landcover_collector.download_window()` |
| WorldPop 2020 1 km | `data/raw/population/ind_ppp_2020_1km_Aggregated.tif` | CC BY 4.0 | download from worldpop.org |

Category assumptions when mapping Overture: pizza, burger, sandwich and fried-chicken restaurants count as fast food
(QSR competitors); `college_university` counts as college and may include coaching institutes; `hospital` may include
clinics. Overture records can be stale, so verify a field sample before relying on competitor counts.
