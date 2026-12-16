"""Review sentiment + aspect classification.

Default engine is a transparent lexicon model so the platform runs with no
downloads. Set GEOMARKET_USE_TRANSFORMERS=1 (and install requirements-ml.txt)
to use a DistilBERT classifier, or point GEOMARKET_SENTIMENT_MODEL at a
checkpoint produced by train_sentiment.py.
"""
from __future__ import annotations

import os
import re

import pandas as pd

from core.config import USE_TRANSFORMERS

POS = {
    "great", "good", "excellent", "delicious", "tasty", "fresh", "friendly", "quick", "fast", "clean",
    "comfortable", "lovely", "love", "loved", "amazing", "awesome", "best", "reasonable", "cheap",
    "value", "polite", "easy", "convenient", "plenty", "nice", "perfect", "worth", "filling",
}
NEG = {
    "bad", "terrible", "awful", "poor", "slow", "rude", "dirty", "cold", "stale", "bland", "oily",
    "expensive", "overpriced", "disappointing", "disappointed", "worst", "noisy", "crowded", "unclean",
    "uncomfortable", "hard", "difficult", "nightmare", "stuck", "high", "long", "wait", "unsafe",
}
NEGATORS = {"not", "no", "never", "isn't", "wasn't", "don't", "didn't", "without", "hardly"}
# "no parking available" is a complaint although "no" negates nothing positive
NEG_PHRASES = ["no parking", "not worth", "too expensive", "too much", "hard to find", "long wait"]

ASPECTS: dict[str, list[str]] = {
    "pricing": ["price", "prices", "expensive", "cheap", "value", "overpriced", "cost", "money", "affordable"],
    "quality": ["food", "taste", "tasty", "delicious", "fresh", "stale", "bland", "burger", "pizza", "quality", "cold", "oily"],
    "service": ["service", "staff", "waiter", "rude", "polite", "friendly", "slow", "wait", "quick", "fast"],
    "parking": ["parking", "park", "valet"],
    "accessibility": ["reach", "access", "location", "traffic", "find", "connected", "road", "metro", "bus", "entrance"],
    "ambience": ["ambience", "atmosphere", "seating", "clean", "dirty", "noisy", "crowded", "comfortable", "music", "decor", "tables"],
}
_TOKEN = re.compile(r"[a-z']+")


def _tokens(text: str) -> list[str]:
    return _TOKEN.findall(text.lower())


def lexicon_score(text: str) -> float:
    """Sentiment in [-1, 1]."""
    toks = _tokens(text)
    low = " ".join(toks)
    score = 0.0
    for i, t in enumerate(toks):
        val = 1.0 if t in POS else -1.0 if t in NEG else 0.0
        if val and i > 0 and toks[i - 1] in NEGATORS:
            val = -val
        score += val
    for ph in NEG_PHRASES:
        if ph in low:
            score -= 1.0
    n = max(len(toks), 1)
    return max(-1.0, min(1.0, score / max(2.0, n**0.5)))


def classify_aspects(text: str) -> list[str]:
    toks = set(_tokens(text))
    return [a for a, kws in ASPECTS.items() if toks & set(kws)] or ["other"]


class SentimentAnalyzer:
    def __init__(self, use_transformers: bool | None = None, model_name: str | None = None):
        self.engine = "lexicon"
        self._pipe = None
        want = USE_TRANSFORMERS if use_transformers is None else use_transformers
        if want:
            try:
                from transformers import pipeline  # optional heavy dependency
                name = model_name or os.getenv(
                    "GEOMARKET_SENTIMENT_MODEL", "distilbert-base-uncased-finetuned-sst-2-english")
                self._pipe = pipeline("sentiment-analysis", model=name, truncation=True)
                self.engine = f"transformers:{name}"
            except Exception as exc:  # fall back, but say so
                print(f"[sentiment] transformers unavailable ({exc}); using lexicon engine")

    def analyse(self, texts: list[str]) -> list[dict]:
        if self._pipe is not None:
            raw = self._pipe(list(texts))
            scores = [(r["score"] if r["label"].upper().startswith("POS") else -r["score"]) for r in raw]
        else:
            scores = [lexicon_score(t) for t in texts]
        out = []
        for t, s in zip(texts, scores):
            label = "positive" if s > 0.15 else "negative" if s < -0.15 else "neutral"
            out.append({"text": t, "sentiment": round(float(s), 4), "label": label,
                        "aspects": classify_aspects(t), "engine": self.engine})
        return out


def score_reviews(reviews: pd.DataFrame, analyzer: SentimentAnalyzer | None = None) -> pd.DataFrame:
    analyzer = analyzer or SentimentAnalyzer()
    res = analyzer.analyse(reviews["review_text"].tolist())
    out = reviews.copy()
    out["sentiment"] = [r["sentiment"] for r in res]
    out["pred_label"] = [r["label"] for r in res]
    out["aspects"] = [r["aspects"] for r in res]
    return out


def complaint_summary(scored: pd.DataFrame, min_mentions: int = 1) -> pd.DataFrame:
    """Per-aspect mention counts and negative share."""
    rows = []
    for aspect in ASPECTS:
        sub = scored[scored["aspects"].map(lambda a: aspect in a)]
        if len(sub) >= min_mentions:
            rows.append({"aspect": aspect, "mentions": int(len(sub)),
                         "negative_share": float((sub.pred_label == "negative").mean()),
                         "mean_sentiment": float(sub.sentiment.mean())})
    cols = ["aspect", "mentions", "negative_share", "mean_sentiment"]
    return pd.DataFrame(rows, columns=cols).sort_values("negative_share", ascending=False).reset_index(drop=True)
