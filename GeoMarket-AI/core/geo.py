"""Small, dependency-light geospatial helpers (numpy/pandas only)."""
from __future__ import annotations

import numpy as np
import pandas as pd

from core.config import CELL_SIZE_M, EARTH_RADIUS_M, Bbox

M_PER_DEG_LAT = 111_320.0


def haversine_m(lat1, lon1, lat2, lon2):
    """Great-circle distance in metres (vectorised)."""
    lat1, lon1, lat2, lon2 = map(np.radians, (lat1, lon1, lat2, lon2))
    a = (
        np.sin((lat2 - lat1) / 2) ** 2
        + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2
    )
    return 2 * EARTH_RADIUS_M * np.arcsin(np.sqrt(a))


def valid_coords(lat, lon):
    lat = pd.to_numeric(lat, errors="coerce")
    lon = pd.to_numeric(lon, errors="coerce")
    return lat.between(-90, 90) & lon.between(-180, 180) & lat.notna() & lon.notna()


def _steps(bbox: Bbox, cell_m: float) -> tuple[float, float]:
    dlat = cell_m / M_PER_DEG_LAT
    dlon = cell_m / (M_PER_DEG_LAT * np.cos(np.radians(bbox.centre[0])))
    return dlat, dlon


def grid_shape(bbox: Bbox, cell_m: float = CELL_SIZE_M) -> tuple[int, int]:
    dlat, dlon = _steps(bbox, cell_m)
    return int(np.ceil((bbox.north - bbox.south) / dlat)), int(np.ceil((bbox.east - bbox.west) / dlon))


def make_grid(bbox: Bbox, cell_m: float = CELL_SIZE_M) -> pd.DataFrame:
    """Regular lat/lon grid of ~cell_m x cell_m cells covering bbox."""
    dlat, dlon = _steps(bbox, cell_m)
    n_rows, n_cols = grid_shape(bbox, cell_m)
    rows, cols = np.meshgrid(np.arange(n_rows), np.arange(n_cols), indexing="ij")
    rows, cols = rows.ravel(), cols.ravel()
    south = bbox.south + rows * dlat
    west = bbox.west + cols * dlon
    return pd.DataFrame(
        {
            "grid_id": [grid_id(r, c) for r, c in zip(rows, cols)],
            "row": rows,
            "col": cols,
            "south": south,
            "west": west,
            "north": south + dlat,
            "east": west + dlon,
            "latitude": south + dlat / 2,
            "longitude": west + dlon / 2,
            "area_km2": (cell_m / 1000.0) ** 2,
        }
    )


def grid_id(row: int, col: int) -> str:
    return f"g{int(row):03d}_{int(col):03d}"


def assign_grid(df: pd.DataFrame, bbox: Bbox, cell_m: float = CELL_SIZE_M,
                lat_col: str = "latitude", lon_col: str = "longitude") -> pd.DataFrame:
    """Add row/col/grid_id for each point; points outside bbox get grid_id NaN."""
    dlat, dlon = _steps(bbox, cell_m)
    n_rows, n_cols = grid_shape(bbox, cell_m)
    out = df.copy()
    row = np.floor((out[lat_col] - bbox.south) / dlat)
    col = np.floor((out[lon_col] - bbox.west) / dlon)
    inside = (row >= 0) & (row < n_rows) & (col >= 0) & (col < n_cols)
    out["grid_id"] = [
        grid_id(r, c) if ok else np.nan for r, c, ok in zip(row.fillna(-1), col.fillna(-1), inside)
    ]
    return out


def cell_for_point(lat: float, lon: float, bbox: Bbox, cell_m: float = CELL_SIZE_M) -> str | None:
    tmp = assign_grid(pd.DataFrame({"latitude": [lat], "longitude": [lon]}), bbox, cell_m)
    gid = tmp["grid_id"].iloc[0]
    return None if pd.isna(gid) else gid


def cell_polygon(row) -> dict:
    """GeoJSON polygon geometry for a grid row or namedtuple (needs south/west/north/east)."""
    get = (lambda k: row[k]) if hasattr(row, "keys") else (lambda k: getattr(row, k))
    s, w, n, e = get("south"), get("west"), get("north"), get("east")
    return {"type": "Polygon", "coordinates": [[[w, s], [e, s], [e, n], [w, n], [w, s]]]}
