"""The saved models and the static site data must be consistent with each other and with the real dataset."""
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

REPO = Path(__file__).resolve().parents[2]
MODELS, SITE, NOTEBOOK = REPO / "Models", REPO / "Deployments", REPO / "Notebook"
DATA = REPO / "GeoMarket-AI" / "data" / "processed"

pytestmark = pytest.mark.skipif(not (MODELS / "qsr_suitability.onnx").exists(), reason="models not trained yet")


def test_every_saved_artefact_exists():
    for name in ["qsr_suitability.onnx", "feature_spec.json", "qsr_suitability.metrics.json", "kmeans_segments.json",
                 "reference_predictions.json", "MODEL_CARD.md", "figures/evaluation.png"]:
        assert (MODELS / name).exists(), name
    assert (NOTEBOOK / "ModelTraining.ipynb").exists()


def test_metrics_are_consistent_and_honest():
    m = json.loads((MODELS / "qsr_suitability.metrics.json").read_text())
    assert m["dataset"]["source"] == "osm+overture"
    sel = m["selected_held_out"]
    assert 0.5 < sel["roc_auc"] <= 1.0 and sel["pr_auc"] > m["dataset"]["prevalence"]
    assert m["onnx_parity_max_abs_diff"] < 1e-4
    # the baselines must be reported next to the model, and the paired comparison must be present
    assert any("demand index" in b["baseline"] for b in m["baselines_held_out"])
    assert len(m["vs_demand_index"]["delta_roc_auc_ci95"]) == 2
    card = (MODELS / "MODEL_CARD.md").read_text()
    assert "not a sales forecast" in card.lower() or "not** a sales forecast" in card.lower() or "NOT** a sales forecast" in card


def test_no_competitor_features_leak_into_the_model():
    spec = json.loads((MODELS / "feature_spec.json").read_text())
    names = " ".join(f["name"] for f in spec["features"])
    for banned in ("competitor", "restaurant_count", "attractiveness", "score"):
        assert banned not in names


def test_onnx_matches_the_stored_reference_on_the_real_grid():
    ort = pytest.importorskip("onnxruntime")
    spec = json.loads((MODELS / "feature_spec.json").read_text())
    cells = pd.read_csv(DATA / "grid_features.csv")
    cells["log_population_density"] = np.log1p(cells["population_density"])
    X = cells[[f["name"] for f in spec["features"]]].to_numpy("float32")
    sess = ort.InferenceSession(str(MODELS / "qsr_suitability.onnx"), providers=["CPUExecutionProvider"])
    out = sess.run([spec["output_name"]], {spec["input_name"]: X})[0][:, spec["positive_class_index"]]
    ref = json.loads((MODELS / "reference_predictions.json").read_text())
    assert np.abs(out - cells.grid_id.map(ref).to_numpy()).max() < 1e-5


def test_static_site_data_is_the_real_dataset():
    meta = json.loads((SITE / "data" / "meta.json").read_text())
    cells = json.loads((SITE / "data" / "cells.json").read_text())
    pois = json.loads((SITE / "data" / "pois.json").read_text())
    assert meta["synthetic"] is False and len(cells["rows"]) == meta["n_cells"] and len(pois["rows"]) == meta["n_pois"]
    src = pois["columns"].index("source_name")
    assert not any(str(r[src]).startswith("synthetic") for r in pois["rows"])
    grid = pd.read_csv(DATA / "grid_features.csv")
    assert len(grid) == len(cells["rows"])


def test_notebook_was_executed_and_has_outputs():
    nb = json.loads((NOTEBOOK / "ModelTraining.ipynb").read_text(encoding="utf-8"))
    code = [c for c in nb["cells"] if c["cell_type"] == "code"]
    assert code and all(c.get("outputs") is not None for c in code)
    assert sum(1 for c in code if c["outputs"]) >= 10
    assert not any(o.get("output_type") == "error" for c in code for o in c["outputs"])
