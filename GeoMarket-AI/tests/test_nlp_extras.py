import json

import pandas as pd
import pytest

from core import tracking
from models.nlp.ner import extract_entities
from models.nlp.vector_index import ReviewIndex


def _reviews():
    texts = ["Parking is a nightmare, no space to park the car", "Burger was cold and stale",
             "Too expensive for what you get, overpriced", "Staff were rude and service was very slow",
             "Great value, prices are reasonable", "Clean tables and lovely ambience",
             "Impossible to find parking near the entrance", "Food was delicious and fresh"]
    return pd.DataFrame({"review_id": range(8), "review_text": texts, "business_id": "b1", "business_name": "X",
                         "latitude": 20.3, "longitude": 85.8, "sentiment_label": "n", "topic_label": "t"})


def test_review_search_returns_the_semantically_closest_reviews():
    idx = ReviewIndex(dim=8).fit(_reviews())
    top = idx.search("where can I park my car", k=2)
    assert len(top) == 2 and top[0]["score"] >= top[1]["score"]
    assert "parking" in top[0]["review_text"].lower() or "park" in top[0]["review_text"].lower()
    assert idx.search("overpriced and expensive", k=1)[0]["review_text"].startswith("Too expensive")
    with pytest.raises(ValueError):
        ReviewIndex().fit(_reviews().head(2))


def test_ner_finds_brands_localities_prices_and_known_businesses():
    ents = extract_entities("KFC in Saheed Nagar charged Rs. 450, better than Kalinga Bites",
                            extra_businesses=["Kalinga Bites"], use_spacy=False)
    got = {(e["label"], e["text"]) for e in ents}
    assert ("BRAND", "KFC") in got and ("LOCALITY", "Saheed Nagar") in got
    assert ("PRICE", "Rs. 450") in got and ("BUSINESS", "Kalinga Bites") in got
    assert extract_entities("nothing relevant here", use_spacy=False) == []
    assert extract_entities("subway is fine", use_spacy=False)[0]["text"] == "subway"  # case-insensitive, original casing kept


def test_tracking_falls_back_to_jsonl(tmp_path, monkeypatch):
    monkeypatch.delenv("MLFLOW_TRACKING_URI", raising=False)
    monkeypatch.setenv("GEOMARKET_RUN_LOG", str(tmp_path / "runs.jsonl"))
    res = tracking.log_run("t", params={"a": 1, "b": [1, 2]}, metrics={"mae": 1.5, "label": "x"})
    assert res["backend"] == "jsonl"
    rec = json.loads((tmp_path / "runs.jsonl").read_text().splitlines()[0])
    assert rec["metrics"] == {"mae": 1.5} and rec["params"]["b"] == "[1, 2]"
