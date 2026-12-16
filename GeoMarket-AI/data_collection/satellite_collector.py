"""Satellite tile planning and download.

Tile maths is generic (slippy-map XYZ). The tile *server* is user-supplied via a
URL template because imagery licences differ per provider; check commercial
terms before using any provider (Sentinel-2 via Copernicus is open; many web
basemaps are not licensed for ML training or redistribution).
"""
from __future__ import annotations

import math
from pathlib import Path

import requests

from core.config import USER_AGENT, Bbox


def deg2tile(lat: float, lon: float, zoom: int) -> tuple[int, int]:
    n = 2**zoom
    x = int((lon + 180.0) / 360.0 * n)
    y = int((1.0 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2.0 * n)
    return x, y


def tile_bounds(x: int, y: int, zoom: int) -> Bbox:
    n = 2**zoom

    def lat(yy):
        return math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * yy / n))))

    return Bbox(south=lat(y + 1), west=x / n * 360 - 180, north=lat(y), east=(x + 1) / n * 360 - 180)


def plan_tiles(bbox: Bbox, zoom: int = 17) -> list[tuple[int, int, int]]:
    x0, y1 = deg2tile(bbox.south, bbox.west, zoom)
    x1, y0 = deg2tile(bbox.north, bbox.east, zoom)
    return [(zoom, x, y) for x in range(min(x0, x1), max(x0, x1) + 1) for y in range(min(y0, y1), max(y0, y1) + 1)]


def download_tiles(tiles, url_template: str, out_dir: str | Path, limit: int = 500) -> list[Path]:
    """Download tiles. url_template uses {z},{x},{y}. Skips existing files."""
    if "{z}" not in url_template:
        raise ValueError("url_template must contain {z}, {x} and {y}")
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    saved = []
    for z, x, y in list(tiles)[:limit]:
        dest = out / f"{z}_{x}_{y}.png"
        if not dest.exists():
            r = requests.get(url_template.format(z=z, x=x, y=y), headers={"User-Agent": USER_AGENT}, timeout=30)
            r.raise_for_status()
            dest.write_bytes(r.content)
        saved.append(dest)
    return saved
