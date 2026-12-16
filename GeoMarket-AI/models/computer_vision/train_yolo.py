"""Train a YOLO detector on the satellite dataset (run off the production host).

    python -m models.computer_vision.train_yolo --data data/annotations/satellite_dataset/data.yaml
Reports precision, recall, mAP50 and mAP50-95 on the validation split.
"""
from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

from core.config import YOLO_WEIGHTS


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True, help="path to data.yaml")
    ap.add_argument("--base", default="yolov8n.pt")
    ap.add_argument("--epochs", type=int, default=50)
    ap.add_argument("--imgsz", type=int, default=640)
    ap.add_argument("--out", default=YOLO_WEIGHTS)
    args = ap.parse_args(argv)
    try:
        from ultralytics import YOLO
    except ImportError as exc:
        raise SystemExit(f"Install requirements-ml.txt first ({exc})")

    model = YOLO(args.base)
    result = model.train(data=args.data, epochs=args.epochs, imgsz=args.imgsz)
    metrics = model.val(data=args.data)
    summary = {
        "precision": float(metrics.box.mp), "recall": float(metrics.box.mr),
        "mAP50": float(metrics.box.map50), "mAP50-95": float(metrics.box.map),
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(Path(result.save_dir) / "weights" / "best.pt", out)
    out.with_suffix(".metrics.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
