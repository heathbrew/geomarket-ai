"""Land-use segmentation with SegFormer (optional dependency + a checkpoint you supply).

No checkpoint ships with this repository. Fine-tune one on labelled aerial imagery
(models/computer_vision/train_segformer.py) and point GEOMARKET_SEGFORMER at the
folder. Any SegFormer checkpoint with named classes works: class names are grouped
into zones by keyword, so a generic scene model such as ADE20K can be loaded for
experiments, but a street-scene model is NOT suitable for satellite tiles.
"""
from __future__ import annotations

import os
from pathlib import Path

import numpy as np

from core.config import MODEL_DIR
from models.computer_vision.inference import VisionUnavailable

SEGFORMER_PATH = os.getenv("GEOMARKET_SEGFORMER", str(MODEL_DIR / "segformer_landuse"))

ZONE_KEYWORDS = {
    "built": ("building", "house", "skyscraper", "roof", "residential", "commercial", "industrial", "structure"),
    "road": ("road", "street", "sidewalk", "pavement", "highway", "path", "parking"),
    "green": ("tree", "grass", "plant", "vegetation", "forest", "park", "field", "agricultur"),
    "water": ("water", "river", "lake", "sea", "pond"),
}


def zone_of(label: str) -> str:
    low = label.lower()
    for zone, words in ZONE_KEYWORDS.items():
        if any(w in low for w in words):
            return zone
    return "other"


def summarise(class_map: np.ndarray, id2label: dict[int, str]) -> dict:
    """Area share per class and per zone from an HxW array of class ids."""
    total = class_map.size
    ids, counts = np.unique(class_map, return_counts=True)
    classes = {id2label.get(int(i), str(i)): round(float(c) / total, 4) for i, c in zip(ids, counts)}
    zones: dict[str, float] = {}
    for name, share in classes.items():
        zones[zone_of(name)] = round(zones.get(zone_of(name), 0.0) + share, 4)
    return {"classes": dict(sorted(classes.items(), key=lambda kv: -kv[1])),
            "zones": dict(sorted(zones.items(), key=lambda kv: -kv[1]))}


def postprocess(logits: np.ndarray, id2label: dict[int, str], out_hw: tuple[int, int] | None = None) -> dict:
    """logits: (num_classes, h, w). Upsamples by nearest neighbour to out_hw, argmaxes, summarises."""
    class_map = logits.argmax(axis=0)
    if out_hw and out_hw != class_map.shape:
        ys = (np.arange(out_hw[0]) * class_map.shape[0] / out_hw[0]).astype(int)
        xs = (np.arange(out_hw[1]) * class_map.shape[1] / out_hw[1]).astype(int)
        class_map = class_map[np.ix_(ys, xs)]
    return {**summarise(class_map, id2label), "height": int(class_map.shape[0]), "width": int(class_map.shape[1])}


_model = None


def _load(path: str = SEGFORMER_PATH):
    global _model
    if _model is None:
        try:
            import torch
            from transformers import SegformerForSemanticSegmentation, SegformerImageProcessor
        except ImportError as exc:
            raise VisionUnavailable("torch and transformers are required (requirements-ml.txt)") from exc
        if not Path(path).exists():
            raise VisionUnavailable(
                f"No SegFormer checkpoint at {path}. Fine-tune one with models.computer_vision.train_segformer.")
        _model = (SegformerImageProcessor.from_pretrained(path),
                  SegformerForSemanticSegmentation.from_pretrained(path).eval(), torch)
    return _model


def segment(image: np.ndarray) -> dict:
    processor, model, torch = _load()
    inputs = processor(images=image, return_tensors="pt")
    with torch.no_grad():
        logits = model(**inputs).logits[0].numpy()
    return postprocess(logits, {int(k): v for k, v in model.config.id2label.items()}, out_hw=image.shape[:2])
