"""PostGIS persistence (optional; the API also runs from CSV files in data/processed).

Needs `psycopg` (requirements-ml.txt) and DATABASE_URL, e.g.
postgresql://geomarket:secret@localhost:5432/geomarket
NOTE: exercised only against a live PostGIS server; there is no automated test for it here.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import pandas as pd

SCHEMA = Path(__file__).with_name("schema.sql")


def connect(url: str | None = None):
    try:
        import psycopg
    except ImportError as exc:
        raise RuntimeError("Install psycopg (pip install 'psycopg[binary]') to use PostGIS") from exc
    url = url or os.getenv("DATABASE_URL")
    if not url:
        raise RuntimeError("DATABASE_URL is not set")
    return psycopg.connect(url)


def init_schema(conn) -> None:
    conn.execute(SCHEMA.read_text(encoding="utf-8"))
    conn.commit()


def sync_service(service, conn) -> dict:
    """Replace database contents with the service's current dataset in one transaction."""
    pois, cells, meta = service.pois, service.cells, service.meta
    with conn.transaction():
        run_id = conn.execute(
            "INSERT INTO model_runs (data_source, model_name, params, metrics) VALUES (%s,%s,%s,%s) RETURNING run_id",
            (meta.get("source", "unknown"), "transparent_weighted_index_v1",
             json.dumps({"cell_size_m": meta.get("cell_size_m")}), json.dumps(meta.get("tier_counts", {}))),
        ).fetchone()[0]
        conn.execute("TRUNCATE reviews, pois, grid_cells CASCADE")
        with conn.cursor() as cur:
            cur.executemany(
                "INSERT INTO pois (poi_id,name,brand,category,geom,source,license,collected_at,geo_accuracy_m) "
                "VALUES (%s,%s,%s,%s,ST_SetSRID(ST_MakePoint(%s,%s),4326),%s,%s,%s,%s)",
                [(r.poi_id, r.name or "", r.brand or "", r.category, r.longitude, r.latitude,
                  r.source, r.license, r.collected_at, r.geo_accuracy_m) for r in pois.itertuples()],
            )
            cur.executemany(
                "INSERT INTO grid_cells (grid_id,geom,population_density,restaurant_count,competitor_count,"
                "competitor_density,commercial_density,road_density,residential_density,education_count,"
                "customer_sentiment,infrastructure_growth,location_attractiveness,tier,underserved,model_run_id) "
                "VALUES (%s,ST_MakeEnvelope(%s,%s,%s,%s,4326),%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                [(r.grid_id, r.west, r.south, r.east, r.north, r.population_density, int(r.restaurant_count),
                  int(r.competitor_count), r.competitor_density, r.commercial_density, r.road_density,
                  r.residential_density, int(r.education_count), r.customer_sentiment,
                  r.infrastructure_growth, r.location_attractiveness, r.tier, bool(r.underserved), run_id)
                 for r in cells.itertuples()],
            )
    return {"run_id": run_id, "pois": len(pois), "cells": len(cells)}


def read_cells(conn) -> pd.DataFrame:
    return pd.read_sql("SELECT * FROM grid_cells", conn)
