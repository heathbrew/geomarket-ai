"""Fine-tune SegFormer on labelled aerial tiles (run off the production host; NOT run in this repo).

Folder layout (masks are single-channel PNGs whose pixel values are class ids):
    <root>/images/{train,validation}/*.png
    <root>/masks/{train,validation}/*.png      (same file names)
    python -m models.computer_vision.train_segformer --root data/annotations/landuse \\
        --classes background built road green water --out artifacts/segformer_landuse
Reports mean IoU and per-class IoU on the validation split. Check the licence of any
training imagery (for example LoveDA, OpenEarthMap, SpaceNet) before commercial use.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--classes", nargs="+", required=True)
    ap.add_argument("--base", default="nvidia/mit-b0")
    ap.add_argument("--epochs", type=int, default=20)
    ap.add_argument("--out", default="artifacts/segformer_landuse")
    args = ap.parse_args(argv)
    try:
        import numpy as np
        import torch
        from PIL import Image
        from transformers import (SegformerForSemanticSegmentation, SegformerImageProcessor, Trainer,
                                  TrainingArguments)
    except ImportError as exc:
        raise SystemExit(f"Install requirements-ml.txt first ({exc})")

    root = Path(args.root)
    processor = SegformerImageProcessor(do_reduce_labels=False)
    id2label = dict(enumerate(args.classes))

    class Tiles(torch.utils.data.Dataset):
        def __init__(self, split):
            self.files = sorted((root / "images" / split).glob("*.png"))
            self.split = split

        def __len__(self):
            return len(self.files)

        def __getitem__(self, i):
            f = self.files[i]
            img = Image.open(f).convert("RGB")
            mask = Image.open(root / "masks" / self.split / f.name)
            enc = processor(img, mask, return_tensors="pt")
            return {k: v.squeeze(0) for k, v in enc.items()}

    train, val = Tiles("train"), Tiles("validation")
    if not len(train) or not len(val):
        raise SystemExit("Need images and masks in both train/ and validation/")
    model = SegformerForSemanticSegmentation.from_pretrained(
        args.base, num_labels=len(args.classes), id2label=id2label, label2id={v: k for k, v in id2label.items()})

    def miou(pred_logits, labels):
        logits = torch.from_numpy(pred_logits)
        up = torch.nn.functional.interpolate(logits, size=labels.shape[-2:], mode="bilinear", align_corners=False)
        pred = up.argmax(1).numpy()
        ious = []
        for c in range(len(args.classes)):
            inter = ((pred == c) & (labels == c)).sum()
            union = ((pred == c) | (labels == c)).sum()
            ious.append(float(inter / union) if union else float("nan"))
        return ious

    def metrics(eval_pred):
        ious = miou(eval_pred.predictions, eval_pred.label_ids)
        return {"mean_iou": float(np.nanmean(ious)), **{f"iou_{n}": v for n, v in zip(args.classes, ious)}}

    targs = TrainingArguments(output_dir=args.out, num_train_epochs=args.epochs, per_device_train_batch_size=4,
                              eval_strategy="epoch", save_strategy="no", remove_unused_columns=False, report_to=[])
    trainer = Trainer(model=model, args=targs, train_dataset=train, eval_dataset=val, compute_metrics=metrics)
    trainer.train()
    result = trainer.evaluate()
    trainer.save_model(args.out)
    processor.save_pretrained(args.out)
    from core.tracking import log_run
    log_run("segformer-landuse", params={"base": args.base, "classes": args.classes, "epochs": args.epochs},
            metrics=result)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
