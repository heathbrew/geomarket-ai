"""OpenStreetMap / Overpass collector.

Data is © OpenStreetMap contributors, licensed under the ODbL. Every record
keeps its source, collection date and licence.
"""
from __future__ import annotations

import time
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import requests

from core.config import BHUBANESWAR, OVERPASS_URL, USER_AGENT, Bbox
from core.geo import M_PER_DEG_LAT, valid_coords

LICENSE = "ODbL-1.0 (c) OpenStreetMap contributors"

# (osm tag filter, category)
POI_FILTERS: list[tuple[str, str]] = [
    ('"amenity"="restaurant"', "restaurant"),
    ('"amenity"="cafe"', "cafe"),
    ('"amenity"="fast_food"', "fast_food"),
    ('"shop"="mall"', "shopping_centre"),
    ('"amenity"="university"', "university"),
    ('"amenity"="college"', "college"),
    ('"amenity"="hospital"', "hospital"),
    ('"building"~"^(commercial|retail|office)$"', "commercial"),
    ('"landuse"="residential"', "residential"),
    ('"building"~"^(residential|apartments)$"', "residential"),
]
ROAD_REGEX = "^(trunk|primary|secondary|tertiary|residential)$"


def build_poi_query(bbox: Bbox, timeout: int = 120) -> str:
    box = bbox.as_overpass()
    parts = []
    for flt, _ in POI_FILTERS:
        parts.append(f"node[{flt}]({box});")
        parts.append(f"way[{flt}]({box});")
    return f"[out:json][timeout:{timeout}];({''.join(parts)});out center tags;"


def build_road_query(bbox: Bbox, timeout: int = 120) -> str:
    return (f'[out:json][timeout:{timeout}];way["highway"~"{ROAD_REGEX}"]'
            f"({bbox.as_overpass()});out geom;")


def _post(query: str, url: str = OVERPASS_URL, retries: int = 3, session=None) -> dict:
    sess = session or requests
    last: Exception | None = None
    for attempt in range(retries):
        try:
            r = sess.post(url, data={"data": query}, headers={"User-Agent": USER_AGENT}, timeout=180)
            if r.status_code in (429, 504):
                time.sleep(5 * (attempt + 1))
                continue
            r.raise_for_status()
            return r.json()
        except requests.RequestException as exc:  # network / HTTP errors
            last = exc
            time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"Overpass request failed after {retries} attempts: {last}")


def _categorise(tags: dict) -> str | None:
    a, s, b, lu = tags.get("amenity"), tags.get("shop"), tags.get("building"), tags.get("landuse")
    if a in ("restaurant", "cafe", "fast_food", "university", "college", "hospital"):
        return a
    if s == "mall":
        return "shopping_centre"
    if b in ("commercial", "retail", "office"):
        return "commercial"
    if lu == "residential" or b in ("residential", "apartments"):
        return "residential"
    return None


def parse_pois(payload: dict, collected_at: str | None = None) -> pd.DataFrame:
    collected_at = collected_at or datetime.now(timezone.utc).date().isoformat()
    rows = []
    for el in payload.get("elements", []):
        tags = el.get("tags", {})
        cat = _categorise(tags)
        lat = el.get("lat", (el.get("center") or {}).get("lat"))
        lon = el.get("lon", (el.get("center") or {}).get("lon"))
        if cat is None or lat is None or lon is None:
            continue
        rows.append({
            "poi_id": f"osm_{el['type']}_{el['id']}",
            "name": tags.get("name") or tags.get("brand") or "",
            "brand": tags.get("brand", ""),
            "category": cat,
            "latitude": lat,
            "longitude": lon,
            "source": "openstreetmap",
            "collected_at": collected_at,
            "license": LICENSE,
            "geo_accuracy_m": 15 if el["type"] == "node" else 30,
        })
    cols = ["poi_id", "name", "brand", "category", "latitude", "longitude",
            "source", "collected_at", "license", "geo_accuracy_m"]
    df = pd.DataFrame(rows, columns=cols)
    return df[valid_coords(df.latitude, df.longitude)].drop_duplicates("poi_id").reset_index(drop=True)


def parse_roads(payload: dict) -> pd.DataFrame:
    """One row per road way: midpoint + length in metres."""
    rows = []
    for el in payload.get("elements", []):
        geom = el.get("geometry")
        if not geom or len(geom) < 2:
            continue
        lats = np.array([p["lat"] for p in geom])
        lons = np.array([p["lon"] for p in geom])
        dy = np.diff(lats) * M_PER_DEG_LAT
        dx = np.diff(lons) * M_PER_DEG_LAT * np.cos(np.radians(lats[:-1]))
        # attribute each segment to its own midpoint so long ways span several cells
        for i in range(len(dx)):
            rows.append({
                "road_id": f"osm_way_{el['id']}_{i}",
                "latitude": float((lats[i] + lats[i + 1]) / 2),
                "longitude": float((lons[i] + lons[i + 1]) / 2),
                "length_m": float(np.hypot(dx[i], dy[i])),
                "highway": el.get("tags", {}).get("highway", ""),
            })
    return pd.DataFrame(rows, columns=["road_id", "latitude", "longitude", "length_m", "highway"])


def collect(bbox: Bbox = BHUBANESWAR, session=None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Fetch POIs and roads for a bounding box (network access required)."""
    pois = parse_pois(_post(build_poi_query(bbox), session=session))
    roads = parse_roads(_post(build_road_query(bbox), session=session))
    return pois, roads
