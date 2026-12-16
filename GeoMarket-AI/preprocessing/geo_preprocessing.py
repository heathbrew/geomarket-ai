"""Dataset validation / cleaning for geographic tables (Dataset C inputs)."""
from __future__ import annotations

import pandas as pd

from core.config import BHUBANESWAR, Bbox
from core.geo import valid_coords


def validate_pois(df: pd.DataFrame, bbox: Bbox = BHUBANESWAR) -> dict:
    """Return a data-quality report (does not mutate)."""
    ok = valid_coords(df["latitude"], df["longitude"])
    inside = (
        df["latitude"].between(bbox.south, bbox.north) & df["longitude"].between(bbox.west, bbox.east)
    )
    return {
        "rows": int(len(df)),
        "missing_coordinates": int((~ok).sum()),
        "outside_bbox": int((ok & ~inside).sum()),
        "duplicate_ids": int(df["poi_id"].duplicated().sum()),
        "duplicate_name_location": int(df.duplicated(["name", "category", "latitude", "longitude"]).sum()),
        "missing_source": int(df["source"].isna().sum()) if "source" in df else len(df),
        "missing_name_pct": float((df["name"].fillna("") == "").mean() * 100) if len(df) else 0.0,
    }


def clean_pois(df: pd.DataFrame, bbox: Bbox = BHUBANESWAR) -> pd.DataFrame:
    out = df.copy()
    out["latitude"] = pd.to_numeric(out["latitude"], errors="coerce")
    out["longitude"] = pd.to_numeric(out["longitude"], errors="coerce")
    out = out[valid_coords(out["latitude"], out["longitude"])]
    out = out[out["latitude"].between(bbox.south, bbox.north) & out["longitude"].between(bbox.west, bbox.east)]
    out = out.drop_duplicates("poi_id").drop_duplicates(["name", "category", "latitude", "longitude"])
    return out.reset_index(drop=True)
