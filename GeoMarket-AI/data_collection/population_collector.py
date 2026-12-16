"""Population density loader.

Real WorldPop rasters (https://www.worldpop.org, CC BY 4.0) are sampled onto the
grid when `rasterio` is installed. A pre-aggregated CSV with columns
`grid_id,population_density` is also accepted.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd


def from_csv(path: str | Path) -> pd.DataFrame:
    df = pd.read_csv(path)
    missing = {"grid_id", "population_density"} - set(df.columns)
    if missing:
        raise ValueError(f"population CSV missing columns: {sorted(missing)}")
    df["source"] = df.get("source", "csv")
    return df[["grid_id", "population_density", "source"]]


def from_worldpop_raster(path: str | Path, grid: pd.DataFrame) -> pd.DataFrame:
    """Population density (people/km2) at each cell centre from a WorldPop count raster.

    WorldPop 1 km pixels are larger than a 500 m cell, so cells are sampled at
    their centre and the pixel count is divided by the pixel's ground area.
    Neighbouring cells inside one pixel therefore share a value: the density
    surface is only as fine as the raster (about 1 km).
    """
    try:
        import numpy as np
        import rasterio
    except ImportError as exc:  # pragma: no cover - optional dependency
        raise RuntimeError("Install rasterio (requirements-ml.txt) to read WorldPop rasters") from exc

    with rasterio.open(path) as src:
        nodata = src.nodata
        pts = list(zip(grid.longitude.to_numpy(), grid.latitude.to_numpy()))
        vals = np.array([v[0] for v in src.sample(pts)], dtype="float64")
        res_x, res_y = src.res
    bad = ~np.isfinite(vals) | (vals < 0) | ((nodata is not None) & (vals == nodata))
    vals = np.where(bad, 0.0, vals)
    lat = grid.latitude.to_numpy()
    km_per_deg = 111.32
    pixel_km2 = (res_y * km_per_deg) * (res_x * km_per_deg * np.cos(np.radians(lat)))
    out = pd.DataFrame({"grid_id": grid.grid_id.to_numpy(), "population_density": (vals / pixel_km2).round(1)})
    out["source"] = "worldpop-2020-1km"
    return out
