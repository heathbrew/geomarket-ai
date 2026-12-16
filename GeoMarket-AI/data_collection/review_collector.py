"""Review ingestion.

This module deliberately does NOT scrape review sites: most platforms forbid it
in their terms. Load reviews you are licensed to use (exports, licensed
datasets, your own survey data) from CSV/JSON in the schema below.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

REQUIRED = ["review_text"]
COLUMNS = [
    "review_id", "business_id", "business_name", "business_category", "latitude", "longitude",
    "review_text", "sentiment_label", "topic_label", "source", "collection_date",
]


def load_reviews(path: str | Path, source: str | None = None) -> pd.DataFrame:
    path = Path(path)
    df = pd.read_json(path) if path.suffix == ".json" else pd.read_csv(path)
    missing = [c for c in REQUIRED if c not in df.columns]
    if missing:
        raise ValueError(f"reviews file missing required columns: {missing}")
    for col in COLUMNS:
        if col not in df.columns:
            df[col] = None
    if source:
        df["source"] = source
    if df["review_id"].isna().all():
        df["review_id"] = [f"rev_{i:06d}" for i in range(len(df))]
    return df[COLUMNS]
