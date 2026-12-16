"""Seeded synthetic Bhubaneswar-like data for offline demos and tests.

NOTHING here is real market data. Hub coordinates are approximate and chosen
only to give plausible spatial structure. Every record carries
source="synthetic" so it can never be mistaken for collected data.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from core.config import BHUBANESWAR, Bbox
from core.geo import M_PER_DEG_LAT

# name, lat, lon, spread_m, commercial weight, residential weight, education weight
HUBS = [
    ("Saheed Nagar", 20.2960, 85.8450, 900, 1.0, 0.8, 0.3),
    ("Jaydev Vihar", 20.3010, 85.8230, 800, 1.2, 0.7, 0.2),
    ("Patia / Infocity", 20.3530, 85.8200, 1400, 0.9, 1.0, 1.0),
    ("Chandrasekhar", 20.3250, 85.8180, 1000, 0.6, 1.2, 0.7),
    ("Nayapalli", 20.2900, 85.8100, 900, 0.7, 1.1, 0.2),
    ("Old Town", 20.2370, 85.8350, 1100, 0.8, 1.3, 0.1),
    ("Khandagiri", 20.2530, 85.7770, 1000, 0.5, 0.8, 0.9),
    ("Rasulgarh", 20.3000, 85.8600, 900, 0.7, 0.9, 0.1),
]
BRANDS = ["McDonald's", "KFC", "Domino's", "Pizza Hut", "Burger King", "Subway", "Haldiram's"]
LOCAL = ["Hotel Swosti", "Dalma", "Odisha Rasoi", "Kalinga Bites", "Utkal Kitchen", "Sagar Fast Food",
         "Biju Cafe", "Lingaraj Chat", "Pakhala Ghar", "Bhoj", "Mo Dhaba", "Cafe Konark"]


def _scatter(rng, n, lat, lon, spread_m):
    dlat = rng.normal(0, spread_m, n) / M_PER_DEG_LAT
    dlon = rng.normal(0, spread_m, n) / (M_PER_DEG_LAT * np.cos(np.radians(lat)))
    return lat + dlat, lon + dlon


def make_pois(seed: int = 7, bbox: Bbox = BHUBANESWAR, scale: float = 1.0) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    rows: list[dict] = []
    stamp = "2026-01-01"

    def add(cat, name, brand, lats, lons):
        for la, lo in zip(lats, lons):
            if bbox.south <= la <= bbox.north and bbox.west <= lo <= bbox.east:
                rows.append({"name": name(), "brand": brand(), "category": cat,
                             "latitude": float(la), "longitude": float(lo)})

    for _, lat, lon, spread, com, res, edu in HUBS:
        n = lambda base: max(1, int(rng.poisson(base * scale)))  # noqa: E731
        la, lo = _scatter(rng, n(26 * com), lat, lon, spread)
        add("fast_food", lambda: rng.choice(BRANDS + LOCAL[:3]), lambda: "", la, lo)
        la, lo = _scatter(rng, n(24 * com), lat, lon, spread)
        add("restaurant", lambda: rng.choice(LOCAL), lambda: "", la, lo)
        la, lo = _scatter(rng, n(10 * com), lat, lon, spread)
        add("cafe", lambda: rng.choice(LOCAL[6:]), lambda: "", la, lo)
        la, lo = _scatter(rng, n(2 * com), lat, lon, spread)
        add("shopping_centre", lambda: "Mall", lambda: "", la, lo)
        la, lo = _scatter(rng, n(30 * com), lat, lon, spread * 0.9)
        add("commercial", lambda: "Office/Retail", lambda: "", la, lo)
        la, lo = _scatter(rng, n(60 * res), lat, lon, spread * 1.3)
        add("residential", lambda: "Apartments", lambda: "", la, lo)
        la, lo = _scatter(rng, n(4 * edu), lat, lon, spread * 1.2)
        add("college", lambda: "College", lambda: "", la, lo)
        la, lo = _scatter(rng, n(1 * edu), lat, lon, spread)
        add("university", lambda: "University", lambda: "", la, lo)
        la, lo = _scatter(rng, n(1.5), lat, lon, spread)
        add("hospital", lambda: "Hospital", lambda: "", la, lo)

    df = pd.DataFrame(rows)
    df.insert(0, "poi_id", [f"syn_{i:05d}" for i in range(len(df))])
    # QSR brands stay in `name`; mirror them into `brand` where applicable
    brand_set = {b.lower() for b in BRANDS}
    df["brand"] = [n if n.lower() in brand_set else "" for n in df["name"]]
    df["source"] = "synthetic"
    df["collected_at"] = stamp
    df["license"] = "synthetic-demo-data"
    df["geo_accuracy_m"] = 0
    return df


def make_roads(seed: int = 11, bbox: Bbox = BHUBANESWAR) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    rows = []
    i = 0
    for _, lat, lon, spread, *_ in HUBS:
        n = int(spread / 6)
        la, lo = _scatter(rng, n, lat, lon, spread * 1.2)
        for a, b in zip(la, lo):
            if bbox.south <= a <= bbox.north and bbox.west <= b <= bbox.east:
                rows.append({"road_id": f"syn_road_{i}", "latitude": float(a), "longitude": float(b),
                             "length_m": float(rng.uniform(80, 400)),
                             "highway": rng.choice(["primary", "secondary", "tertiary", "residential"])})
                i += 1
    return pd.DataFrame(rows)


def make_reviews(pois: pd.DataFrame, seed: int = 21, per_business: int = 6) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    pos = {
        "pricing": ["great value for money", "prices are very reasonable", "cheap and filling"],
        "quality": ["the food was delicious and fresh", "tasty burgers, loved the quality", "excellent taste"],
        "service": ["staff were friendly and quick", "great service and polite staff", "fast service"],
        "parking": ["plenty of parking space", "easy parking right outside"],
        "accessibility": ["easy to reach and well connected", "convenient location near the main road"],
        "ambience": ["clean and comfortable seating", "lovely ambience and atmosphere"],
    }
    neg = {
        "pricing": ["too expensive for what you get", "overpriced and not worth it", "prices are high"],
        "quality": ["the food was cold and stale", "terrible taste, disappointing quality", "bland and oily"],
        "service": ["staff were rude and slow", "very slow service, long wait", "poor service"],
        "parking": ["no parking available at all", "parking is a nightmare"],
        "accessibility": ["hard to find and difficult to reach", "stuck in traffic just getting there"],
        "ambience": ["dirty tables and noisy crowded place", "uncomfortable and unclean"],
    }
    aspects = list(pos)
    food = pois[pois.category.isin(["fast_food", "restaurant", "cafe"])]
    rows = []
    for _, b in food.iterrows():
        # each business gets a latent quality that biases its reviews
        p_pos = float(np.clip(rng.normal(0.58, 0.18), 0.1, 0.95))
        for _ in range(per_business):
            asp = rng.choice(aspects)
            positive = rng.random() < p_pos
            text = rng.choice((pos if positive else neg)[asp])
            rows.append({
                "business_id": b.poi_id, "business_name": b["name"], "business_category": b.category,
                "latitude": b.latitude, "longitude": b.longitude,
                "review_text": text.capitalize() + ".",
                "sentiment_label": "positive" if positive else "negative",
                "topic_label": asp, "source": "synthetic", "collection_date": "2026-01-01",
            })
    df = pd.DataFrame(rows)
    df.insert(0, "review_id", [f"rev_{i:06d}" for i in range(len(df))])
    return df


def make_population(grid: pd.DataFrame, seed: int = 3) -> pd.DataFrame:
    """Smooth population-density surface (people per km2) from hub proximity."""
    rng = np.random.default_rng(seed)
    dens = np.zeros(len(grid))
    for _, lat, lon, spread, _, res, _ in HUBS:
        dy = (grid.latitude.values - lat) * M_PER_DEG_LAT
        dx = (grid.longitude.values - lon) * M_PER_DEG_LAT * np.cos(np.radians(lat))
        dens += res * 14000 * np.exp(-(dx**2 + dy**2) / (2 * (spread * 1.5) ** 2))
    dens = dens * rng.uniform(0.85, 1.15, len(grid)) + 300
    return pd.DataFrame({"grid_id": grid.grid_id, "population_density": dens.round(1),
                         "source": "synthetic", "license": "synthetic-demo-data"})


def make_growth(grid: pd.DataFrame, seed: int = 5) -> pd.DataFrame:
    """Synthetic infrastructure-growth index in [0,1] (stand-in for change detection)."""
    rng = np.random.default_rng(seed)
    dy = (grid.latitude.values - 20.3530) * M_PER_DEG_LAT  # growth biased to the Patia/Infocity corridor
    dx = (grid.longitude.values - 85.8200) * M_PER_DEG_LAT
    g = np.exp(-(dx**2 + dy**2) / (2 * 2500.0**2)) * 0.8 + rng.uniform(0, 0.2, len(grid))
    return pd.DataFrame({"grid_id": grid.grid_id, "infrastructure_growth": np.clip(g, 0, 1).round(3)})
