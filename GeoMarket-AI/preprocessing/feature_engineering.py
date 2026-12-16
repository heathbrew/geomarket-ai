"""Build Dataset C (geospatial marketing dataset) on a 500 m grid."""
from __future__ import annotations

import numpy as np
import pandas as pd

from core.config import BHUBANESWAR, CELL_SIZE_M, COMPETITOR_CATEGORIES, FOOD_CATEGORIES, QSR_BRANDS, Bbox
from core.geo import assign_grid, make_grid

FEATURE_COLUMNS = [
    "population_density", "competitor_density", "commercial_density", "road_density",
    "residential_density", "education_count", "customer_sentiment", "infrastructure_growth",
]


def is_competitor(pois: pd.DataFrame) -> pd.Series:
    name = pois["name"].fillna("").str.lower()
    brand = pois["brand"].fillna("").str.lower()
    return pois["category"].isin(COMPETITOR_CATEGORIES) | name.isin(QSR_BRANDS) | brand.isin(QSR_BRANDS)


def _count(df: pd.DataFrame, mask, grid_ids: pd.Index) -> pd.Series:
    sub = df[mask]
    return sub.groupby("grid_id").size().reindex(grid_ids, fill_value=0)


def build_grid_features(
    pois: pd.DataFrame,
    roads: pd.DataFrame,
    population: pd.DataFrame,
    business_sentiment: pd.DataFrame | None = None,
    growth: pd.DataFrame | None = None,
    bbox: Bbox = BHUBANESWAR,
    cell_m: float = CELL_SIZE_M,
    landcover: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """Return one row per grid cell with the schema of Dataset C.

    `business_sentiment`: columns business_id, sentiment (score in [-1, 1]).
    `customer_sentiment` is the mean competitor-review sentiment mapped to [0, 1];
    cells without reviews get the city mean (a neutral fill, flagged in
    `sentiment_observed`).
    """
    grid = make_grid(bbox, cell_m)
    gids = pd.Index(grid["grid_id"])
    area = grid.set_index("grid_id")["area_km2"]

    p = assign_grid(pois, bbox, cell_m).dropna(subset=["grid_id"])
    comp_mask = is_competitor(p)
    feats = pd.DataFrame(index=gids)
    feats["restaurant_count"] = _count(p, p.category.isin(FOOD_CATEGORIES), gids)
    feats["competitor_count"] = _count(p, comp_mask, gids)
    feats["commercial_count"] = _count(p, p.category.isin(["commercial", "shopping_centre"]), gids)
    feats["residential_count"] = _count(p, p.category == "residential", gids)
    feats["education_count"] = _count(p, p.category.isin(["college", "university"]), gids)
    feats["hospital_count"] = _count(p, p.category == "hospital", gids)

    feats["competitor_density"] = feats.competitor_count / area
    feats["commercial_density"] = feats.commercial_count / area
    feats["residential_density"] = feats.residential_count / area

    if len(roads):
        r = assign_grid(roads, bbox, cell_m).dropna(subset=["grid_id"])
        km = r.groupby("grid_id")["length_m"].sum().reindex(gids, fill_value=0) / 1000.0
    else:
        km = pd.Series(0.0, index=gids)
    feats["road_density"] = km / area  # km of road per km2

    pop = population.set_index("grid_id")["population_density"].reindex(gids)
    feats["population_density"] = pop.fillna(0.0)

    # sentiment of competitors' reviews, aggregated per cell
    feats["customer_sentiment"] = np.nan
    if business_sentiment is not None and len(business_sentiment):
        b = p[["poi_id", "grid_id"]].merge(
            business_sentiment.rename(columns={"business_id": "poi_id"}), on="poi_id")
        agg = b.groupby("grid_id")["sentiment"].mean()
        feats.loc[agg.index, "customer_sentiment"] = (agg + 1) / 2
    feats["sentiment_observed"] = feats["customer_sentiment"].notna()
    fill = feats["customer_sentiment"].mean()
    feats["customer_sentiment"] = feats["customer_sentiment"].fillna(0.5 if np.isnan(fill) else fill)

    if growth is not None:
        feats["infrastructure_growth"] = growth.set_index("grid_id")["infrastructure_growth"].reindex(gids).fillna(0.0)
    else:
        feats["infrastructure_growth"] = 0.0

    if landcover is not None:  # builtup_share, green_share, crop_share, water_share from ESA WorldCover
        lc = landcover.set_index("grid_id").reindex(gids)
        for col in lc.columns:
            feats[col] = lc[col].fillna(0.0)

    out = grid.set_index("grid_id").join(feats).reset_index()
    return out
