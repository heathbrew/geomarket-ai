"""Bi-temporal change detection (classical, no GPU or training needed).

Compares two co-registered images of the same area and returns changed regions.
Useful as a first signal for new construction / land-use change; it is not a
semantic model, so changes in shadows, season or exposure produce false
positives. Inputs should be radiometrically similar and aligned.
"""
from __future__ import annotations

import numpy as np
from scipy import ndimage


def _gray(img: np.ndarray) -> np.ndarray:
    a = img.astype("float32")
    if a.ndim == 3:
        a = a[..., :3].mean(axis=2)
    top = a.max()
    return a / top if top > 1.0 else a


def detect_changes(before: np.ndarray, after: np.ndarray, threshold: float = 0.2,
                   min_area_px: int = 25, blur: float = 1.0) -> dict:
    if before.shape[:2] != after.shape[:2]:
        raise ValueError(f"image sizes differ: {before.shape[:2]} vs {after.shape[:2]}")
    a, b = _gray(before), _gray(after)
    # normalise brightness so uniform exposure shifts are not flagged
    b = b - b.mean() + a.mean()
    diff = np.abs(ndimage.gaussian_filter(a, blur) - ndimage.gaussian_filter(b, blur))
    mask = diff > threshold
    mask = ndimage.binary_opening(mask, iterations=1)
    labelled, n = ndimage.label(mask)
    regions = []
    for i, sl in enumerate(ndimage.find_objects(labelled), start=1):
        area = int((labelled[sl] == i).sum())
        if area < min_area_px:
            continue
        y, x = sl
        regions.append({"bbox": [int(x.start), int(y.start), int(x.stop), int(y.stop)], "area_px": area,
                        "mean_change": float(diff[sl][labelled[sl] == i].mean())})
    regions.sort(key=lambda r: r["area_px"], reverse=True)
    return {
        "changed_fraction": float(mask.mean()),
        "regions": regions,
        "growth_index": float(min(1.0, mask.mean() * 10)),  # crude 0-1 scaling for feature use
    }
