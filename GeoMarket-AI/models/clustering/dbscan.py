"""Density clustering of competitor locations (DBSCAN / HDBSCAN, haversine)."""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.cluster import DBSCAN, HDBSCAN

from core.config import EARTH_RADIUS_M


def _coords_rad(df: pd.DataFrame) -> np.ndarray:
    return np.radians(df[["latitude", "longitude"]].to_numpy())


def cluster_dbscan(points: pd.DataFrame, eps_m: float = 300.0, min_samples: int = 3) -> np.ndarray:
    """Labels per point; -1 is noise (isolated outlet)."""
    if len(points) == 0:
        return np.array([], dtype=int)
    model = DBSCAN(eps=eps_m / EARTH_RADIUS_M, min_samples=min_samples, metric="haversine", algorithm="ball_tree")
    return model.fit_predict(_coords_rad(points))


def cluster_hdbscan(points: pd.DataFrame, min_cluster_size: int = 4) -> np.ndarray:
    """Variable-density clusters; no eps needed."""
    if len(points) < max(min_cluster_size, 2):
        return np.full(len(points), -1, dtype=int)
    model = HDBSCAN(min_cluster_size=min_cluster_size, metric="haversine", algorithm="ball_tree")
    return model.fit_predict(_coords_rad(points))


def summarise_clusters(points: pd.DataFrame, labels: np.ndarray) -> pd.DataFrame:
    """One row per cluster: size, centroid, radius and category mix."""
    df = points.assign(cluster=labels)
    df = df[df.cluster >= 0]
    rows = []
    for cid, g in df.groupby("cluster"):
        lat, lon = g.latitude.mean(), g.longitude.mean()
        dy = (g.latitude - lat) * 111_320
        dx = (g.longitude - lon) * 111_320 * np.cos(np.radians(lat))
        rows.append({
            "cluster_id": int(cid), "size": int(len(g)), "latitude": float(lat), "longitude": float(lon),
            "radius_m": float(np.sqrt(dx**2 + dy**2).max()),
            "members": g["poi_id"].tolist(),
        })
    cols = ["cluster_id", "size", "latitude", "longitude", "radius_m", "members"]
    return pd.DataFrame(rows, columns=cols)
