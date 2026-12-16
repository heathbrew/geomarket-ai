# Model card: QSR site-suitability model

**Task.** Binary classification of 500 m cells in Bhubaneswar: does the cell contain at least one quick-service-restaurant outlet?
The output probability is a *site suitability* score (similarity to cells that already host an outlet). It is **not** a sales forecast.

**Model.** logistic regression {"C": 0.01}, exported to ONNX (`qsr_suitability.onnx`, 0.6 KB).
Inputs (7): population density, commercial density, residential density, road density, colleges/universities, built-up share, log population density.

**Data.** osm+overture: 1558 cells, 2223 places; 79 cells (5.1%) contain an outlet. Real data only.
Sources: OpenStreetMap (ODbL), Overture Maps places (CDLA-Permissive-2.0 / Apache-2.0 / CC0-1.0), WorldPop (CC BY 4.0), ESA WorldCover (CC BY 4.0).

**Validation.** Spatial blocks of 3 km. 330 test cells (17 positives) held out; 5-fold spatial CV for tuning.

| Held-out result | Value |
|---|---|
| ROC-AUC | 0.913 (95% CI 0.85-0.97) |
| PR-AUC (random = 0.052) | 0.426 |
| Recall in top 10% of cells | 0.71 |
| Lift in top 10% of cells | 7.1x |
| Brier score / log loss | 0.040 / 0.148 |

Baselines on the same blocks: hand-weighted demand index ROC-AUC 0.898; built-up share only 0.885.

**Verdict.** The learned model is **not distinguishable** from the simple hand-weighted demand index on the held-out blocks (paired ROC-AUC difference +0.015, 95% CI -0.001 to +0.032, which includes zero). It is useful as a calibrated, reproducible and exportable probability model, but it adds no demonstrated ranking power beyond demand.

**Limitations.**
* The target is where outlets *are*, not where they succeed. Existing outlets may be a poor guide to the best sites.
* Outlet records are third-party (Overture/OpenStreetMap) and not field-verified; they can be stale or missing.
* Only 17 positive test cells: confidence intervals are wide and small model differences are not meaningful.
* Features are coarse (1 km population raster, 10 m annual land cover) and shared across neighbouring cells.
* One city, one point in time. Do not apply to other cities without retraining and validation.

**Intended use.** Screening candidate areas for field verification. Not for revenue forecasts or investment decisions.
