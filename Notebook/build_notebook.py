"""Generate and execute Notebook/ModelTraining.ipynb.

    python Notebook/build_notebook.py

The notebook is the single source of truth for training: it imports the downloaded dataset, trains and
validates the model, and saves it to ../Models for the website in ../Deployments. This script only
assembles the cells and runs them so the saved .ipynb contains real outputs.
"""
from pathlib import Path

import nbformat as nbf
from nbclient import NotebookClient

HERE = Path(__file__).resolve().parent
cells = []


def md(text):
    cells.append(nbf.v4.new_markdown_cell(text.strip("\n")))


def code(text):
    cells.append(nbf.v4.new_code_cell(text.strip("\n")))


# ------------------------------------------------------------------------------------------------ intro
md("""
# GeoMarket AI: model training notebook

**Goal.** Train, validate and save the models that the website in `Deployments/` loads and runs in the browser.

**What the model predicts, and what it does not.** There is no sales data in this project, so nothing here predicts
revenue. The supervised model learns *where quick-service-restaurant (QSR) outlets are actually located* in
Bhubaneswar from demand-side features of each 500 m cell (population, built-up land, commercial and residential
density, roads, colleges). Its output is a **site suitability probability**: how much a cell looks like the cells
that already host a QSR outlet. A cell with high suitability and no outlet is a candidate gap; it is a screening
signal that needs field verification, not a forecast.

**Honesty rules used throughout**
1. Competitor features are never used as inputs, because the target is built from them (no leakage).
2. Validation is *spatial*: whole 3 km blocks are held out, because neighbouring cells are not independent.
3. Every model is compared with simple baselines, and the result is reported even when the baselines win.

**Outputs written to `../Models/`:** `qsr_suitability.onnx`, `feature_spec.json`, `qsr_suitability.metrics.json`,
`kmeans_segments.json`, `reference_predictions.json`, `MODEL_CARD.md` and `figures/`.
""")

code("""
import json, sys, warnings, platform
from pathlib import Path
import numpy as np
import pandas as pd
%matplotlib inline
import matplotlib.pyplot as plt
from IPython.display import display, Markdown

import sklearn, xgboost
from sklearn.base import clone
from sklearn.cluster import KMeans
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (average_precision_score, brier_score_loss, log_loss, precision_recall_curve,
                             roc_auc_score, roc_curve, silhouette_score, davies_bouldin_score)
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from xgboost import XGBClassifier

warnings.filterwarnings("ignore")
SEED = 42
rng = np.random.default_rng(SEED)

ROOT = next(p for p in [Path.cwd(), *Path.cwd().parents] if (p / "GeoMarket-AI" / "data").exists())
DATA = ROOT / "GeoMarket-AI" / "data"
MODELS = ROOT / "Models"
FIGS = MODELS / "figures"
FIGS.mkdir(parents=True, exist_ok=True)
print("repository root :", ROOT)
print("python", platform.python_version(), "| sklearn", sklearn.__version__, "| xgboost", xgboost.__version__)
""")

# ------------------------------------------------------------------------------------------------ 1 data
md("""
## 1. Import the downloaded dataset

The raw downloads live in `GeoMarket-AI/data/raw/` and the processed, model-ready tables in
`GeoMarket-AI/data/processed/`. The processed grid was built by the project pipeline from OpenStreetMap, Overture
Maps places, WorldPop population and ESA WorldCover land cover.
""")

code("""
print("Raw downloads:")
for p in sorted((DATA / "raw").rglob("*")):
    if p.is_file() and p.name != ".gitkeep":
        print(f"  {p.relative_to(DATA).as_posix():78s} {p.stat().st_size/1e6:8.2f} MB")

cells_df = pd.read_csv(DATA / "processed" / "grid_features.csv")
pois = pd.read_csv(DATA / "processed" / "pois.csv").fillna({"name": "", "brand": ""})
meta = json.loads((DATA / "processed" / "meta.json").read_text())
print()
print("grid cells :", cells_df.shape, "| places :", pois.shape)
print("dataset    :", meta["source"], "| synthetic:", meta["synthetic"], "| built", meta["built_at"][:10])
assert meta["synthetic"] is False, "training must use the real dataset"
pois["source"].str.split(":").str[0].value_counts().rename("places by source").to_frame()
""")

code("""
# Data quality checks before any modelling
checks = {
    "duplicate grid ids": int(cells_df.grid_id.duplicated().sum()),
    "duplicate place ids": int(pois.poi_id.duplicated().sum()),
    "cells with missing features": int(cells_df[["population_density","commercial_density","residential_density",
                                                  "road_density","education_count","builtup_share"]].isna().any(axis=1).sum()),
    "places with missing coordinates": int(pois[["latitude","longitude"]].isna().any(axis=1).sum()),
    "negative densities": int((cells_df[["population_density","commercial_density","residential_density","road_density"]] < 0).sum().sum()),
    "builtup_share outside [0,1]": int((~cells_df.builtup_share.between(0, 1)).sum()),
}
display(pd.Series(checks, name="count").to_frame())
assert sum(checks.values()) == 0, "fix the data before training"
cells_df[["population_density","commercial_density","residential_density","road_density",
          "education_count","builtup_share","competitor_count"]].describe().round(2)
""")

# ------------------------------------------------------------------------------------------------ 2 target
md("""
## 2. Target and features

* **Target `y`:** the cell contains at least one QSR competitor (`competitor_count > 0`). QSR competitors are
  fast-food outlets and outlets of known quick-service brands, from OpenStreetMap and Overture.
* **Features (inputs):** demand-side only: population density, commercial density, residential density, road
  density, number of colleges/universities, and built-up land share. `log(1 + population density)` is added because
  density is heavily skewed.
* **Excluded on purpose:** `competitor_count`, `competitor_density`, `competitors_nearby` (they define the target),
  `restaurant_count`, and the existing score columns.
""")

code("""
BASE_FEATURES = ["population_density", "commercial_density", "residential_density",
                 "road_density", "education_count", "builtup_share"]
FEATURES = BASE_FEATURES + ["log_population_density"]
LEAKY = {"competitor_count", "competitor_density", "competitors_nearby", "restaurant_count"}
assert not (set(FEATURES) & LEAKY)

df = cells_df.copy()
df["log_population_density"] = np.log1p(df["population_density"])
X = df[FEATURES].astype("float64")
y = (df["competitor_count"] > 0).astype(int)
print(f"cells: {len(df)} | cells with a QSR outlet: {int(y.sum())} | prevalence: {y.mean():.3f}")
print(f"competitor outlets in those cells: {int(df.competitor_count.sum())}")

fig, axes = plt.subplots(2, 4, figsize=(15, 6))
for ax, f in zip(axes.ravel(), FEATURES):
    v = X[f]
    ax.hist([v[y == 0], v[y == 1]], bins=25, density=True, label=["no outlet", "has outlet"], color=["#94a3b8", "#1f3a5f"])
    ax.set_title(f, fontsize=9)
axes.ravel()[0].legend(fontsize=7)
axes.ravel()[-1].axis("off")
plt.tight_layout(); plt.savefig(FIGS / "feature_distributions.png", dpi=110); plt.show()
""")

# ------------------------------------------------------------------------------------------------ 3 validation design
md("""
## 3. Validation design: spatial blocks

Cells are grouped into **6 x 6 cell blocks (3 km)**. Cross-validation and the final test never split a block, so a
model cannot score well just by memorising the neighbours of its training cells. 20% of blocks are held out as a
**test set** that is used once, after model selection. Everything else (`train`) is used for tuning with
5-fold spatial cross-validation.
""")

code("""
groups = ((df["row"] // 6) * 1000 + (df["col"] // 6)).to_numpy()
blocks = np.unique(groups)
# choose test blocks at random but require enough positives in the test set to measure anything
for attempt in range(1000):
    test_blocks = rng.choice(blocks, size=int(round(0.2 * len(blocks))), replace=False)
    is_test = np.isin(groups, test_blocks)
    if y[is_test].sum() >= 12 and y[~is_test].sum() >= 40:
        break
Xtr, ytr, gtr = X[~is_test], y[~is_test], groups[~is_test]
Xte, yte, gte = X[is_test], y[is_test], groups[is_test]
print(f"blocks: {len(blocks)} | test blocks: {len(test_blocks)} (draw {attempt + 1})")
print(f"train cells {len(Xtr)} ({int(ytr.sum())} with outlet) | test cells {len(Xte)} ({int(yte.sum())} with outlet)")

fig, ax = plt.subplots(figsize=(5.5, 5.5))
ax.scatter(df.longitude[~is_test], df.latitude[~is_test], s=4, c="#cbd5e1", label="train")
ax.scatter(df.longitude[is_test], df.latitude[is_test], s=4, c="#f59e0b", label="held-out test blocks")
ax.scatter(df.longitude[y == 1], df.latitude[y == 1], s=14, c="#1f3a5f", label="cell has a QSR outlet")
ax.legend(fontsize=7); ax.set_title("Spatial split"); ax.set_aspect(1.05)
plt.tight_layout(); plt.savefig(FIGS / "spatial_split.png", dpi=110); plt.show()
""")

# ------------------------------------------------------------------------------------------------ 4 metrics + baselines
md("""
## 4. Metrics and baselines

* **ROC-AUC:** chance that an outlet-hosting cell is ranked above one without (0.5 = random).
* **PR-AUC (average precision):** precision across recall levels; the random baseline equals the prevalence (about 0.05).
* **Recall@10%:** share of outlet-hosting cells found in the top 10% of cells by score.
* **Brier score / log loss:** quality of the probabilities themselves (lower is better).

Baselines need no training: random, population only, built-up share only, and the project's hand-weighted
**demand index** (population, commercial, residential, education, roads). The full hand-weighted *opportunity score*
is shown too, but it subtracts competitor density, so it is expected to do badly on this target.
""")

code("""
def metrics(y_true, p, prevalence=None):
    y_true = np.asarray(y_true); p = np.asarray(p, dtype=float)
    k = max(1, int(round(0.10 * len(p))))
    top = np.argsort(-p)[:k]
    return {
        "roc_auc": roc_auc_score(y_true, p),
        "pr_auc": average_precision_score(y_true, p),
        "recall_at_10pct": float(y_true[top].sum() / max(1, y_true.sum())),
        "lift_at_10pct": float(y_true[top].mean() / y_true.mean()),
    }

def prob_metrics(y_true, p):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    return {"brier": brier_score_loss(y_true, p), "log_loss": log_loss(y_true, p)}

def block_bootstrap(y_true, score, groups, fn, n=1000, seed=SEED):
    # resample whole blocks, so the interval respects spatial dependence
    r = np.random.default_rng(seed); y_true = np.asarray(y_true); score = np.asarray(score)
    ub = np.unique(groups); idx = {b: np.where(groups == b)[0] for b in ub}; out = []
    for _ in range(n):
        pick = np.concatenate([idx[b] for b in r.choice(ub, len(ub), replace=True)])
        if 0 < y_true[pick].sum() < len(pick):
            out.append(fn(y_true[pick], score[pick]))
    return np.percentile(out, [2.5, 97.5])

def paired_block_bootstrap_diff(y_true, s1, s2, groups, fn, n=2000, seed=SEED):
    # same resampled blocks for both scorers: 95% interval of metric(s1) - metric(s2)
    r = np.random.default_rng(seed); y_true = np.asarray(y_true); s1 = np.asarray(s1); s2 = np.asarray(s2)
    ub = np.unique(groups); idx = {b: np.where(groups == b)[0] for b in ub}; out = []
    for _ in range(n):
        pick = np.concatenate([idx[b] for b in r.choice(ub, len(ub), replace=True)])
        if 0 < y_true[pick].sum() < len(pick):
            out.append(fn(y_true[pick], s1[pick]) - fn(y_true[pick], s2[pick]))
    return np.percentile(out, [2.5, 97.5])

baseline_scores = {
    "random (prevalence)": np.full(len(Xte), yte.mean()) + rng.normal(0, 1e-9, len(Xte)),
    "population density only": Xte["population_density"].to_numpy(),
    "built-up share only": Xte["builtup_share"].to_numpy(),
    "hand-weighted demand index": df.loc[is_test, "demand_index"].to_numpy(),
    "hand-weighted opportunity score (uses competitors)": df.loc[is_test, "location_attractiveness"].to_numpy(),
}
rows = []
for name, s in baseline_scores.items():
    m = metrics(yte, s); lo, hi = block_bootstrap(yte, s, gte, roc_auc_score, n=500)
    rows.append({"baseline": name, **{k: round(v, 3) for k, v in m.items()}, "roc_auc 95% CI": f"{lo:.2f}-{hi:.2f}"})
baseline_table = pd.DataFrame(rows).set_index("baseline")
baseline_table
""")

# ------------------------------------------------------------------------------------------------ 5 models
md("""
## 5. Candidate models and spatial cross-validation

Four families are tuned on the **training blocks only**, each over a small grid, with 5-fold spatial
cross-validation (mean and standard deviation of ROC-AUC across folds):

| Family | Why it is a candidate |
|---|---|
| Logistic regression (standardised) | simple, interpretable, trivially exportable |
| Random forest | non-linear, robust on small data |
| Gradient boosting (scikit-learn) | strong tabular baseline |
| XGBoost | the boosted-tree library named in the project plan |

**Selection rule, fixed before looking at the test set:** take the *simplest* family whose mean CV ROC-AUC is within
0.01 of the best (order of simplicity: logistic regression, random forest, gradient boosting, XGBoost).
""")

code("""
GRIDS = {
    "logistic regression": (lambda C: make_pipeline(StandardScaler(), LogisticRegression(C=C, max_iter=2000)),
                            [{"C": c} for c in (0.01, 0.1, 1.0, 10.0)]),
    "random forest": (lambda msl, md_: RandomForestClassifier(n_estimators=300, min_samples_leaf=msl, max_depth=md_,
                                                              random_state=SEED, n_jobs=-1),
                      [{"msl": a, "md_": b} for a in (3, 5, 10) for b in (None, 6)]),
    "gradient boosting": (lambda n, d: GradientBoostingClassifier(n_estimators=n, max_depth=d, learning_rate=0.05,
                                                                  subsample=0.9, random_state=SEED),
                          [{"n": a, "d": b} for a in (100, 200) for b in (2, 3)]),
    "xgboost": (lambda n, d: XGBClassifier(n_estimators=n, max_depth=d, learning_rate=0.05, subsample=0.9,
                                           colsample_bytree=0.9, random_state=SEED, n_jobs=1, verbosity=0),
                [{"n": a, "d": b} for a in (100, 200) for b in (2, 3)]),
}
ORDER = list(GRIDS)  # simplest first
gkf = GroupKFold(n_splits=5)

def spatial_cv(make, params):
    aucs, aps = [], []
    for tr, va in gkf.split(Xtr, ytr, gtr):
        m = make(**params).fit(Xtr.iloc[tr], ytr.iloc[tr])
        p = m.predict_proba(Xtr.iloc[va])[:, 1]
        if ytr.iloc[va].nunique() < 2:
            continue
        aucs.append(roc_auc_score(ytr.iloc[va], p)); aps.append(average_precision_score(ytr.iloc[va], p))
    return np.mean(aucs), np.std(aucs), np.mean(aps)

search, best = [], {}
for fam, (make, grid) in GRIDS.items():
    for params in grid:
        a, s, ap = spatial_cv(make, params)
        search.append({"family": fam, "params": json.dumps(params), "cv_roc_auc": a, "cv_auc_sd": s, "cv_pr_auc": ap})
    sub = [r for r in search if r["family"] == fam]
    best[fam] = max(sub, key=lambda r: r["cv_roc_auc"])
search_df = pd.DataFrame(search)
tuned = pd.DataFrame(best).T.set_index("family")[["params", "cv_roc_auc", "cv_auc_sd", "cv_pr_auc"]]
tuned[["cv_roc_auc", "cv_auc_sd", "cv_pr_auc"]] = tuned[["cv_roc_auc", "cv_auc_sd", "cv_pr_auc"]].astype(float).round(3)
tuned
""")

code("""
best_auc = max(float(v["cv_roc_auc"]) for v in best.values())
eligible = [f for f in ORDER if float(best[f]["cv_roc_auc"]) >= best_auc - 0.01]
SELECTED = eligible[0]
SELECTED_PARAMS = json.loads(best[SELECTED]["params"])
print(f"best CV ROC-AUC: {best_auc:.3f} | families within 0.01: {eligible}")
print(f"selected (simplest within tolerance): {SELECTED} {SELECTED_PARAMS}")
""")

# ------------------------------------------------------------------------------------------------ 6 test evaluation
md("""
## 6. Held-out test evaluation

Each tuned family is refit on all training blocks and scored once on the held-out test blocks. 95% intervals
resample whole blocks. With only a dozen or so positive test cells, **the intervals are wide**: small differences
between models are not meaningful.
""")

code("""
fitted, test_scores, trows = {}, {}, []
for fam, (make, _) in GRIDS.items():
    params = json.loads(best[fam]["params"])
    m = make(**params).fit(Xtr, ytr); fitted[fam] = m
    p = m.predict_proba(Xte)[:, 1]; test_scores[fam] = p
    mt, pm = metrics(yte, p), prob_metrics(yte, p)
    lo, hi = block_bootstrap(yte, p, gte, roc_auc_score, n=500)
    trows.append({"model": fam + ("  <- selected" if fam == SELECTED else ""), **{k: round(v, 3) for k, v in {**mt, **pm}.items()},
                  "roc_auc 95% CI": f"{lo:.2f}-{hi:.2f}"})
test_table = pd.DataFrame(trows).set_index("model")
display(Markdown("**Models on held-out spatial blocks**")); display(test_table)
display(Markdown("**Baselines on the same blocks**")); display(baseline_table)
""")

code("""
sel_p = test_scores[SELECTED]
fig, axes = plt.subplots(1, 3, figsize=(15, 4.6))
curves = {SELECTED + " (selected)": sel_p, "hand-weighted demand index": baseline_scores["hand-weighted demand index"],
          "built-up share only": baseline_scores["built-up share only"], "population only": baseline_scores["population density only"]}
for name, s in curves.items():
    f, t, _ = roc_curve(yte, s); axes[0].plot(f, t, label=f"{name} (AUC {roc_auc_score(yte, s):.2f})")
    pr, rc, _ = precision_recall_curve(yte, s); axes[1].plot(rc, pr, label=f"{name} (AP {average_precision_score(yte, s):.2f})")
axes[0].plot([0, 1], [0, 1], "k:", lw=1); axes[0].set_title("ROC (held-out blocks)"); axes[0].set_xlabel("false positive rate"); axes[0].set_ylabel("true positive rate"); axes[0].legend(fontsize=7)
axes[1].axhline(yte.mean(), color="k", ls=":", lw=1); axes[1].set_title("Precision-recall"); axes[1].set_xlabel("recall"); axes[1].set_ylabel("precision"); axes[1].legend(fontsize=7)
# calibration: predicted probability vs observed share, by quantile bin
bins = pd.qcut(pd.Series(sel_p).rank(method="first"), 5, labels=False)
cal = pd.DataFrame({"pred": sel_p, "obs": yte.to_numpy(), "bin": bins}).groupby("bin").mean()
axes[2].plot(cal.pred, cal.obs, "o-", color="#1f3a5f"); axes[2].plot([0, cal.max().max()], [0, cal.max().max()], "k:", lw=1)
axes[2].set_title("Calibration (quintiles)"); axes[2].set_xlabel("mean predicted probability"); axes[2].set_ylabel("observed share with outlet")
plt.tight_layout(); plt.savefig(FIGS / "evaluation.png", dpi=110); plt.show()
cal.round(3)
""")

code("""
# What drives the selected model? Permutation importance on the held-out blocks (drop in ROC-AUC when shuffled)
pi = permutation_importance(fitted[SELECTED], Xte, yte, scoring="roc_auc", n_repeats=30, random_state=SEED)
imp = pd.DataFrame({"feature": FEATURES, "auc_drop": pi.importances_mean, "sd": pi.importances_std}).sort_values("auc_drop", ascending=False)
display(imp.round(4).set_index("feature"))
if SELECTED == "logistic regression":
    lr = fitted[SELECTED][-1]
    display(pd.Series(lr.coef_[0], index=FEATURES, name="standardised coefficient").round(3).to_frame())
fig, ax = plt.subplots(figsize=(6, 3.2)); ax.barh(imp.feature[::-1], imp.auc_drop[::-1], xerr=imp.sd[::-1], color="#1f3a5f")
ax.set_xlabel("ROC-AUC drop when shuffled (held-out blocks)"); plt.tight_layout(); plt.savefig(FIGS / "importance.png", dpi=110); plt.show()
""")

md("""
### Does the validation design matter on this dataset?

Many site-selection studies split cells at random. As a check, the two tuned families are scored on **all** cells with
(a) 5-fold spatial-block cross-validation and (b) repeated random stratified 5-fold cross-validation (10 repeats).
The gap is the *optimism* a random split would add. It is stored in the metrics file.
""")

code("""
from sklearn.model_selection import RepeatedStratifiedKFold

def cv_scores(make, params, splits):
    aucs, aps = [], []
    for tr, te in splits:
        if y.iloc[te].sum() == 0:
            continue
        p = make(**params).fit(X.iloc[tr], y.iloc[tr]).predict_proba(X.iloc[te])[:, 1]
        aucs.append(roc_auc_score(y.iloc[te], p)); aps.append(average_precision_score(y.iloc[te], p))
    return float(np.mean(aucs)), float(np.mean(aps))

spatial_splits = list(GroupKFold(n_splits=5).split(X, y, groups))
random_splits = list(RepeatedStratifiedKFold(n_splits=5, n_repeats=10, random_state=1).split(X, y))
validation_design_check = {}
for fam in ("logistic regression", "random forest"):
    mk, _ = GRIDS[fam]; prm = json.loads(best[fam]["params"])
    sa, sp_ = cv_scores(mk, prm, spatial_splits); ra, rp = cv_scores(mk, prm, random_splits)
    validation_design_check[fam] = {"spatial_roc_auc": round(sa, 4), "random_roc_auc": round(ra, 4),
                                    "optimism_roc_auc": round(ra - sa, 4), "spatial_pr_auc": round(sp_, 4),
                                    "random_pr_auc": round(rp, 4), "optimism_pr_auc": round(rp - sp_, 4)}
pd.DataFrame(validation_design_check).T
""")

# ------------------------------------------------------------------------------------------------ 7 final fit + save
md("""
## 7. Final model: refit on all data and save to `Models/`

After selection and testing, the chosen family and hyper-parameters are refit on **all** cells (so the deployed model
uses every observation) and exported to **ONNX**, the portable format the website runs in the browser with
`onnxruntime-web`. The exported file is checked against scikit-learn: predictions must agree to numerical precision.
""")

code("""
import onnxruntime as ort
from skl2onnx import convert_sklearn
from skl2onnx.common.data_types import FloatTensorType

make, _ = GRIDS[SELECTED]
final = make(**SELECTED_PARAMS).fit(X, y)

def to_onnx(model, n_features):
    if SELECTED == "xgboost":
        from onnxmltools import convert_xgboost
        from onnxmltools.convert.common.data_types import FloatTensorType as F
        return convert_xgboost(model, initial_types=[("input", F([None, n_features]))], target_opset=15)
    clf = model[-1] if hasattr(model, "steps") else model
    return convert_sklearn(model, initial_types=[("input", FloatTensorType([None, n_features]))],
                           options={id(clf): {"zipmap": False}}, target_opset=15)

onx = to_onnx(final, len(FEATURES))
(MODELS / "qsr_suitability.onnx").write_bytes(onx.SerializeToString())

sess = ort.InferenceSession(str(MODELS / "qsr_suitability.onnx"), providers=["CPUExecutionProvider"])
out_names = [o.name for o in sess.get_outputs()]
raw = sess.run(None, {"input": X.to_numpy(dtype="float32")})
prob_out = raw[out_names.index("probabilities")] if "probabilities" in out_names else raw[1]
onnx_p = np.asarray(prob_out)[:, 1]
sk_p = final.predict_proba(X)[:, 1]
max_diff = float(np.abs(onnx_p - sk_p).max())
print("ONNX outputs:", out_names, "| size:", round((MODELS / "qsr_suitability.onnx").stat().st_size / 1024, 1), "KB")
print(f"max |ONNX - scikit-learn| over {len(X)} cells: {max_diff:.2e}")
assert max_diff < 1e-4, "ONNX export does not match the trained model"
""")

code("""
# Cell-level reference predictions (used by the website's tests, and as a fallback display)
ref = pd.Series(onnx_p, index=df.grid_id.values)
(MODELS / "reference_predictions.json").write_text(json.dumps({k: round(float(v), 6) for k, v in ref.items()}, separators=(",", ":")))

# Feature specification the website must follow exactly
spec = {
    "model_file": "qsr_suitability.onnx", "input_name": "input", "output_name": out_names[1] if len(out_names) > 1 else out_names[0],
    "positive_class_index": 1,
    "features": [
        {"name": "population_density", "source": "cells.population_density"},
        {"name": "commercial_density", "source": "cells.commercial_density"},
        {"name": "residential_density", "source": "cells.residential_density"},
        {"name": "road_density", "source": "cells.road_density"},
        {"name": "education_count", "source": "cells.education_count"},
        {"name": "builtup_share", "source": "cells.builtup_share"},
        {"name": "log_population_density", "transform": "log1p(population_density)"},
    ],
    "target": "grid cell contains at least one QSR competitor (competitor_count > 0)",
    "meaning": "site suitability probability: similarity of a cell to cells that already host a QSR outlet. NOT sales.",
}
(MODELS / "feature_spec.json").write_text(json.dumps(spec, indent=1))

selected_row = test_table.loc[SELECTED + "  <- selected"]
dem_scores = baseline_scores["hand-weighted demand index"]
diff_auc = roc_auc_score(yte, sel_p) - roc_auc_score(yte, dem_scores)
d_lo, d_hi = paired_block_bootstrap_diff(yte, sel_p, dem_scores, gte, roc_auc_score)
diff_ap = average_precision_score(yte, sel_p) - average_precision_score(yte, dem_scores)
a_lo, a_hi = paired_block_bootstrap_diff(yte, sel_p, dem_scores, gte, average_precision_score)
print(f"selected minus demand index: dROC-AUC {diff_auc:+.3f} (95% CI {d_lo:+.3f} to {d_hi:+.3f}); dPR-AUC {diff_ap:+.3f} (95% CI {a_lo:+.3f} to {a_hi:+.3f})")
metrics_out = {
    "created": pd.Timestamp.now(tz="UTC").isoformat(timespec="seconds"),
    "dataset": {"source": meta["source"], "cells": int(len(df)), "places": int(len(pois)), "cells_with_outlet": int(y.sum()),
                "prevalence": round(float(y.mean()), 4)},
    "validation": {"scheme": "spatial blocks of 6x6 cells (3 km); 20% of blocks held out as test; 5-fold spatial CV on the rest",
                   "train_cells": int(len(Xtr)), "test_cells": int(len(Xte)), "test_positives": int(yte.sum()), "seed": SEED},
    "selected_model": SELECTED, "selected_params": SELECTED_PARAMS,
    "selection_rule": "simplest family whose mean CV ROC-AUC is within 0.01 of the best",
    "cv_table": json.loads(tuned.reset_index().to_json(orient="records")),
    "held_out_test": json.loads(test_table.reset_index().to_json(orient="records")),
    "baselines_held_out": json.loads(baseline_table.reset_index().to_json(orient="records")),
    "selected_held_out": {k: (float(v) if not isinstance(v, str) else v) for k, v in selected_row.items()},
    "onnx_parity_max_abs_diff": max_diff,
    "validation_design_check": validation_design_check,
    "vs_demand_index": {"delta_roc_auc": round(float(diff_auc), 4), "delta_roc_auc_ci95": [round(float(d_lo), 4), round(float(d_hi), 4)],
                        "delta_pr_auc": round(float(diff_ap), 4), "delta_pr_auc_ci95": [round(float(a_lo), 4), round(float(a_hi), 4)]},
    "permutation_importance": json.loads(imp.round(5).to_json(orient="records")),
    "versions": {"python": platform.python_version(), "scikit-learn": sklearn.__version__, "xgboost": xgboost.__version__,
                 "onnxruntime": ort.__version__},
}
(MODELS / "qsr_suitability.metrics.json").write_text(json.dumps(metrics_out, indent=1))
print("saved:", *sorted(p.name for p in MODELS.iterdir() if p.is_file()), sep="\\n  ")
""")

# ------------------------------------------------------------------------------------------------ 8 segmentation
md("""
## 8. Second saved model: market segments (K-Means)

The unsupervised market-segmentation model from the backend is trained here too and saved as plain JSON
(scaler + centroids), so the website can assign any cell, or a what-if site, to a segment in the browser.
""")

code("""
SEG_FEATURES = ["population_density", "commercial_density", "competitor_density", "road_density", "residential_density"]
active = df[df[SEG_FEATURES].sum(axis=1) > 0]
scaler = StandardScaler().fit(active[SEG_FEATURES])
Z = scaler.transform(active[SEG_FEATURES])
km = KMeans(n_clusters=4, n_init=10, random_state=SEED).fit(Z)
seg_metrics = {"k": 4, "silhouette": float(silhouette_score(Z, km.labels_)), "davies_bouldin": float(davies_bouldin_score(Z, km.labels_)),
               "inertia": float(km.inertia_), "cells": int(len(active))}

prof = active.assign(segment=km.labels_).groupby("segment")[SEG_FEATURES].mean()
def seg_name(row):
    rank = lambda c: float((prof[c] <= row[c]).mean())
    if rank("population_density") > 0.7 and rank("competitor_density") > 0.7: return "Dense & contested"
    if rank("population_density") > 0.7: return "Dense, under-served"
    if rank("commercial_density") > 0.7: return "Commercial core"
    if rank("population_density") < 0.3 and rank("commercial_density") < 0.3: return "Low activity"
    return "Mixed / emerging"
names = [seg_name(prof.loc[i]) for i in range(4)]
seg_model = {"features": SEG_FEATURES, "mean": scaler.mean_.tolist(), "scale": scaler.scale_.tolist(),
             "centroids": km.cluster_centers_.tolist(), "names": names, "metrics": seg_metrics, "seed": SEED,
             "profile": json.loads(prof.round(3).reset_index().to_json(orient="records"))}
(MODELS / "kmeans_segments.json").write_text(json.dumps(seg_model, indent=1))
display(pd.DataFrame({"segment": range(4), "name": names, "cells": np.bincount(km.labels_, minlength=4)}).set_index("segment"))
print({k: round(v, 3) if isinstance(v, float) else v for k, v in seg_metrics.items()})
""")

# ------------------------------------------------------------------------------------------------ 9 model card + summary
md("""
## 9. How good is the model?

The cell below writes the model card from the measured numbers, so the statements cannot drift from the results.
""")

code("""
sel = metrics_out["selected_held_out"]
dem = baseline_table.loc["hand-weighted demand index"]
bu = baseline_table.loc["built-up share only"]
vd = metrics_out["vs_demand_index"]
beats = vd["delta_roc_auc_ci95"][0] > 0   # the paired 95% interval must exclude zero
verdict = (f"The learned model is **better** than the simple demand index on the held-out blocks (paired ROC-AUC difference {vd['delta_roc_auc']:+.3f}, 95% CI {vd['delta_roc_auc_ci95'][0]:+.3f} to {vd['delta_roc_auc_ci95'][1]:+.3f})."
           if beats else
           f"The learned model is **not distinguishable** from the simple hand-weighted demand index on the held-out blocks "
           f"(paired ROC-AUC difference {vd['delta_roc_auc']:+.3f}, 95% CI {vd['delta_roc_auc_ci95'][0]:+.3f} to {vd['delta_roc_auc_ci95'][1]:+.3f}, "
           f"which includes zero). It is useful as a calibrated, reproducible and exportable probability model, "
           f"but it adds no demonstrated ranking power beyond demand.")
card = f'''# Model card: QSR site-suitability model

**Task.** Binary classification of 500 m cells in Bhubaneswar: does the cell contain at least one quick-service-restaurant outlet?
The output probability is a *site suitability* score (similarity to cells that already host an outlet). It is **not** a sales forecast.

**Model.** {SELECTED} {json.dumps(SELECTED_PARAMS)}, exported to ONNX (`qsr_suitability.onnx`, {round((MODELS/"qsr_suitability.onnx").stat().st_size/1024,1)} KB).
Inputs (7): population density, commercial density, residential density, road density, colleges/universities, built-up share, log population density.

**Data.** {meta["source"]}: {len(df)} cells, {len(pois)} places; {int(y.sum())} cells ({y.mean():.1%}) contain an outlet. Real data only.
Sources: OpenStreetMap (ODbL), Overture Maps places (CDLA-Permissive-2.0 / Apache-2.0 / CC0-1.0), WorldPop (CC BY 4.0), ESA WorldCover (CC BY 4.0).

**Validation.** Spatial blocks of 3 km. {int(is_test.sum())} test cells ({int(yte.sum())} positives) held out; 5-fold spatial CV for tuning.

| Held-out result | Value |
|---|---|
| ROC-AUC | {sel["roc_auc"]:.3f} (95% CI {sel["roc_auc 95% CI"]}) |
| PR-AUC (random = {yte.mean():.3f}) | {sel["pr_auc"]:.3f} |
| Recall in top 10% of cells | {sel["recall_at_10pct"]:.2f} |
| Lift in top 10% of cells | {sel["lift_at_10pct"]:.1f}x |
| Brier score / log loss | {sel["brier"]:.3f} / {sel["log_loss"]:.3f} |

Baselines on the same blocks: hand-weighted demand index ROC-AUC {dem["roc_auc"]:.3f}; built-up share only {bu["roc_auc"]:.3f}.

**Verdict.** {verdict}

**Limitations.**
* The target is where outlets *are*, not where they succeed. Existing outlets may be a poor guide to the best sites.
* Outlet records are third-party (Overture/OpenStreetMap) and not field-verified; they can be stale or missing.
* Only {int(yte.sum())} positive test cells: confidence intervals are wide and small model differences are not meaningful.
* Features are coarse (1 km population raster, 10 m annual land cover) and shared across neighbouring cells.
* One city, one point in time. Do not apply to other cities without retraining and validation.

**Intended use.** Screening candidate areas for field verification. Not for revenue forecasts or investment decisions.
'''
(MODELS / "MODEL_CARD.md").write_text(card)
display(Markdown(card))
""")

code("""
display(Markdown("### Artefacts in `Models/`"))
for p in sorted(MODELS.rglob("*")):
    if p.is_file():
        print(f"{p.relative_to(MODELS).as_posix():40s} {p.stat().st_size/1024:9.1f} KB")
""")

nb = nbf.v4.new_notebook()
nb["cells"] = cells
nb["metadata"] = {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
                  "language_info": {"name": "python"}}
client = NotebookClient(nb, timeout=900, kernel_name="python3", resources={"metadata": {"path": str(HERE)}})
client.execute()
out = HERE / "ModelTraining.ipynb"
nbf.write(nb, out)
print("executed and saved", out)
