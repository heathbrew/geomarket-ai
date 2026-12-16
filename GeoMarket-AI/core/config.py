"""Central configuration for GeoMarket AI."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.getenv("GEOMARKET_DATA_DIR", ROOT / "data"))
RAW_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"
MODEL_DIR = Path(os.getenv("GEOMARKET_MODEL_DIR", ROOT / "artifacts"))


@dataclass(frozen=True)
class Bbox:
    south: float
    west: float
    north: float
    east: float

    @property
    def centre(self) -> tuple[float, float]:
        return (self.south + self.north) / 2, (self.west + self.east) / 2

    def as_overpass(self) -> str:
        return f"{self.south},{self.west},{self.north},{self.east}"


# Approximate bounding box of the Bhubaneswar urban area (pilot market).
BHUBANESWAR = Bbox(south=20.20, west=85.73, north=20.38, east=85.91)

CELL_SIZE_M = 500
EARTH_RADIUS_M = 6_371_008.8

# Business categories used across the platform.
FOOD_CATEGORIES = {"restaurant", "cafe", "fast_food"}
COMPETITOR_CATEGORIES = {"fast_food"}  # QSR competitors; brand matches are added too
QSR_BRANDS = {
    "mcdonald's", "mcdonalds", "kfc", "domino's", "dominos", "pizza hut",
    "burger king", "subway", "wendy's", "haldiram's", "haldirams",
    "pizza corner", "chicking", "biryani by kilo", "faasos", "taco bell",
}
ALL_CATEGORIES = [
    "restaurant", "cafe", "fast_food", "shopping_centre", "university",
    "college", "hospital", "commercial", "residential",
]

OVERPASS_URL = os.getenv("OVERPASS_URL", "https://overpass-api.de/api/interpreter")
USER_AGENT = "geomarket-ai/0.1 (research prototype)"

# Optional heavy-model switches.
USE_TRANSFORMERS = os.getenv("GEOMARKET_USE_TRANSFORMERS", "0") == "1"
YOLO_WEIGHTS = os.getenv("GEOMARKET_YOLO_WEIGHTS", str(MODEL_DIR / "yolo_infra.pt"))
XGB_MODEL_PATH = Path(os.getenv("GEOMARKET_XGB_MODEL", MODEL_DIR / "location_xgb.json"))

# Dataset to boot the API with when nothing has been collected yet.
BOOT_SOURCE = os.getenv("GEOMARKET_BOOT_SOURCE", "processed")  # processed (real data, default) | synthetic (demo only, explicit)
