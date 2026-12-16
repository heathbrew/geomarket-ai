"""Object detection inference (Ultralytics YOLO). Optional dependency + weights."""
from __future__ import annotations

import io
from pathlib import Path

import numpy as np

from core.config import YOLO_WEIGHTS


class VisionUnavailable(RuntimeError):
    """Raised when YOLO dependencies or trained weights are missing."""


def decode_image(data: bytes) -> np.ndarray:
    try:
        from PIL import Image
    except ImportError as exc:
        raise VisionUnavailable("Pillow is required to decode images (pip install pillow)") from exc
    return np.asarray(Image.open(io.BytesIO(data)).convert("RGB"))


_model = None


def _load(weights: str = YOLO_WEIGHTS):
    global _model
    if _model is None:
        try:
            from ultralytics import YOLO
        except ImportError as exc:
            raise VisionUnavailable("ultralytics is not installed (see requirements-ml.txt)") from exc
        if not Path(weights).exists():
            raise VisionUnavailable(
                f"No trained weights at {weights}. Train with models.computer_vision.train_yolo first.")
        _model = YOLO(weights)
    return _model


def detect(image: np.ndarray, conf: float = 0.25, bounds: tuple[float, float, float, float] | None = None) -> list[dict]:
    """Return detections [{label, confidence, bbox, (lat, lon)}].

    If bounds=(south, west, north, east) is given, pixel centres are converted to coordinates.
    """
    model = _load()
    res = model.predict(image, conf=conf, verbose=False)[0]
    h, w = image.shape[:2]
    out = []
    for box, c, k in zip(res.boxes.xyxy.tolist(), res.boxes.conf.tolist(), res.boxes.cls.tolist()):
        d = {"label": res.names[int(k)], "confidence": round(float(c), 4), "bbox": [round(v, 1) for v in box]}
        if bounds:
            s, we, n, e = bounds
            cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
            d["latitude"] = n - (cy / h) * (n - s)
            d["longitude"] = we + (cx / w) * (e - we)
        out.append(d)
    return out
