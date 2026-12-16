import numpy as np
import pandas as pd
import pytest

from core.config import BHUBANESWAR
from core.geo import assign_grid, cell_for_point, grid_shape, haversine_m, make_grid
from data_collection import synthetic
from data_collection.osm_collector import build_poi_query, parse_pois, parse_roads
from data_collection.satellite_collector import deg2tile, plan_tiles, tile_bounds
from preprocessing.geo_preprocessing import clean_pois, validate_pois


def test_haversine_known_distance():
    # 0.01 deg of latitude is ~1.11 km
    assert haversine_m(20.0, 85.0, 20.01, 85.0) == pytest.approx(1111.9, rel=0.01)


def test_grid_cells_are_about_500m():
    g = make_grid(BHUBANESWAR)
    c = g.iloc[0]
    h = haversine_m(c.south, c.west, c.north, c.west)
    w = haversine_m(c.south, c.west, c.south, c.east)
    assert h == pytest.approx(500, rel=0.02) and w == pytest.approx(500, rel=0.02)
    assert g.grid_id.is_unique
    assert len(g) == np.prod(grid_shape(BHUBANESWAR))


def test_assign_grid_roundtrip_and_outside():
    g = make_grid(BHUBANESWAR)
    pts = g[["latitude", "longitude", "grid_id"]].sample(20, random_state=1)
    out = assign_grid(pts.drop(columns="grid_id"), BHUBANESWAR)
    assert (out.grid_id.values == pts.grid_id.values).all()
    assert cell_for_point(10.0, 10.0, BHUBANESWAR) is None


def test_synthetic_data_is_labelled_and_valid():
    pois = synthetic.make_pois()
    assert (pois.source == "synthetic").all() and (pois.license != "").all()
    rep = validate_pois(pois)
    assert rep["missing_coordinates"] == 0 and rep["outside_bbox"] == 0 and rep["duplicate_ids"] == 0
    assert len(pois) > 300


def test_clean_pois_drops_bad_rows():
    pois = synthetic.make_pois().head(10)
    bad = pd.concat([pois, pois.iloc[[0]].assign(poi_id="dup_id"),
                     pois.iloc[[1]].assign(poi_id="x", latitude=np.nan),
                     pois.iloc[[2]].assign(poi_id="y", latitude=50.0)])
    cleaned = clean_pois(bad)
    assert len(cleaned) == 10  # dup location, NaN and out-of-area rows removed


def test_osm_parsing():
    payload = {"elements": [
        {"type": "node", "id": 1, "lat": 20.3, "lon": 85.8, "tags": {"amenity": "fast_food", "name": "KFC"}},
        {"type": "way", "id": 2, "center": {"lat": 20.31, "lon": 85.81}, "tags": {"building": "apartments"}},
        {"type": "node", "id": 3, "lat": 20.3, "lon": 85.8, "tags": {"amenity": "bench"}},
        {"type": "node", "id": 4, "tags": {"amenity": "cafe"}},
    ]}
    df = parse_pois(payload)
    assert sorted(df.category) == ["fast_food", "residential"]
    assert (df.license.str.contains("ODbL")).all()
    assert "amenity" in build_poi_query(BHUBANESWAR)
    roads = parse_roads({"elements": [{"id": 9, "tags": {"highway": "primary"},
                                       "geometry": [{"lat": 20.3, "lon": 85.8}, {"lat": 20.301, "lon": 85.8}]}]})
    assert roads.length_m.iloc[0] == pytest.approx(111.3, rel=0.02)


def test_tile_math():
    x, y = deg2tile(20.2961, 85.8245, 14)
    b = tile_bounds(x, y, 14)
    assert b.south <= 20.2961 <= b.north and b.west <= 85.8245 <= b.east
    assert len(plan_tiles(BHUBANESWAR, 14)) >= 1


def test_worldpop_sampling_converts_counts_to_density(tmp_path):
    rasterio = pytest.importorskip("rasterio")
    from rasterio.transform import from_origin
    from data_collection.population_collector import from_worldpop_raster
    res = 1 / 120  # ~1 km pixels
    arr = np.full((20, 20), 1000.0, dtype="float32")
    arr[0, 0] = -99999.0  # nodata
    west, north = BHUBANESWAR.west, BHUBANESWAR.north
    path = tmp_path / "pop.tif"
    with rasterio.open(path, "w", driver="GTiff", height=20, width=20, count=1, dtype="float32",
                       crs="EPSG:4326", transform=from_origin(west, north, res, res), nodata=-99999.0) as dst:
        dst.write(arr, 1)
    grid = make_grid(BHUBANESWAR).query("row > 20 and col < 3")
    pts = grid.assign(latitude=[north - 0.5 * res] + [north - 5.5 * res] * (len(grid) - 1),
                      longitude=[west + 0.5 * res] + [west + 5.5 * res] * (len(grid) - 1))
    out = from_worldpop_raster(path, pts)
    assert out.population_density.iloc[0] == 0  # nodata pixel -> 0, never negative
    km2 = (res * 111.32) ** 2 * np.cos(np.radians(pts.latitude.iloc[1]))
    assert out.population_density.iloc[1] == pytest.approx(1000 / km2, rel=0.01)
