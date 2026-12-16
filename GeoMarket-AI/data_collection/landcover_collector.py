"""ESA WorldCover land cover (10 m, CC BY 4.0) -> per-cell land-use shares.

Attribution: contains ESA WorldCover 2021 v200 data (© ESA WorldCover project, CC BY 4.0).
The map is annual and 10 m, so it shows built-up land and vegetation, not individual buildings.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

URL = ("https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/"
       "ESA_WorldCover_10m_2021_v200_{tile}_Map.tif")
CLASSES = {10: "tree", 20: "shrub", 30: "grass", 40: "crop", 50: "built", 60: "bare", 70: "snow",
           80: "water", 90: "wetland", 95: "mangrove", 100: "moss"}


def download_window(bbox, out: str | Path, tile: str = "N18E084") -> Path:
    """Read only the bbox window of a WorldCover tile over HTTP (partial reads)."""
    import rasterio
    from rasterio.windows import from_bounds
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with rasterio.open(URL.format(tile=tile)) as src:
        win = from_bounds(bbox.west, bbox.south, bbox.east, bbox.north, src.transform).round_offsets().round_lengths()
        arr = src.read(1, window=win)
        prof = src.profile.copy()
        for k in ("blockxsize", "blockysize"):
            prof.pop(k, None)
        prof.update(height=arr.shape[0], width=arr.shape[1], transform=src.window_transform(win),
                    compress="deflate", tiled=False)
        with rasterio.open(out, "w", **prof) as dst:
            dst.write(arr, 1)
    return out


def cell_shares(raster_path: str | Path, grid: pd.DataFrame) -> pd.DataFrame:
    """Share (0-1) of each land-cover group inside every grid cell.

    Columns: builtup_share, green_share (tree, shrub, grass), crop_share, water_share.
    Cells outside the raster get NaN so they are not mistaken for zero built-up land.
    """
    import rasterio
    with rasterio.open(raster_path) as src:
        arr = src.read(1)
        inv = ~src.transform
    h, w = arr.shape
    c0, r0 = inv * (grid["west"].to_numpy(), grid["north"].to_numpy())
    c1, r1 = inv * (grid["east"].to_numpy(), grid["south"].to_numpy())
    cols = {"builtup_share": [50], "green_share": [10, 20, 30], "crop_share": [40], "water_share": [80, 90, 95]}
    # summed-area tables make every cell an O(1) lookup
    sat = {name: np.pad(np.isin(arr, ids).astype(np.int64).cumsum(0).cumsum(1), ((1, 0), (1, 0)))
           for name, ids in cols.items()}
    ra, rb = np.clip(np.floor(r0).astype(int), 0, h), np.clip(np.ceil(r1).astype(int), 0, h)
    ca, cb = np.clip(np.floor(c0).astype(int), 0, w), np.clip(np.ceil(c1).astype(int), 0, w)
    area = (rb - ra) * (cb - ca)
    out = pd.DataFrame({"grid_id": grid["grid_id"].to_numpy()})
    for name, t in sat.items():
        total = t[rb, cb] - t[ra, cb] - t[rb, ca] + t[ra, ca]
        out[name] = np.where(area > 0, total / np.maximum(area, 1), np.nan).round(4)
    return out
