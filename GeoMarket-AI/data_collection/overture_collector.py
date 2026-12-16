"""Overture Maps places: download a bounding-box slice and map it to the POI schema.

Overture places (https://overturemaps.org) merge several sources. Each record keeps its
own source dataset and licence (CDLA-Permissive-2.0, Apache-2.0 or CC0-1.0 in the
Bhubaneswar slice). Contact fields (phones, emails, websites, socials) are deliberately
not extracted. Records are third-party and can be stale: use `min_confidence` and verify
a sample on the ground.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from core.config import BHUBANESWAR, Bbox
from core.geo import valid_coords

RELEASE = "2026-11-18.0"
S3_PATH = "s3://overturemaps-us-west-2/release/{release}/theme=places/type=place/*"

FAST_FOOD = {"fast_food_restaurant", "burger_restaurant", "pizza_restaurant", "sandwich_shop",
             "hot_dog_restaurant", "fried_chicken_restaurant"}
CAFE = {"cafe", "coffee_shop", "tea_room"}
CATEGORY_MAP = {"shopping_mall": "shopping_centre", "hospital": "hospital", "college_university": "college"}
CLOSED = {"closed", "permanently_closed", "temporarily_closed"}


def map_category(taxonomy_primary: str | None) -> str | None:
    """Overture category -> GeoMarket category, or None when the place is not used."""
    t = (taxonomy_primary or "").lower()
    if t in FAST_FOOD:
        return "fast_food"
    if t in CAFE:
        return "cafe"
    if t == "restaurant" or t.endswith("_restaurant"):
        return "restaurant"
    return CATEGORY_MAP.get(t)


def download_slice(bbox: Bbox = BHUBANESWAR, out: str | Path | None = None, release: str = RELEASE) -> Path:
    """Fetch only the rows inside bbox (needs `pip install duckdb`; reads parquet over HTTPS/S3)."""
    try:
        import duckdb
    except ImportError as exc:
        raise RuntimeError("pip install duckdb to download Overture data") from exc
    out = Path(out or f"data/raw/overture/places_bhubaneswar_{release}.parquet")
    out.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    con.execute("INSTALL httpfs; LOAD httpfs; INSTALL spatial; LOAD spatial; SET s3_region='us-west-2';")
    con.execute(f"""
        COPY (
          SELECT id, names."primary" AS name, basic_category, taxonomy."primary" AS taxonomy_primary,
                 array_to_string(taxonomy.hierarchy, ' > ') AS taxonomy_path, confidence,
                 brand.names."primary" AS brand, operating_status,
                 ST_Y(geometry) AS latitude, ST_X(geometry) AS longitude,
                 addresses[1].freeform AS address, sources[1].dataset AS source_dataset,
                 sources[1].license AS source_license, sources[1].update_time AS source_update_time
          FROM read_parquet('{S3_PATH.format(release=release)}', hive_partitioning=1)
          WHERE bbox.xmin BETWEEN {bbox.west} AND {bbox.east} AND bbox.ymin BETWEEN {bbox.south} AND {bbox.north}
        ) TO '{out.as_posix()}' (FORMAT PARQUET)""")
    return out


def load_places(path: str | Path, min_confidence: float = 0.5, release: str = RELEASE) -> pd.DataFrame:
    """Read a downloaded slice and return rows in the POI schema (only categories the platform uses)."""
    raw = pd.read_parquet(path)
    raw = raw[~raw["operating_status"].fillna("").isin(CLOSED)]
    raw = raw[raw["confidence"].fillna(0) >= min_confidence]
    cat = raw["taxonomy_primary"].map(map_category)
    raw = raw[cat.notna()].assign(category=cat[cat.notna()])
    raw = raw[valid_coords(raw["latitude"], raw["longitude"])]
    ds = raw["source_dataset"].fillna("unknown")
    out = pd.DataFrame({
        "poi_id": "ovt_" + raw["id"].astype(str),
        "name": raw["name"].fillna(""),
        "brand": raw["brand"].fillna(""),
        "category": raw["category"],
        "latitude": raw["latitude"].astype(float),
        "longitude": raw["longitude"].astype(float),
        "source": "overture:" + ds,
        "collected_at": release.split(".")[0],
        "license": raw["source_license"].fillna("see Overture source"),
        "geo_accuracy_m": 25,
        "confidence": raw["confidence"].astype(float),
    })
    return out.drop_duplicates("poi_id").reset_index(drop=True)
