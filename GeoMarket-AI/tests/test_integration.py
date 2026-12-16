"""End-to-end scenario from the proposal: Bhubaneswar + QSR -> clusters -> scores -> report."""
from fastapi.testclient import TestClient

from api.main import app


def test_end_to_end_bhubaneswar_qsr():
    with TestClient(app) as c:
        assert c.get("/api/health").json()["dataset_ready"]
        comp = c.post("/api/market/clusters", json={"method": "dbscan"}).json()
        assert comp["clusters"], "competitor clusters expected"
        grid = c.get("/api/market/grid", params={"tier": ["high", "moderate"]}).json()
        assert grid["features"]
        under = [f for f in grid["features"] if f["properties"]["underserved"]]
        pick = (under or grid["features"])[0]["id"]
        report = c.post("/api/market/report", json={"grid_id": pick}).json()
        assert pick in report["markdown"]
        why = c.post("/api/market/analyst", json={"question": f"Why is {pick} attractive?"}).json()
        assert why["intent"] == "explain_cell" and pick in why["answer"]


def test_processed_roundtrip():
    from api.services.market_service import MarketService
    a = MarketService()
    a.build("synthetic", save=True)
    b = MarketService()
    meta = b.build("processed")
    assert meta["ready"] and len(b.cells) == len(a.cells)
    assert (b.cells.location_attractiveness.round(2) == a.cells.location_attractiveness.round(2)).all()
    assert b.ask("which areas have the most restaurants")["intent"] == "concentration"


def test_processed_roundtrip_without_reviews(tmp_path, monkeypatch):
    """Real OSM runs have no reviews; an empty reviews table must survive save + reload."""
    import pandas as pd
    from api.services import market_service as ms
    from data_collection.review_collector import COLUMNS
    monkeypatch.setattr(ms, "PROCESSED_DIR", tmp_path)
    a = ms.MarketService()
    a.build("synthetic", save=False)
    a.reviews = pd.DataFrame(columns=COLUMNS + ["sentiment", "pred_label", "aspects"])
    a.meta = {**a.meta, "n_reviews": 0}
    a._save()
    b = ms.MarketService()
    assert b.build("processed")["ready"]
    assert len(b.reviews) == 0
    assert b.ask("what are customers complaining about?")["intent"] == "complaints"
    assert b.report(grid_id=b.cells.grid_id.iloc[500])["card"]["details"]


def test_unnamed_pois_serialise_after_reload(tmp_path, monkeypatch):
    """Real OSM data has unnamed outlets; their NaN names must never reach the JSON responses."""
    import json
    from api.services import market_service as ms
    monkeypatch.setattr(ms, "PROCESSED_DIR", tmp_path)
    a = ms.MarketService()
    a.build("synthetic", save=False)
    a.pois["name"] = ""            # every outlet unnamed
    a._save()
    b = ms.MarketService()
    b.build("processed")
    json.dumps(b.competitors(), allow_nan=False)
    cell = b.cells.sort_values("location_attractiveness").grid_id.iloc[-1]
    json.dumps(b.report(grid_id=cell), allow_nan=False, default=str)
