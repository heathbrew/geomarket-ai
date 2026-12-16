"""Export the real dataset and precomputed results as static JSON for the GitHub Pages site.

    python GeoMarket-AI/scripts/export_static.py            # writes site/data/*.json

Nothing here runs at page-view time: the site loads these files and does the light maths in the browser.
Synthetic demo data is refused, so the published site can only ever show the real dataset.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from api.services.market_service import MarketService  # noqa: E402
from models.clustering.dbscan import cluster_dbscan, cluster_hdbscan  # noqa: E402
from models.clustering.kmeans import cluster_stability, segment_cells  # noqa: E402
from models.prediction.scoring import HIGH, LABELS, MODERATE, WEIGHTS  # noqa: E402
from preprocessing.feature_engineering import is_competitor  # noqa: E402

OUT = ROOT.parent / "Deployments" / "data"
FEATURES = list(WEIGHTS)
CELL_COLS = (
    ["grid_id", "row", "col", "south", "west", "north", "east", "latitude", "longitude",
     "population_density", "competitor_count", "competitor_density", "commercial_density", "residential_density",
     "road_density", "education_count", "restaurant_count", "builtup_share", "customer_sentiment",
     "infrastructure_growth", "demand_index", "competitors_nearby", "location_attractiveness", "tier", "underserved"]
    + [f"norm_{f}" for f in FEATURES]
)


def _round(v, nd=4):
    if isinstance(v, (bool, np.bool_)):
        return bool(v)
    if isinstance(v, (int, np.integer)):
        return int(v)
    if isinstance(v, (float, np.floating)):
        return None if np.isnan(v) else round(float(v), nd)
    return v


def table(df: pd.DataFrame, cols: list[str], nd: int = 4) -> dict:
    return {"columns": cols, "rows": [[_round(v, nd) for v in r] for r in df[cols].itertuples(index=False, name=None)]}


def main() -> None:
    svc = MarketService()
    svc.build("processed")
    meta, cells, pois = svc.meta, svc.cells.copy(), svc.pois.copy()
    if meta.get("synthetic"):
        raise SystemExit("Refusing to export synthetic demo data.")
    OUT.mkdir(parents=True, exist_ok=True)

    # ---- cells (features, normalised features for client-side re-scoring, base score)
    for col in CELL_COLS:
        if col not in cells.columns:
            cells[col] = 0 if col == "competitors_nearby" else np.nan
    (OUT / "cells.json").write_text(json.dumps(table(cells, CELL_COLS), separators=(",", ":")), encoding="utf-8")

    # ---- places (all of them; competitor flag lets the page draw and cluster them)
    pois["is_competitor"] = is_competitor(pois)
    pois["source_name"] = pois["source"].astype(str)
    pcols = ["poi_id", "name", "brand", "category", "latitude", "longitude", "source_name", "license", "is_competitor"]
    (OUT / "pois.json").write_text(json.dumps(table(pois.fillna(""), pcols, 6), separators=(",", ":")), encoding="utf-8")

    # ---- reference clustering results, used by the JS parity tests and shown as the HDBSCAN option
    comp = pois[pois["is_competitor"]].reset_index(drop=True)
    clusters = {"order": comp["poi_id"].tolist(),
                "dbscan_300_3": cluster_dbscan(comp, 300, 3).tolist(),
                "dbscan_500_3": cluster_dbscan(comp, 500, 3).tolist(),
                "hdbscan_4": cluster_hdbscan(comp, 4).tolist()}
    (OUT / "clusters.json").write_text(json.dumps(clusters, separators=(",", ":")), encoding="utf-8")

    # ---- market segments
    labels, m, profile = segment_cells(cells, k=4)
    m["stability_ari"] = cluster_stability(cells, k=4, seeds=(1, 2, 3))
    segments = {"metrics": m, "labels": [int(x) for x in labels], "grid_ids": cells["grid_id"].tolist(),
                "profile": profile.reset_index().round(3).to_dict("records")}
    (OUT / "segments.json").write_text(json.dumps(segments, separators=(",", ":")), encoding="utf-8")

    # ---- meta: weights, thresholds, provenance
    inactive = list(meta.get("inactive_features", []))
    meta_out = {
        "source": meta.get("source"), "synthetic": False, "built_at": meta.get("built_at"),
        "n_cells": int(len(cells)), "n_pois": int(len(pois)), "n_competitors": int(len(comp)),
        "n_reviews": int(meta.get("n_reviews", 0)), "cell_size_m": int(meta.get("cell_size_m", 500)),
        "bbox": [svc.bbox.south, svc.bbox.west, svc.bbox.north, svc.bbox.east],
        "features": [{"id": f, "label": LABELS[f], "weight": WEIGHTS[f][0], "direction": WEIGHTS[f][1],
                      "active": f not in inactive} for f in FEATURES],
        "inactive_features": inactive,
        "thresholds": {"high": HIGH, "moderate": MODERATE},
        "tier_counts": {k: int(v) for k, v in cells["tier"].value_counts().items()},
        "underserved": int(cells["underserved"].sum()),
        "overture": {k: v for k, v in meta.items() if k.startswith("overture")},
        "attribution": [
            "© OpenStreetMap contributors (ODbL 1.0)",
            "Overture Maps places 2026-11-18.0 (CDLA-Permissive-2.0, Apache-2.0, CC0-1.0 per record)",
            "WorldPop 2020 (CC BY 4.0)",
            "ESA WorldCover 2021 v200 (CC BY 4.0)",
        ],
        "notes": "Scores are a hand-weighted index, not a prediction of sales. Place records are third-party and not field-verified.",
    }
    (OUT / "meta.json").write_text(json.dumps(meta_out, indent=1), encoding="utf-8")
    sizes = {p.name: round(p.stat().st_size / 1024) for p in OUT.glob("*.json")}
    print("exported to", OUT, "(KB):", sizes)


if __name__ == "__main__":
    main()
