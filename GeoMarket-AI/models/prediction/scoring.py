"""Transparent weighted location-attractiveness model (prototype).

This is a *hand-specified* index, NOT a trained predictor: it encodes the
assumption that demand signals raise attractiveness and competition lowers it.
Weights are explicit so every score can be explained. A supervised model
(train_xgboost.py) should replace it only once validated outlet-performance
data exists.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

# feature -> (weight, direction). direction -1 means "lower is better".
WEIGHTS: dict[str, tuple[float, int]] = {
    "population_density": (0.20, +1),
    "commercial_density": (0.13, +1),
    "residential_density": (0.10, +1),
    "education_count": (0.10, +1),
    "road_density": (0.10, +1),
    "builtup_share": (0.08, +1),          # ESA WorldCover built-up land share (optional feature)
    "infrastructure_growth": (0.08, +1),
    "competitor_density": (0.15, -1),
    "customer_sentiment": (0.06, -1),  # unhappy customers of competitors = opening
}
assert abs(sum(w for w, _ in WEIGHTS.values()) - 1.0) < 1e-9

HIGH, MODERATE = 60.0, 40.0
DEMAND_FEATURES = ["population_density", "commercial_density", "residential_density",
                   "education_count", "road_density"]

LABELS = {
    "population_density": "population density",
    "commercial_density": "commercial activity",
    "residential_density": "residential density",
    "education_count": "nearby colleges/universities",
    "road_density": "road connectivity",
    "builtup_share": "built-up land share",
    "infrastructure_growth": "infrastructure growth",
    "competitor_density": "competitor density",
    "customer_sentiment": "competitor customer sentiment",
}


def _robust_minmax(s: pd.Series, lo_q=0.05, hi_q=0.95) -> pd.Series:
    lo, hi = s.quantile(lo_q), s.quantile(hi_q)
    if hi - lo < 1e-12:
        hi = s.max()
        lo = s.min()
    if hi - lo < 1e-12:
        return pd.Series(0.0, index=s.index)
    return ((s - lo) / (hi - lo)).clip(0, 1)


def _neighbour_sum(df: pd.DataFrame, col: str) -> pd.Series:
    """Sum of `col` over each cell's 3x3 neighbourhood (about 1.5 km at 500 m cells)."""
    from scipy.ndimage import uniform_filter
    rows, cols = df["row"].astype(int).to_numpy(), df["col"].astype(int).to_numpy()
    grid = np.zeros((rows.max() + 1, cols.max() + 1))
    grid[rows, cols] = df[col].to_numpy()
    summed = uniform_filter(grid, size=3, mode="constant") * 9
    return pd.Series(np.rint(summed[rows, cols]), index=df.index)


def score_cells(grid: pd.DataFrame, weights=WEIGHTS) -> pd.DataFrame:
    """Add location_attractiveness (0-100), tier, underserved flag and per-feature contributions.

    A feature with no variation across the study area (for example sentiment when no reviews
    are loaded, or growth before change detection has run) cannot rank cells, so it is
    switched off and the remaining weights are rescaled to sum to one. Switched-off features
    are listed in `inactive_features` and carry a zero weight column.
    """
    out = grid.copy()
    active = {f: wd for f, wd in weights.items() if f in out.columns and out[f].astype(float).nunique() > 1}
    total_w = sum(w for w, _ in active.values()) or 1.0
    contrib = {}
    for feat, (w, direction) in weights.items():
        eff = w / total_w if feat in active else 0.0
        norm = _robust_minmax(out[feat].astype(float)) if feat in active else pd.Series(0.0, index=out.index)
        if direction < 0 and feat in active:
            norm = 1 - norm
        out[f"norm_{feat}"] = norm
        out[f"weight_{feat}"] = eff
        contrib[feat] = eff * norm
    total = sum(contrib.values())
    out["location_attractiveness"] = (100 * total).round(2)
    for feat, c in contrib.items():
        out[f"contrib_{feat}"] = (100 * c).round(2)
    out.attrs["inactive_features"] = [f for f in weights if f not in active]

    has_signal = out[DEMAND_FEATURES].sum(axis=1) > 0
    out["tier"] = np.where(
        ~has_signal, "insufficient_data",
        np.where(out.location_attractiveness >= HIGH, "high",
                 np.where(out.location_attractiveness >= MODERATE, "moderate", "low")),
    )
    out.loc[~has_signal, "location_attractiveness"] = 0.0

    demand_feats = [f for f in DEMAND_FEATURES if f in active] or DEMAND_FEATURES
    demand = sum(out[f"norm_{f}"] for f in demand_feats) / len(demand_feats)
    out["demand_index"] = demand.round(3)
    high_demand = has_signal & (demand >= demand[has_signal].quantile(0.9))
    if {"row", "col", "competitor_count"} <= set(out.columns):
        # demand is proven when outlets exist close by, yet nobody serves this cell
        out["competitors_nearby"] = _neighbour_sum(out, "competitor_count")
        out["underserved"] = high_demand & (out.competitor_count == 0) & (out.competitors_nearby >= 1)
    else:
        out["underserved"] = high_demand & (out.get("competitor_count", 0) <= 1)
    return out


def explain_cell(row: pd.Series, top: int = 3) -> dict:
    """Ranked evidence for one scored cell."""
    items = []
    for feat, (w, direction) in WEIGHTS.items():
        eff = float(row.get(f"weight_{feat}", w))
        if eff <= 0:  # switched off: no variation to rank on
            continue
        items.append({
            "feature": feat, "label": LABELS[feat], "raw_value": float(row[feat]),
            "normalised": float(row[f"norm_{feat}"]), "weight": round(eff, 4),
            "direction": "higher is better" if direction > 0 else "lower is better",
            "contribution_points": float(row[f"contrib_{feat}"]),
        })
    items.sort(key=lambda d: d["contribution_points"], reverse=True)
    # weaknesses: features delivering under 70% of their possible points, worst first
    weakest = sorted((d for d in items if d["contribution_points"] / (100 * d["weight"]) < 0.7),
                     key=lambda d: d["contribution_points"] / d["weight"])[:top]
    return {"drivers": items[:top], "weaknesses": weakest, "all": items}
