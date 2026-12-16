"""Review text cleaning."""
from __future__ import annotations

import re

import pandas as pd

_URL = re.compile(r"https?://\S+|www\.\S+")
_WS = re.compile(r"\s+")


def clean_text(text: str) -> str:
    if not isinstance(text, str):
        return ""
    text = _URL.sub(" ", text)
    return _WS.sub(" ", text).strip()


def clean_reviews(df: pd.DataFrame, min_chars: int = 5) -> pd.DataFrame:
    out = df.copy()
    out["review_text"] = out["review_text"].map(clean_text)
    out = out[out["review_text"].str.len() >= min_chars]
    return out.drop_duplicates(["business_id", "review_text"]).reset_index(drop=True)
