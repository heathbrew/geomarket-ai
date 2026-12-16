# Models

Written by [`../Notebook/ModelTraining.ipynb`](../Notebook/ModelTraining.ipynb); read by the website in [`../Deployments`](../Deployments).

| File | What it is |
|---|---|
| `qsr_suitability.onnx` | the trained site-suitability classifier, exported to ONNX (runs in the browser with onnxruntime-web) |
| `feature_spec.json` | exact input features, order and transforms the model expects |
| `qsr_suitability.metrics.json` | cross-validation, held-out test, baselines, paired comparison, ONNX parity |
| `reference_predictions.json` | Python predictions for every cell, used to test the browser run |
| `kmeans_segments.json` | K-Means market-segment model (scaler + centroids) as plain JSON |
| `MODEL_CARD.md` | intended use, results and limitations |
| `figures/` | ROC / PR / calibration, importance, spatial split, feature distributions |

**What the model predicts:** where QSR outlets already are (a site-suitability probability), from demand-side features.
It is not a sales forecast. Read `MODEL_CARD.md` before using it.
