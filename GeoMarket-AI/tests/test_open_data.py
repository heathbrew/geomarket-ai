import numpy as np
import pandas as pd
import pytest

from core.config import BHUBANESWAR
from core.geo import make_grid
from data_collection.overture_collector import load_places, map_category
from preprocessing.poi_merge import merge_pois, name_similarity

rasterio = pytest.importorskip("rasterio")


def test_overture_category_mapping():
    assert map_category("fast_food_restaurant") == "fast_food" and map_category("pizza_restaurant") == "fast_food"
    assert map_category("coffee_shop") == "cafe" and map_category("indian_restaurant") == "restaurant"
    assert map_category("restaurant") == "restaurant" and map_category("shopping_mall") == "shopping_centre"
    assert map_category("college_university") == "college" and map_category("hospital") == "hospital"
    assert map_category("bank_or_credit_union") is None and map_category(None) is None


def test_load_places_filters_and_keeps_licence(tmp_path):
    df = pd.DataFrame({
        "id": ["a", "b", "c", "d"], "name": ["Pizza Hut", "Old Place", "Low conf", "Bank"],
        "taxonomy_primary": ["pizza_restaurant", "restaurant", "restaurant", "bank_or_credit_union"],
        "confidence": [0.9, 0.8, 0.2, 0.9], "brand": ["Pizza Hut", None, None, None],
        "operating_status": [None, "closed", None, None], "latitude": 20.3, "longitude": 85.8,
        "source_dataset": ["meta", "meta", "meta", "meta"], "source_license": ["CDLA-Permissive-2.0"] * 4,
    })
    path = tmp_path / "p.parquet"
    df.to_parquet(path)
    out = load_places(path)
    assert out.poi_id.tolist() == ["ovt_a"]                       # closed, low-confidence and unused categories dropped
    assert out.source.iloc[0] == "overture:meta" and out.license.iloc[0] == "CDLA-Permissive-2.0"
    assert out.category.iloc[0] == "fast_food"


def _poi(i, name, cat, lat, lon):
    return {"poi_id": i, "name": name, "brand": "", "category": cat, "latitude": lat, "longitude": lon,
            "source": "osm", "collected_at": "x", "license": "x", "geo_accuracy_m": 15}


def test_merge_drops_duplicates_but_keeps_genuinely_new_outlets():
    osm = pd.DataFrame([_poi("o1", "KFC", "fast_food", 20.3000, 85.8000), _poi("o2", "", "restaurant", 20.3100, 85.8100)])
    ovt = pd.DataFrame([
        _poi("v1", "KFC Saheed Nagar", "fast_food", 20.30015, 85.80010),   # ~20 m away, similar name -> duplicate
        _poi("v2", "Biryani House", "restaurant", 20.30015, 85.80010),     # near KFC but different name -> new
        _poi("v3", "Anything", "cafe", 20.3100, 85.8100),                  # near an UNNAMED osm outlet -> treated as duplicate
        _poi("v4", "Far Cafe", "cafe", 20.3300, 85.8300),                  # far away -> new
        _poi("v5", "Mall", "shopping_centre", 20.3000, 85.8000),           # no osm mall at all -> new
    ])
    merged, stats = merge_pois(osm, ovt)
    assert stats["duplicates"] == 2 and stats["added"] == 3
    assert set(merged.poi_id) == {"o1", "o2", "v2", "v4", "v5"}
    assert name_similarity("Pizza Hut", "pizza hut restaurant") > 0.8
    merged0, stats0 = merge_pois(osm, ovt.head(0))
    assert stats0["added"] == 0 and len(merged0) == 2


def test_landcover_cell_shares(tmp_path):
    from rasterio.transform import from_origin
    from data_collection.landcover_collector import cell_shares
    res = 0.0001
    h = w = 2000
    arr = np.full((h, w), 10, dtype="uint8")          # tree cover
    arr[:, 1000:] = 50                                 # right half built-up
    path = tmp_path / "lc.tif"
    with rasterio.open(path, "w", driver="GTiff", height=h, width=w, count=1, dtype="uint8", crs="EPSG:4326",
                       transform=from_origin(BHUBANESWAR.west, BHUBANESWAR.north, res, res)) as dst:
        dst.write(arr, 1)
    grid = make_grid(BHUBANESWAR)
    out = cell_shares(path, grid)
    left = grid[(grid.east < BHUBANESWAR.west + 0.09)].grid_id
    right = grid[(grid.west > BHUBANESWAR.west + 0.101) & (grid.east < BHUBANESWAR.west + 0.199)].grid_id
    o = out.set_index("grid_id")
    assert o.loc[left, "builtup_share"].max() < 0.01 and o.loc[left, "green_share"].min() > 0.99
    assert o.loc[right, "builtup_share"].min() > 0.99


def test_score_uses_builtup_share_only_when_present():
    from models.prediction.scoring import WEIGHTS, score_cells
    assert sum(w for w, _ in WEIGHTS.values()) == pytest.approx(1.0)
    n = 50
    rng = np.random.default_rng(0)
    df = pd.DataFrame({k: rng.uniform(0, 10, n) for k in WEIGHTS if k != "builtup_share"})
    df["competitor_count"] = 0
    s = score_cells(df)
    assert "builtup_share" in s.attrs["inactive_features"] and (s["weight_builtup_share"] == 0).all()
    df["builtup_share"] = rng.uniform(0, 1, n)
    s2 = score_cells(df)
    assert "builtup_share" not in s2.attrs["inactive_features"] and s2["weight_builtup_share"].iloc[0] > 0
