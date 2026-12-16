"""Orchestrates data -> features -> models and answers API queries."""
from __future__ import annotations

import json
import re
import threading
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from core.config import BHUBANESWAR, CELL_SIZE_M, PROCESSED_DIR, RAW_DIR, Bbox
from core.geo import cell_for_point, cell_polygon, haversine_m, make_grid
from data_collection import synthetic
from data_collection.review_collector import COLUMNS as REVIEW_COLUMNS
from models.clustering.dbscan import cluster_dbscan, cluster_hdbscan, summarise_clusters
from models.clustering.kmeans import cluster_stability, segment_cells
from models.nlp.sentiment import SentimentAnalyzer, complaint_summary, score_reviews
from models.prediction.scoring import explain_cell, score_cells
from preprocessing.feature_engineering import build_grid_features, is_competitor
from preprocessing.geo_preprocessing import clean_pois, validate_pois
from preprocessing.text_preprocessing import clean_reviews

GRID_ID_RE = re.compile(r"\bg\d{3}_\d{3}\b")


class NotReady(RuntimeError):
    pass


class MarketService:
    def __init__(self, bbox: Bbox = BHUBANESWAR):
        self.bbox = bbox
        self.lock = threading.Lock()
        self.analyzer = SentimentAnalyzer()
        self.pois = self.roads = self.reviews = self.cells = None
        self.meta: dict = {"ready": False}

    # ------------------------------------------------------------------ build
    def build(self, source: str = "synthetic", save: bool = True, refresh_osm: bool = False) -> dict:
        with self.lock:
            extras: dict = {}
            landcover = None
            if source == "synthetic":
                pois, roads = synthetic.make_pois(bbox=self.bbox), synthetic.make_roads(bbox=self.bbox)
                grid = make_grid(self.bbox)
                reviews = synthetic.make_reviews(pois)
                population, growth = synthetic.make_population(grid), synthetic.make_growth(grid)
            elif source == "osm":
                pois, roads = self._osm_raw(refresh_osm)
                grid = make_grid(self.bbox)
                pois, extras = self._add_overture(pois)
                landcover = self._landcover(grid)
                reviews = pd.DataFrame(columns=REVIEW_COLUMNS)
                population = self._load_population(grid)
                growth = None
            elif source == "processed":
                return self._load_processed()
            else:
                raise ValueError(f"unknown source {source!r}")

            pois = clean_pois(pois, self.bbox)
            quality = validate_pois(pois, self.bbox)
            reviews = clean_reviews(reviews) if len(reviews) else reviews
            scored = score_reviews(reviews, self.analyzer) if len(reviews) else reviews.assign(
                sentiment=[], pred_label=[], aspects=[])
            biz = (scored.groupby("business_id")["sentiment"].mean().rename("sentiment").reset_index()
                   if len(scored) else None)
            cells = build_grid_features(pois, roads, population, biz, growth, self.bbox, landcover=landcover)
            self.cells = score_cells(cells)
            for col in ("name", "brand"):
                pois[col] = pois[col].fillna("")
            self.pois, self.roads, self.reviews = pois, roads, scored
            self.meta = {
                "ready": True, "source": source + ("+overture" if extras.get("overture_added") else ""), "built_at": datetime.now(timezone.utc).isoformat(),
                "cell_size_m": CELL_SIZE_M, "n_cells": int(len(self.cells)), "n_pois": int(len(pois)),
                "n_reviews": int(len(scored)), "sentiment_engine": self.analyzer.engine,
                "data_quality": quality,
                "synthetic": source == "synthetic",
                "tier_counts": self.cells.tier.value_counts().to_dict(),
                "inactive_features": list(self.cells.attrs.get("inactive_features", [])),
                **extras,
            }
            if save:
                self._save()
            return self.meta

    def _osm_raw(self, refresh: bool):
        """Overpass results are cached under data/raw/business so rebuilds do not re-query the API."""
        pois_path, roads_path = RAW_DIR / "business" / "osm_pois.csv", RAW_DIR / "business" / "osm_roads.csv"
        if not refresh and pois_path.exists() and roads_path.exists():
            return pd.read_csv(pois_path), pd.read_csv(roads_path)
        from data_collection import osm_collector
        pois, roads = osm_collector.collect(self.bbox)
        pois_path.parent.mkdir(parents=True, exist_ok=True)
        pois.to_csv(pois_path, index=False)
        roads.to_csv(roads_path, index=False)
        return pois, roads

    def _add_overture(self, pois: pd.DataFrame):
        files = sorted((RAW_DIR / "overture").glob("places_*.parquet"))
        if not files:
            return pois, {}
        from data_collection.overture_collector import load_places
        from preprocessing.poi_merge import merge_pois
        extra = load_places(files[-1])
        merged, stats = merge_pois(pois, extra)
        return merged, {"overture_file": files[-1].name, "overture_candidates": int(len(extra)),
                        "overture_added": stats["added"], "overture_duplicates": stats["duplicates"],
                        "overture_added_by_category": stats["added_by_category"]}

    def _landcover(self, grid):
        files = sorted((RAW_DIR / "landcover").glob("*.tif"))
        if not files:
            return None
        from data_collection.landcover_collector import cell_shares
        return cell_shares(files[-1], grid)

    def _load_population(self, grid):
        path = PROCESSED_DIR / "population.csv"
        if path.exists():
            from data_collection.population_collector import from_csv
            return from_csv(path)
        raise NotReady(
            f"No population data: place a grid_id,population_density CSV at {path} "
            "(or use data_collection.population_collector.from_worldpop_raster).")

    def _save(self):
        PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
        self.pois.to_csv(PROCESSED_DIR / "pois.csv", index=False)
        self.roads.to_csv(PROCESSED_DIR / "roads.csv", index=False)
        self.reviews.drop(columns=["aspects"], errors="ignore").to_csv(PROCESSED_DIR / "reviews.csv", index=False)
        self.cells.to_csv(PROCESSED_DIR / "grid_features.csv", index=False)
        (PROCESSED_DIR / "meta.json").write_text(json.dumps(self.meta, indent=2, default=str))

    def _load_processed(self) -> dict:
        try:
            self.pois = pd.read_csv(PROCESSED_DIR / "pois.csv")
            for col in ("name", "brand"):  # CSV round-trips an empty string as NaN
                self.pois[col] = self.pois[col].fillna("")
            self.roads = pd.read_csv(PROCESSED_DIR / "roads.csv")
            self.cells = pd.read_csv(PROCESSED_DIR / "grid_features.csv")
            reviews = pd.read_csv(PROCESSED_DIR / "reviews.csv")
        except FileNotFoundError as exc:
            raise NotReady(f"processed data missing: {exc}") from exc
        from models.nlp.sentiment import classify_aspects
        for col in REVIEW_COLUMNS + ["sentiment", "pred_label"]:
            if col not in reviews.columns:
                reviews[col] = pd.Series(dtype="object")
        reviews["aspects"] = reviews["review_text"].map(classify_aspects).astype(object)
        self.reviews = reviews
        self.meta = json.loads((PROCESSED_DIR / "meta.json").read_text()) | {"ready": True}
        return self.meta

    def require(self):
        if self.cells is None:
            raise NotReady("No dataset loaded. POST /api/data/collect first.")

    # ------------------------------------------------------------ competitors
    def competitors(self, method: str = "dbscan", eps_m: float = 300.0, min_samples: int = 3) -> dict:
        self.require()
        comp = self.pois[is_competitor(self.pois)].reset_index(drop=True)
        labels = (cluster_hdbscan(comp, min_cluster_size=max(min_samples, 2))
                  if method == "hdbscan" else cluster_dbscan(comp, eps_m, min_samples))
        summary = summarise_clusters(comp, labels)
        feats = [{
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [r.longitude, r.latitude]},
            "properties": {"poi_id": r.poi_id, "name": r["name"] or r.category, "category": r.category,
                           "cluster": int(c), "source": r.source},
        } for (_, r), c in zip(comp.iterrows(), labels)]
        return {
            "method": method, "eps_m": eps_m, "min_samples": min_samples,
            "n_competitors": int(len(comp)), "n_clustered": int((labels >= 0).sum()),
            "clusters": summary.drop(columns=["members"]).to_dict("records"),
            "geojson": {"type": "FeatureCollection", "features": feats},
        }

    def segments(self, k: int = 4) -> dict:
        self.require()
        labels, metrics, profile = segment_cells(self.cells, k=k)
        metrics["stability_ari"] = cluster_stability(self.cells, k=k, seeds=(1, 2, 3))
        names = profile["name"].to_dict()
        return {
            "metrics": metrics,
            "profile": profile.reset_index().to_dict("records"),
            "cells": [{"grid_id": g, "segment": int(s), "name": names.get(s, "No data")}
                      for g, s in zip(self.cells.grid_id, labels)],
        }

    # ------------------------------------------------------------------ cells
    def grid_geojson(self, tiers: list[str] | None = None, min_score: float = 0.0) -> dict:
        self.require()
        df = self.cells
        df = df[(df.location_attractiveness >= min_score) & (df.tier != "insufficient_data")]
        if tiers:
            df = df[df.tier.isin(tiers)]
        feats = [{
            "type": "Feature", "id": r.grid_id, "geometry": cell_polygon(r),
            "properties": {"grid_id": r.grid_id, "score": float(r.location_attractiveness), "tier": r.tier,
                           "competitors": int(r.competitor_count), "underserved": bool(r.underserved),
                           "population_density": float(r.population_density)},
        } for r in df.itertuples()]
        return {"type": "FeatureCollection", "features": feats, "meta": self.meta}

    def resolve_cell(self, grid_id: str | None = None, lat: float | None = None, lon: float | None = None) -> pd.Series:
        self.require()
        if grid_id is None:
            if lat is None or lon is None:
                raise ValueError("provide grid_id or both lat and lon")
            grid_id = cell_for_point(lat, lon, self.bbox)
            if grid_id is None:
                raise LookupError("point is outside the study area")
        row = self.cells[self.cells.grid_id == grid_id]
        if row.empty:
            raise LookupError(f"unknown grid_id {grid_id!r}")
        return row.iloc[0]

    def score(self, **kw) -> dict:
        r = self.resolve_cell(**kw)
        ex = explain_cell(r)
        return {
            "grid_id": r.grid_id, "latitude": float(r.latitude), "longitude": float(r.longitude),
            "location_attractiveness": float(r.location_attractiveness), "tier": r.tier,
            "underserved": bool(r.underserved), "demand_index": float(r.demand_index),
            "model": "transparent_weighted_index_v1",
            "confidence_note": "Hand-weighted index, not a validated predictor of outlet revenue.",
            "features": {k: float(r[k]) for k in ["population_density", "competitor_density", "commercial_density",
                                                  "road_density", "residential_density", "education_count",
                                                  "customer_sentiment", "infrastructure_growth"]},
            "evidence": ex,
            "data_source": self.meta.get("source"), "synthetic": bool(self.meta.get("synthetic")),
        }

    # --------------------------------------------------------- local evidence
    def nearby(self, r: pd.Series, radius_m: float = 1000.0) -> dict:
        d = haversine_m(r.latitude, r.longitude, self.pois.latitude.values, self.pois.longitude.values)
        near = self.pois.assign(distance_m=d)[d <= radius_m]
        comp = near[is_competitor(near)].sort_values("distance_m")
        rev = self.reviews
        rev_near = rev.iloc[0:0]
        if len(rev):
            dr = haversine_m(r.latitude, r.longitude, rev.latitude.astype(float).values, rev.longitude.astype(float).values)
            rev_near = rev[dr <= radius_m]
        return {"competitors": comp, "category_counts": near.category.value_counts().to_dict(), "reviews": rev_near}

    def report(self, **kw) -> dict:
        s = self.score(**kw)
        r = self.resolve_cell(grid_id=s["grid_id"])
        n = self.nearby(r)
        comp, rev = n["competitors"], n["reviews"]
        complaints = complaint_summary(rev) if len(rev) else pd.DataFrame()
        lines = [
            f"# Market report — cell {s['grid_id']}",
            f"Location: {s['latitude']:.4f}, {s['longitude']:.4f}  |  Score: **{s['location_attractiveness']:.1f}/100** "
            f"({s['tier']})" + ("  |  **Under-served**" if s["underserved"] else ""),
            "", "## Why this score",
        ]
        for d in s["evidence"]["drivers"]:
            lines.append(f"- Strength: {d['label']} contributes {d['contribution_points']:.1f} pts "
                         f"(raw {d['raw_value']:.2f}, weight {d['weight']:.2f}).")
        for d in s["evidence"]["weaknesses"]:
            lines.append(f"- Weak: {d['label']} contributes only {d['contribution_points']:.1f} of "
                         f"{d['weight'] * 100:.0f} possible pts.")
        lines += ["", f"## Competition within 1 km: {len(comp)} QSR competitor(s)"]
        for _, c in comp.head(5).iterrows():
            lines.append(f"- {c['name'] or c.category} — {c.distance_m:.0f} m ({c.source})")
        if len(complaints):
            lines += ["", f"## Customer feedback near here ({len(rev)} reviews)"]
            for _, c in complaints.head(3).iterrows():
                lines.append(f"- {c.aspect}: {c.mentions} mentions, {c.negative_share:.0%} negative")
        lines += ["", "## Caveats",
                  "- Score is a transparent weighted index, not a validated revenue forecast.",
                  f"- Data source: {s['data_source']}" + (" (SYNTHETIC DEMO DATA — not real market data)" if s["synthetic"] else ""),
                  ]
        inactive = self.meta.get("inactive_features") or []
        if inactive:
            lines.append("- Switched off (no variation in the data, weights rescaled): " + ", ".join(inactive) + ".")
        if not r.get("sentiment_observed", True):
            lines.append("- No competitor reviews in this cell; sentiment is a city-average fill.")
        card_lines = [f"{s['tier'].capitalize()} opportunity" + (" · under-served" if s["underserved"] else "")]
        if s["evidence"]["drivers"]:
            card_lines.append("Strengths: " + ", ".join(d["label"] for d in s["evidence"]["drivers"]))
        if s["evidence"]["weaknesses"]:
            card_lines.append("Weak: " + ", ".join(d["label"] for d in s["evidence"]["weaknesses"]))
        if len(comp):
            c0 = comp.iloc[0]
            card_lines.append(f"{len(comp)} QSR within 1 km; nearest {c0['name'] or c0.category} {c0.distance_m:.0f} m")
        else:
            card_lines.append("No QSR competitor within 1 km")
        if len(complaints):
            c = complaints.iloc[0]
            card_lines.append(f"Top complaint nearby: {c.aspect} ({c.negative_share:.0%} negative)")
        card_lines.append("SYNTHETIC DEMO DATA" if s["synthetic"] else "Hand-weighted index, not a revenue forecast")
        card = {"title": f"GEOMARKET · {s['location_attractiveness']:.0f}/100 · {s['grid_id']}", "details": card_lines}
        return {"grid_id": s["grid_id"], "card": card, "markdown": "\n".join(lines), "score": s,
                "nearby_competitors": comp.head(10)[["poi_id", "name", "category", "distance_m"]].to_dict("records"),
                "complaints": complaints.to_dict("records")}

    def review_index(self):
        """Qdrant index over loaded reviews, built on first use."""
        self.require()
        if self.reviews is None or len(self.reviews) < 3:
            raise NotReady("No reviews loaded: add licensed reviews (data_collection/review_collector.py) first.")
        if getattr(self, "_index", None) is None or self._index.size != len(self.reviews):
            from models.nlp.vector_index import ReviewIndex
            self._index = ReviewIndex().fit(self.reviews)
        return self._index

    # ------------------------------------------------------------ AI analyst
    def ask(self, question: str) -> dict:
        """Grounded Q&A: rule-based intent routing over computed outputs. No generative model,
        so every statement is traceable to the returned evidence."""
        self.require()
        q = question.lower()
        df = self.cells[self.cells.tier != "insufficient_data"]
        m = GRID_ID_RE.search(q)

        def rows(frame, cols):
            return [{"grid_id": r.grid_id, "latitude": round(float(r.latitude), 5),
                     "longitude": round(float(r.longitude), 5), **{c: round(float(getattr(r, c)), 2) for c in cols}}
                    for r in frame.itertuples()]

        if m or "why" in q:
            gid = m.group(0) if m else df.sort_values("location_attractiveness", ascending=False).iloc[0].grid_id
            s = self.score(grid_id=gid)
            top = ", ".join(f"{d['label']} (+{d['contribution_points']:.1f})" for d in s["evidence"]["drivers"])
            weak = ", ".join(d["label"] for d in s["evidence"]["weaknesses"])
            return {"intent": "explain_cell", "answer": f"Cell {gid} scores {s['location_attractiveness']:.1f}/100 "
                    f"({s['tier']}). Main drivers: {top}. Weakest areas: {weak}.", "evidence": s["evidence"]["all"][:5]}
        if any(w in q for w in ("complain", "complaint", "dislike", "negative")):
            if len(self.reviews) == 0:
                return {"intent": "complaints", "answer": "No review data is loaded.", "evidence": []}
            cs = complaint_summary(self.reviews)
            worst = cs.head(3)
            ans = "Most negative aspects across competitor reviews: " + "; ".join(
                f"{r.aspect} ({r.negative_share:.0%} negative of {r.mentions} mentions)" for r in worst.itertuples())
            return {"intent": "complaints", "answer": ans, "evidence": worst.to_dict("records")}
        if any(w in q for w in ("low competitor", "underserved", "under-served", "less competition", "gap", "opportunit")):
            u = df[df.underserved].sort_values("location_attractiveness", ascending=False).head(5)
            ans = (f"{int(df.underserved.sum())} under-served cells found (top-decile demand, no outlet in the cell, outlets within 1.5 km). Best: "
                   + ", ".join(f"{r.grid_id} ({r.location_attractiveness:.0f})" for r in u.itertuples())) if len(u) \
                else "No cells combine high demand with low competition."
            return {"intent": "underserved", "answer": ans,
                    "evidence": rows(u, ["location_attractiveness", "competitor_count", "demand_index"])}
        if any(w in q for w in ("commercial", "infrastructure", "shopping")):
            t = df.sort_values("commercial_density", ascending=False).head(5)
            return {"intent": "commercial", "answer": "Strongest commercial infrastructure: "
                    + ", ".join(f"{r.grid_id} ({r.commercial_density:.0f}/km²)" for r in t.itertuples()),
                    "evidence": rows(t, ["commercial_density", "location_attractiveness"])}
        if any(w in q for w in ("concentration", "highest", "most restaurants", "dense", "crowded", "competitor")):
            t = df.sort_values("restaurant_count", ascending=False).head(5)
            return {"intent": "concentration", "answer": "Highest restaurant concentration: "
                    + ", ".join(f"{r.grid_id} ({int(r.restaurant_count)} outlets, {int(r.competitor_count)} QSR)" for r in t.itertuples()),
                    "evidence": rows(t, ["restaurant_count", "competitor_count"])}
        return {"intent": "unsupported",
                "answer": "I can answer: restaurant concentration, low-competition/under-served areas, commercial "
                          "infrastructure, why a cell (e.g. g012_034) scores as it does, and customer complaints.",
                "evidence": []}


_service: MarketService | None = None


def get_service() -> MarketService:
    global _service
    if _service is None:
        _service = MarketService()
    return _service
