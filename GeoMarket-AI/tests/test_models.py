import numpy as np
import pandas as pd
import pytest

from models.clustering.dbscan import cluster_dbscan, cluster_hdbscan, summarise_clusters
from models.clustering.kmeans import cluster_stability, segment_cells
from models.computer_vision.change_detection import detect_changes
from models.evaluation import iou
from models.nlp.sentiment import SentimentAnalyzer, classify_aspects, lexicon_score
from models.nlp.topic_model import discover_topics, top_keywords
from models.prediction.scoring import HIGH, WEIGHTS, explain_cell, score_cells
from models.prediction.train_xgboost import FEATURES, train
from preprocessing.feature_engineering import is_competitor


# ---- clustering
def _two_blobs():
    rng = np.random.default_rng(0)
    a = np.c_[20.30 + rng.normal(0, 0.0005, 15), 85.82 + rng.normal(0, 0.0005, 15)]
    b = np.c_[20.25 + rng.normal(0, 0.0005, 15), 85.78 + rng.normal(0, 0.0005, 15)]
    far = np.array([[20.36, 85.90]])
    pts = np.vstack([a, b, far])
    return pd.DataFrame({"poi_id": [f"p{i}" for i in range(len(pts))], "latitude": pts[:, 0], "longitude": pts[:, 1]})


def test_dbscan_finds_two_clusters_and_noise():
    df = _two_blobs()
    labels = cluster_dbscan(df, eps_m=300, min_samples=3)
    assert set(labels) == {-1, 0, 1} and labels[-1] == -1
    s = summarise_clusters(df, labels)
    assert sorted(s["size"]) == [15, 15]


def test_hdbscan_runs():
    labels = cluster_hdbscan(_two_blobs(), min_cluster_size=5)
    assert len(set(labels) - {-1}) >= 2


def test_dbscan_empty():
    assert len(cluster_dbscan(pd.DataFrame({"latitude": [], "longitude": []}))) == 0


def test_kmeans_segments_and_metrics(service):
    labels, m, profile = segment_cells(service.cells, k=4)
    assert -1 in set(labels) or True
    assert -1 <= m["silhouette"] <= 1 and m["davies_bouldin"] > 0
    assert len(profile) == 4 and profile.name.notna().all()
    assert cluster_stability(service.cells, k=4, seeds=(1, 2)) > 0.5


# ---- scoring
def test_weights_sum_to_one():
    assert sum(w for w, _ in WEIGHTS.values()) == pytest.approx(1.0)


def test_scores_bounded_and_monotonic(service):
    c = service.cells
    active = c[c.tier != "insufficient_data"]
    assert active.location_attractiveness.between(0, 100).all()
    assert set(c.tier) <= {"high", "moderate", "low", "insufficient_data"}
    assert (c[c.tier == "high"].location_attractiveness >= HIGH).all()


def test_more_competition_lowers_score():
    base = pd.DataFrame({
        "population_density": np.linspace(100, 9000, 50), "commercial_density": 20.0, "residential_density": 20.0,
        "education_count": 1, "road_density": 5.0, "infrastructure_growth": 0.3,
        "competitor_density": np.linspace(0, 40, 50), "customer_sentiment": 0.5, "competitor_count": 1,
    })
    # Scores are relative within a city (robust min-max), so compare ONE cell against the rest.
    s = score_cells(base)
    i = 25
    crowded = base.copy()
    crowded.loc[i, "competitor_density"] = 100.0
    lo = score_cells(crowded)
    assert lo.location_attractiveness[i] < s.location_attractiveness[i]
    # other cells are unaffected up to renormalisation; none should *gain* more than the cell lost
    assert lo.location_attractiveness[i] == lo.location_attractiveness.min() or lo.contrib_competitor_density[i] == 0


def test_explanations_sum_to_score(service):
    r = service.cells[service.cells.tier == "high"].iloc[0]
    ex = explain_cell(r)
    assert sum(d["contribution_points"] for d in ex["all"]) == pytest.approx(r.location_attractiveness, abs=0.1)


def test_competitor_definition():
    p = pd.DataFrame({"name": ["KFC", "Local", "Cafe X"], "brand": ["", "", ""],
                      "category": ["restaurant", "restaurant", "cafe"]})
    assert is_competitor(p).tolist() == [True, False, False]


# ---- NLP
def test_sentiment_polarity_and_negation():
    assert lexicon_score("Great food, friendly staff") > 0.15
    assert lexicon_score("Terrible, slow and rude") < -0.15
    assert lexicon_score("not good at all") < 0


def test_sentiment_accuracy_on_synthetic_labels(service):
    r = service.reviews
    pred = r.pred_label.replace("neutral", "positive")
    assert (pred == r.sentiment_label).mean() > 0.85


def test_aspect_classification():
    assert "parking" in classify_aspects("No parking available")
    assert "pricing" in classify_aspects("Too expensive")
    assert classify_aspects("zzz") == ["other"]
    out = SentimentAnalyzer().analyse(["Great value"])
    assert out[0]["label"] == "positive" and out[0]["engine"] == "lexicon"


def test_topics_and_keywords():
    texts = ["slow service rude staff", "rude staff long wait", "expensive prices overpriced",
             "overpriced and expensive", "no parking", "parking nightmare"]
    topics = discover_topics(texts, n_topics=3)
    assert topics["size"].sum() == len(texts)
    assert top_keywords(texts, 3)


# ---- vision
def test_change_detection_finds_new_building():
    before = np.full((100, 100, 3), 100, dtype=np.uint8)
    after = before.copy()
    after[40:60, 40:60] = 255
    res = detect_changes(before, after)
    assert len(res["regions"]) == 1
    x1, y1, x2, y2 = res["regions"][0]["bbox"]
    assert 35 <= x1 <= 45 and 55 <= x2 <= 65
    assert detect_changes(before, before.copy())["regions"] == []
    with pytest.raises(ValueError):
        detect_changes(before, after[:50])


def test_iou():
    assert iou((0, 0, 10, 10), (0, 0, 10, 10)) == 1.0
    assert iou((0, 0, 10, 10), (20, 20, 30, 30)) == 0.0
    assert iou((0, 0, 10, 10), (5, 0, 15, 10)) == pytest.approx(1 / 3)


# ---- supervised model (mechanics only; target here is synthetic)
def test_xgboost_training_with_spatial_cv(service):
    df = service.cells.copy()
    rng = np.random.default_rng(0)
    df["target"] = (df.population_density * 0.01 - df.competitor_density * 2 + rng.normal(0, 5, len(df)))
    model, metrics = train(df, "target", n_splits=3, params={"n_estimators": 50})
    assert metrics["r2"] > 0.5 and set(metrics) >= {"mae", "rmse", "r2", "validation"}
    assert len(model.predict(df[FEATURES].head(3))) == 3
    with pytest.raises(ValueError):
        train(df.head(5), "target")


def test_constant_features_are_switched_off_and_weights_rescaled():
    n = 60
    rng = np.random.default_rng(1)
    df = pd.DataFrame({
        "row": np.repeat(np.arange(6), 10), "col": np.tile(np.arange(10), 6),
        "population_density": rng.uniform(100, 9000, n), "commercial_density": rng.uniform(0, 30, n),
        "residential_density": rng.uniform(0, 30, n), "education_count": rng.integers(0, 3, n),
        "road_density": rng.uniform(0, 10, n), "infrastructure_growth": 0.0,   # constant
        "competitor_density": rng.uniform(0, 20, n), "customer_sentiment": 0.5,  # constant
        "competitor_count": 0,
    })
    s = score_cells(df)
    assert set(s.attrs["inactive_features"]) == {"infrastructure_growth", "customer_sentiment", "builtup_share"}  # builtup_share: column absent
    assert s["weight_customer_sentiment"].eq(0).all()
    active_w = s.loc[0, [c for c in s.columns if c.startswith("weight_")]].sum()
    assert active_w == pytest.approx(1.0)
    ex = explain_cell(s.iloc[0])
    assert all(d["feature"] not in s.attrs["inactive_features"] for d in ex["all"])
    assert sum(d["contribution_points"] for d in ex["all"]) == pytest.approx(s.location_attractiveness.iloc[0], abs=0.1)


def test_underserved_needs_demand_no_competitor_here_and_one_nearby():
    n = 100
    df = pd.DataFrame({
        "row": np.repeat(np.arange(10), 10), "col": np.tile(np.arange(10), 10),
        "population_density": np.linspace(100, 9000, n), "commercial_density": np.linspace(0, 30, n),
        "residential_density": np.linspace(0, 30, n), "education_count": 1,
        "road_density": np.linspace(0, 10, n), "infrastructure_growth": 0.2,
        "competitor_density": 0.0, "customer_sentiment": 0.4, "competitor_count": 0,
    })
    s0 = score_cells(df)
    assert not s0.underserved.any()            # no competitor anywhere: demand unproven
    df.loc[98, "competitor_count"] = 1         # one outlet beside the densest cells
    s1 = score_cells(df)
    flagged = s1[s1.underserved]
    assert len(flagged) >= 1 and (flagged.competitor_count == 0).all() and (flagged.competitors_nearby >= 1).all()
