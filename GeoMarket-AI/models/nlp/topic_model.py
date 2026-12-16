"""Topic discovery for complaints (BERTopic when installed, else TF-IDF + NMF)."""
from __future__ import annotations

import pandas as pd
from sklearn.decomposition import NMF
from sklearn.feature_extraction.text import TfidfVectorizer


def top_keywords(texts: list[str], n: int = 10) -> list[tuple[str, float]]:
    """TF-IDF keyword extraction over a corpus."""
    if not texts:
        return []
    vec = TfidfVectorizer(stop_words="english", ngram_range=(1, 2), min_df=1)
    X = vec.fit_transform(texts)
    scores = X.sum(axis=0).A1
    terms = vec.get_feature_names_out()
    order = scores.argsort()[::-1][:n]
    return [(terms[i], float(scores[i])) for i in order]


def discover_topics(texts: list[str], n_topics: int = 6, n_words: int = 6, use_bertopic: bool = False) -> pd.DataFrame:
    """Return DataFrame(topic, keywords, size)."""
    if use_bertopic:
        try:
            from bertopic import BERTopic  # optional
            model = BERTopic(nr_topics=n_topics, verbose=False)
            topics, _ = model.fit_transform(texts)
            info = model.get_topic_info()
            return pd.DataFrame({"topic": info["Topic"], "keywords": info["Name"], "size": info["Count"]})
        except ImportError:
            print("[topics] bertopic not installed; using NMF")
    if len(texts) < n_topics:
        n_topics = max(1, len(texts))
    vec = TfidfVectorizer(stop_words="english", min_df=1)
    X = vec.fit_transform(texts)
    nmf = NMF(n_components=n_topics, random_state=0, init="nndsvda", max_iter=400)
    W = nmf.fit_transform(X)
    terms = vec.get_feature_names_out()
    assign = W.argmax(axis=1)
    rows = []
    for t, comp in enumerate(nmf.components_):
        words = [terms[i] for i in comp.argsort()[::-1][:n_words]]
        rows.append({"topic": t, "keywords": ", ".join(words), "size": int((assign == t).sum())})
    return pd.DataFrame(rows).sort_values("size", ascending=False).reset_index(drop=True)
