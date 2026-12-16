"""Satellite dataset layout, tiling and YOLO data.yaml generation."""
from __future__ import annotations

from pathlib import Path

import numpy as np

DEFAULT_CLASSES = ["building", "commercial_structure", "parking", "industrial_structure"]


def init_dataset(root: str | Path, classes: list[str] | None = None) -> Path:
    """Create satellite_dataset/{images,labels}/{train,validation,test} + data.yaml."""
    root = Path(root)
    for kind in ("images", "labels"):
        for split in ("train", "validation", "test"):
            (root / kind / split).mkdir(parents=True, exist_ok=True)
    classes = classes or DEFAULT_CLASSES
    yaml = (
        f"path: {root.resolve().as_posix()}\n"
        "train: images/train\nval: images/validation\ntest: images/test\n"
        f"nc: {len(classes)}\nnames: {classes}\n"
    )
    (root / "data.yaml").write_text(yaml, encoding="utf-8")
    return root / "data.yaml"


def tile_array(img: np.ndarray, tile: int = 640, overlap: int = 64) -> list[tuple[int, int, np.ndarray]]:
    """Split an HxWxC array into overlapping tiles -> (y, x, tile_array)."""
    h, w = img.shape[:2]
    step = tile - overlap
    out = []
    for y in range(0, max(h - overlap, 1), step):
        for x in range(0, max(w - overlap, 1), step):
            out.append((y, x, img[y:y + tile, x:x + tile]))
    return out


def normalise(img: np.ndarray) -> np.ndarray:
    """Scale uint8/uint16 imagery to float32 [0, 1]."""
    arr = img.astype("float32")
    top = 65535.0 if img.dtype == np.uint16 else 255.0
    return np.clip(arr / top, 0.0, 1.0)


def split_indices(n: int, val: float = 0.15, test: float = 0.15, seed: int = 42):
    rng = np.random.default_rng(seed)
    idx = rng.permutation(n)
    n_test, n_val = int(n * test), int(n * val)
    return idx[n_test + n_val:], idx[n_test:n_test + n_val], idx[:n_test]
