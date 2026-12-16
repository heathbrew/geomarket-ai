"""Semantic search over reviews with Qdrant.

Embeddings are TF-IDF + truncated SVD (latent semantic analysis), fitted on the
loaded reviews, so the index works offline with no model download. Pass
`url` (for example http://localhost:6333) to use a Qdrant server; the default
is Qdrant's in-process store. Swap `_embed` for a sentence-transformer when
transformers is installed to get stronger semantic matching.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import normalize

COLLECTION = "geomarket_reviews"


class ReviewIndex:
    def __init__(self, dim: int = 64, url: str | None = None, collection: str = COLLECTION):
        try:
            from qdrant_client import QdrantClient
        except ImportError as exc:
            raise RuntimeError("Install qdrant-client to use review search") from exc
        self.client = QdrantClient(url=url) if url else QdrantClient(":memory:")
        self.collection = collection
        self.dim = dim
        self._tfidf = None
        self._svd = None
        self.size = 0

    def _embed(self, texts: list[str]) -> np.ndarray:
        X = self._svd.transform(self._tfidf.transform(texts))
        return normalize(X)

    def fit(self, reviews: pd.DataFrame) -> "ReviewIndex":
        from qdrant_client.models import Distance, PointStruct, VectorParams
        if len(reviews) < 3:
            raise ValueError("need at least 3 reviews to build a search index")
        texts = reviews["review_text"].astype(str).tolist()
        self._tfidf = TfidfVectorizer(stop_words="english", ngram_range=(1, 2), min_df=1, sublinear_tf=True)
        X = self._tfidf.fit_transform(texts)
        dim = max(2, min(self.dim, X.shape[1] - 1, X.shape[0] - 1))
        self._svd = TruncatedSVD(n_components=dim, random_state=42).fit(X)
        vectors = self._embed(texts)
        if self.client.collection_exists(self.collection):
            self.client.delete_collection(self.collection)
        self.client.create_collection(self.collection,
                                      vectors_config=VectorParams(size=vectors.shape[1], distance=Distance.COSINE))
        payload_cols = [c for c in ("review_id", "business_id", "business_name", "latitude", "longitude",
                                    "sentiment_label", "topic_label") if c in reviews.columns]
        points = []
        for i, (_, row) in enumerate(reviews.reset_index(drop=True).iterrows()):
            payload = {c: (None if pd.isna(row[c]) else row[c]) for c in payload_cols}
            payload["review_text"] = texts[i]
            points.append(PointStruct(id=i, vector=vectors[i].tolist(), payload=payload))
        for start in range(0, len(points), 256):
            self.client.upsert(self.collection, points=points[start:start + 256])
        self.size = len(points)
        return self

    def search(self, query: str, k: int = 5) -> list[dict]:
        if self._svd is None:
            raise RuntimeError("index is empty; call fit() first")
        vec = self._embed([query])[0].tolist()
        res = self.client.query_points(self.collection, query=vec, limit=k, with_payload=True).points
        return [{"score": round(float(p.score), 4), **p.payload} for p in res]
