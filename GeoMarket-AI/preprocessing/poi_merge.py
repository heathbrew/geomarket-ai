"""Merge a second POI source into a primary one without double-counting outlets."""
from __future__ import annotations

import re
from difflib import SequenceMatcher

import numpy as np
import pandas as pd
from sklearn.neighbors import BallTree

from core.config import EARTH_RADIUS_M, FOOD_CATEGORIES

_NOISE = re.compile(r"\b(restaurant|hotel|cafe|the|and|bhubaneswar|bhubaneshwar|odisha|pvt|ltd)\b")


def _norm(name: str) -> str:
    return re.sub(r"\s+", " ", _NOISE.sub(" ", re.sub(r"[^a-z0-9 ]", " ", str(name).lower()))).strip()


def _group(cat: str) -> str:
    return "food" if cat in FOOD_CATEGORIES else cat


def name_similarity(a: str, b: str) -> float:
    a, b = _norm(a), _norm(b)
    if not a or not b:
        return 0.0
    ta, tb = set(a.split()), set(b.split())
    if ta <= tb or tb <= ta:  # "KFC" vs "KFC Saheed Nagar": one name extends the other
        return 0.9
    return SequenceMatcher(None, a, b).ratio()


def merge_pois(primary: pd.DataFrame, extra: pd.DataFrame, radius_m: float = 50.0,
               min_name_similarity: float = 0.6) -> tuple[pd.DataFrame, dict]:
    """Add rows of `extra` that are not already in `primary`.

    An extra row is a duplicate when a primary row of the same group (restaurants, fast food and
    cafes form one `food` group) lies within radius_m AND the names are similar, or either name is
    missing. Primary rows always win, so existing OpenStreetMap records are never replaced.
    """
    if extra.empty:
        return primary.copy(), {"added": 0, "duplicates": 0, "added_by_category": {}}
    keep = np.ones(len(extra), dtype=bool)
    extra = extra.reset_index(drop=True)
    groups_p = primary["category"].map(_group).to_numpy()
    groups_e = extra["category"].map(_group).to_numpy()
    for g in np.unique(groups_e):
        pi = np.where(groups_p == g)[0]
        ei = np.where(groups_e == g)[0]
        if len(pi) == 0:
            continue
        tree = BallTree(np.radians(primary.iloc[pi][["latitude", "longitude"]].to_numpy()), metric="haversine")
        for j in ei:
            pt = np.radians(extra.loc[[j], ["latitude", "longitude"]].to_numpy())
            near = tree.query_radius(pt, r=radius_m / EARTH_RADIUS_M)[0]
            for k in near:
                pn, en = primary.iloc[pi[k]]["name"], extra.loc[j, "name"]
                if not _norm(pn) or not _norm(en) or name_similarity(pn, en) >= min_name_similarity:
                    keep[j] = False
                    break
    added = extra[keep]
    merged = pd.concat([primary, added.drop(columns=[c for c in added.columns if c not in primary.columns])],
                       ignore_index=True)
    return merged, {"added": int(keep.sum()), "duplicates": int((~keep).sum()),
                    "added_by_category": added["category"].value_counts().to_dict()}
