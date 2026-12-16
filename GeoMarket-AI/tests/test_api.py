import base64
import io

import numpy as np
import pytest
from fastapi.testclient import TestClient

from api.main import app


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:  # runs lifespan -> boots synthetic dataset
        yield c


def _png(arr) -> str:
    from PIL import Image
    buf = io.BytesIO()
    Image.fromarray(arr).save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode()


def test_health(client):
    j = client.get("/api/health").json()
    assert j["status"] == "ok" and j["dataset_ready"] and j["meta"]["synthetic"] is True


def test_grid_geojson(client):
    j = client.get("/api/market/grid").json()
    assert j["type"] == "FeatureCollection" and len(j["features"]) > 50
    f = j["features"][0]
    assert f["geometry"]["type"] == "Polygon" and {"score", "tier", "grid_id"} <= set(f["properties"])
    high = client.get("/api/market/grid", params={"tier": "high"}).json()
    assert all(x["properties"]["tier"] == "high" for x in high["features"])
    assert client.get("/api/market/grid", params={"min_score": 500}).status_code == 422


def test_clusters(client):
    j = client.post("/api/market/clusters", json={"method": "dbscan", "eps_m": 300, "min_samples": 3}).json()
    assert j["n_competitors"] > 20 and j["n_clustered"] > 0 and j["clusters"]
    assert j["geojson"]["features"][0]["geometry"]["type"] == "Point"
    assert client.post("/api/market/clusters", json={"method": "hdbscan"}).status_code == 200
    assert client.post("/api/market/clusters", json={"eps_m": 1}).status_code == 422
    assert client.post("/api/market/clusters", json={"method": "bogus"}).status_code == 422


def test_score_by_cell_and_point(client):
    top = max(client.get("/api/market/grid").json()["features"], key=lambda f: f["properties"]["score"])
    r = client.post("/api/market/score", json={"grid_id": top["id"]}).json()
    assert r["grid_id"] == top["id"] and 0 <= r["location_attractiveness"] <= 100
    assert r["evidence"]["drivers"] and "not a validated" in r["confidence_note"]
    r2 = client.post("/api/market/score", json={"lat": r["latitude"], "lon": r["longitude"]}).json()
    assert r2["grid_id"] == r["grid_id"]


def test_score_errors(client):
    assert client.post("/api/market/score", json={}).status_code == 422
    assert client.post("/api/market/score", json={"lat": 10, "lon": 10}).status_code == 404
    assert client.post("/api/market/score", json={"grid_id": "g999_999"}).status_code == 404
    assert client.post("/api/market/score", json={"lat": 200, "lon": 0}).status_code == 422


def test_report(client):
    top = max(client.get("/api/market/grid").json()["features"], key=lambda f: f["properties"]["score"])
    j = client.post("/api/market/report", json={"grid_id": top["id"]}).json()
    md = j["markdown"]
    assert "Why this score" in md and "Caveats" in md and "SYNTHETIC" in md
    assert j["score"]["grid_id"] == top["id"]
    assert j["card"]["title"].startswith("GEOMARKET") and 3 <= len(j["card"]["details"]) <= 7


def test_segments(client):
    j = client.get("/api/market/segments", params={"k": 4}).json()
    assert j["metrics"]["k"] == 4 and len(j["profile"]) == 4 and j["cells"]
    assert client.get("/api/market/segments", params={"k": 99}).status_code == 422


def test_nlp_sentiment(client):
    j = client.post("/api/nlp/sentiment", json={"texts": ["Great food!", "Rude staff and no parking."]}).json()
    assert [r["label"] for r in j["results"]] == ["positive", "negative"]
    assert any(a["aspect"] == "parking" for a in j["aspect_summary"])
    assert client.post("/api/nlp/sentiment", json={"texts": []}).status_code == 422


def test_analyst_is_grounded(client):
    j = client.post("/api/market/analyst", json={"question": "Which areas have the highest restaurant concentration?"}).json()
    assert j["intent"] == "concentration" and j["evidence"]
    j = client.post("/api/market/analyst", json={"question": "Which locations have low competitor density?"}).json()
    assert j["intent"] == "underserved"
    j = client.post("/api/market/analyst", json={"question": "What are customers complaining about?"}).json()
    assert j["intent"] == "complaints" and j["evidence"]
    j = client.post("/api/market/analyst", json={"question": "tell me a joke please"}).json()
    assert j["intent"] == "unsupported"


def test_vision_change_and_validation(client):
    a = np.full((64, 64, 3), 90, dtype=np.uint8)
    b = a.copy()
    b[20:40, 20:40] = 250
    j = client.post("/api/vision/change", json={"before_b64": _png(a), "after_b64": _png(b)}).json()
    assert len(j["regions"]) == 1
    assert client.post("/api/vision/change", json={"before_b64": "!!notb64", "after_b64": "x"}).status_code == 422
    other = np.zeros((32, 32, 3), dtype=np.uint8)
    assert client.post("/api/vision/change", json={"before_b64": _png(a), "after_b64": _png(other)}).status_code == 422


def test_vision_detect_reports_missing_weights(client):
    # No trained YOLO weights ship with the repo: API must say so, not fake detections.
    r = client.post("/api/vision/detect", json={"image_b64": _png(np.zeros((32, 32, 3), dtype=np.uint8))})
    assert r.status_code == 503 and "weights" in r.json()["detail"].lower() or "ultralytics" in r.json()["detail"].lower()


def test_collect_synthetic_persists(client):
    j = client.post("/api/data/collect", json={"source": "synthetic"}).json()
    assert j["status"] == "built" and j["meta"]["n_pois"] > 300
    assert client.post("/api/data/collect", json={"source": "bogus"}).status_code == 422


def test_entities_and_search_endpoints(client):
    j = client.post("/api/nlp/entities", json={"texts": ["Domino's near Jaydev Vihar cost Rs 300"]}).json()
    labels = {e["label"] for e in j["results"][0]["entities"]}
    assert {"BRAND", "LOCALITY", "PRICE"} <= labels
    # the synthetic dataset has reviews, so search works
    s = client.post("/api/nlp/search", json={"query": "no parking available", "k": 3})
    if s.status_code == 200:
        assert len(s.json()["results"]) == 3
    else:
        assert s.status_code == 409


def test_segment_reports_missing_checkpoint(client):
    r = client.post("/api/vision/segment", json={"image_b64": _png(np.zeros((16, 16, 3), dtype=np.uint8))})
    assert r.status_code == 503


def test_web_ui_is_served_with_all_five_screens(client):
    r = client.get("/ui/")
    assert r.status_code == 200 and "text/html" in r.headers["content-type"]
    for name in ("Market Explorer", "Competitor Intelligence", "Infrastructure Detection",
                 "Opportunity Map", "AI Market Analyst"):
        assert name in r.text
    assert client.get("/", follow_redirects=False).status_code in (302, 307)


def test_synthetic_collect_never_overwrites_saved_real_data(client, tmp_path, monkeypatch):
    from api.services import market_service as ms
    monkeypatch.setattr(ms, "PROCESSED_DIR", tmp_path)
    r = client.post("/api/data/collect", json={"source": "synthetic"})
    assert r.status_code == 200 and r.json()["meta"]["synthetic"] is True
    assert not any(tmp_path.iterdir())  # nothing was saved
