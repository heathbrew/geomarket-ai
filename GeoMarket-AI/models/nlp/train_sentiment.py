"""Fine-tune DistilBERT for review sentiment.

Usage (needs requirements-ml.txt and a labelled CSV with review_text,sentiment_label):
    python -m models.nlp.train_sentiment --csv data/processed/reviews_labelled.csv --out artifacts/sentiment
Labels: negative / neutral / positive. Training is meant to run off the
production inference host.
"""
from __future__ import annotations

import argparse

import pandas as pd
from sklearn.model_selection import train_test_split

from models.evaluation import classification_report

LABELS = ["negative", "neutral", "positive"]


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", required=True)
    ap.add_argument("--out", default="artifacts/sentiment")
    ap.add_argument("--epochs", type=int, default=3)
    ap.add_argument("--base", default="distilbert-base-uncased")
    args = ap.parse_args(argv)

    try:
        import numpy as np
        import torch
        from transformers import (AutoModelForSequenceClassification, AutoTokenizer, Trainer, TrainingArguments)
    except ImportError as exc:
        raise SystemExit(f"Install requirements-ml.txt first ({exc})")

    df = pd.read_csv(args.csv).dropna(subset=["review_text", "sentiment_label"])
    df = df[df.sentiment_label.isin(LABELS)]
    l2i = {l: i for i, l in enumerate(LABELS)}
    train, test = train_test_split(df, test_size=0.2, stratify=df.sentiment_label, random_state=42)
    train, val = train_test_split(train, test_size=0.125, stratify=train.sentiment_label, random_state=42)

    tok = AutoTokenizer.from_pretrained(args.base)
    model = AutoModelForSequenceClassification.from_pretrained(
        args.base, num_labels=len(LABELS), id2label=dict(enumerate(LABELS)), label2id=l2i)

    class DS(torch.utils.data.Dataset):
        def __init__(self, d):
            self.enc = tok(d.review_text.tolist(), truncation=True, padding=True, max_length=128)
            self.y = d.sentiment_label.map(l2i).tolist()

        def __len__(self):
            return len(self.y)

        def __getitem__(self, i):
            item = {k: torch.tensor(v[i]) for k, v in self.enc.items()}
            item["labels"] = torch.tensor(self.y[i])
            return item

    targs = TrainingArguments(output_dir=args.out, num_train_epochs=args.epochs, per_device_train_batch_size=16,
                              eval_strategy="epoch", save_strategy="no", report_to=[])
    trainer = Trainer(model=model, args=targs, train_dataset=DS(train), eval_dataset=DS(val))
    trainer.train()
    preds = trainer.predict(DS(test)).predictions.argmax(-1)
    report = classification_report(test.sentiment_label.map(l2i), preds, labels=list(range(len(LABELS))))
    print({k: v for k, v in report.items() if k != "confusion_matrix"})
    print("confusion matrix:", report["confusion_matrix"])
    trainer.save_model(args.out)
    tok.save_pretrained(args.out)


if __name__ == "__main__":
    main()
