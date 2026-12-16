from __future__ import annotations

import base64
import binascii

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from models.computer_vision import inference, segmentation
from models.computer_vision.change_detection import detect_changes

router = APIRouter()
MAX_B64 = 14_000_000  # ~10 MB decoded


def _decode(b64: str):
    if len(b64) > MAX_B64:
        raise HTTPException(413, "image too large (max ~10 MB)")
    try:
        raw = base64.b64decode(b64, validate=True)
        return inference.decode_image(raw)
    except (binascii.Error, ValueError) as exc:
        raise HTTPException(422, f"invalid image: {exc}") from exc
    except inference.VisionUnavailable as exc:
        raise HTTPException(503, str(exc)) from exc
    except Exception as exc:  # PIL decode errors
        raise HTTPException(422, f"could not decode image: {exc}") from exc


class DetectRequest(BaseModel):
    image_b64: str
    conf: float = Field(0.25, ge=0, le=1)
    bounds: tuple[float, float, float, float] | None = Field(None, description="south, west, north, east")


class ChangeRequest(BaseModel):
    before_b64: str
    after_b64: str
    threshold: float = Field(0.2, gt=0, lt=1)


@router.post("/detect")
def detect(req: DetectRequest):
    img = _decode(req.image_b64)
    try:
        dets = inference.detect(img, req.conf, req.bounds)
    except inference.VisionUnavailable as exc:
        raise HTTPException(503, str(exc)) from exc
    return {"count": len(dets), "detections": dets}


class SegmentRequest(BaseModel):
    image_b64: str


@router.post("/segment")
def segment_image(req: SegmentRequest):
    """Land-use shares from a fine-tuned SegFormer; 503 until a checkpoint exists."""
    img = _decode(req.image_b64)
    try:
        return segmentation.segment(img)
    except inference.VisionUnavailable as exc:
        raise HTTPException(503, str(exc)) from exc


@router.post("/change")
def change(req: ChangeRequest):
    a, b = _decode(req.before_b64), _decode(req.after_b64)
    return detect_changes(a, b, req.threshold)
