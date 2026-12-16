"""K-Means market segmentation of grid cells."""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.metrics import davies_bouldin_score, silhouette_score
from sklearn.preprocessing import StandardScaler

SEGMENT_FEATURES = [
    "population_density", "commercial_density", "competitor_density",
    "road_density", "residential_density",
]


def segment_cells(grid: pd.DataFrame, k: int = 4, seed: int = 42, features=SEGMENT_FEATURES):
    """Return (labels, metrics, centroid profile). Cells with no signal get label -1."""
    active = grid[(grid[features].sum(axis=1) > 0)]
    if len(active) <= k:
        raise ValueError(f"need more than k={k} active cells, got {len(active)}")
    X = StandardScaler().fit_transform(active[features])
    km = KMeans(n_clusters=k, n_init=10, random_state=seed).fit(X)
    labels = pd.Series(-1, index=grid.index)
    labels.loc[active.index] = km.labels_
    metrics = {
        "k": k,
        "silhouette": float(silhouette_score(X, km.labels_)),
        "davies_bouldin": float(davies_bouldin_score(X, km.labels_)),
        "inertia": float(km.inertia_),
    }
    profile = active.assign(segment=km.labels_).groupby("segment")[features].mean()
    profile["cells"] = active.assign(segment=km.labels_).groupby("segment").size()
    profile["name"] = [_name(r, profile) for _, r in profile.iterrows()]
    return labels, metrics, profile


def _name(row, profile) -> str:
    rank = lambda c: (profile[c] <= row[c]).mean()  # noqa: E731  percentile among segments
    if rank("population_density") > 0.7 and rank("competitor_density") > 0.7:
        return "Dense & contested"
    if rank("population_density") > 0.7:
        return "Dense, under-served"
    if rank("commercial_density") > 0.7:
        return "Commercial core"
    if rank("population_density") < 0.3 and rank("commercial_density") < 0.3:
        return "Low activity"
    return "Mixed / emerging"


def choose_k(grid: pd.DataFrame, k_range=range(2, 8), seed: int = 42) -> tuple[int, dict]:
    """Pick k by best silhouette; returns (k, {k: silhouette})."""
    scores = {}
    for k in k_range:
        try:
            _, m, _ = segment_cells(grid, k=k, seed=seed)
            scores[k] = m["silhouette"]
        except ValueError:
            break
    best = max(scores, key=scores.get)
    return best, scores


def cluster_stability(grid: pd.DataFrame, k: int = 4, seeds=(1, 2, 3, 4, 5)) -> float:
    """Mean adjusted-Rand agreement between runs with different seeds (1 = stable)."""
    from sklearn.metrics import adjusted_rand_score
    runs = [segment_cells(grid, k=k, seed=s)[0].to_numpy() for s in seeds]
    pairs = [adjusted_rand_score(runs[i], runs[j]) for i in range(len(runs)) for j in range(i + 1, len(runs))]
    return float(np.mean(pairs))
