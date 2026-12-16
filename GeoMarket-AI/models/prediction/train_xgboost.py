"""Supervised location model (XGBoost) with geographic hold-out validation.

Requires a REAL target such as monthly outlet revenue per grid cell. Do not
train on the weighted score itself and call it a prediction: that only learns
to imitate the hand-written weights.

Usage:
    python -m models.prediction.train_xgboost --csv data/processed/cells_with_target.csv --target outlet_revenue
The CSV needs grid_id, latitude, longitude, the FEATURES and the target column.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.model_selection import GroupKFold
from xgboost import XGBRegressor

from core.config import XGB_MODEL_PATH
from models.evaluation import regression_report

FEATURES = [
    "population_density", "competitor_density", "commercial_density", "road_density",
    "residential_density", "education_count", "customer_sentiment", "infrastructure_growth",
]


def spatial_blocks(df: pd.DataFrame, block_cells: int = 6) -> np.ndarray:
    """Group cells into block_cells x block_cells super-blocks for leakage-free spatial CV."""
    return ((df["row"] // block_cells) * 1000 + (df["col"] // block_cells)).to_numpy()


def train(df: pd.DataFrame, target: str, n_splits: int = 5, seed: int = 42, params: dict | None = None):
    """Return (model fitted on all data, cross-validated metrics)."""
    df = df.dropna(subset=FEATURES + [target]).reset_index(drop=True)
    if len(df) < 20:
        raise ValueError(f"need at least 20 labelled cells, got {len(df)}")
    X, y = df[FEATURES], df[target]
    groups = spatial_blocks(df)
    params = {"n_estimators": 300, "max_depth": 4, "learning_rate": 0.05, "subsample": 0.9,
              "colsample_bytree": 0.9, "random_state": seed, **(params or {})}
    n_splits = min(n_splits, len(np.unique(groups)))
    oof = np.zeros(len(df))
    for tr, te in GroupKFold(n_splits=n_splits).split(X, y, groups):
        m = XGBRegressor(**params).fit(X.iloc[tr], y.iloc[tr])
        oof[te] = m.predict(X.iloc[te])
    metrics = regression_report(y, oof) | {"validation": f"GroupKFold({n_splits}) by spatial block"}
    model = XGBRegressor(**params).fit(X, y)
    return model, metrics


def save(model, metrics: dict, path: Path = XGB_MODEL_PATH):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    model.save_model(str(path))
    path.with_suffix(".metrics.json").write_text(json.dumps(metrics, indent=2))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", required=True)
    ap.add_argument("--target", required=True)
    ap.add_argument("--out", default=str(XGB_MODEL_PATH))
    args = ap.parse_args(argv)
    model, metrics = train(pd.read_csv(args.csv), args.target)
    save(model, metrics, Path(args.out))
    from core.tracking import log_run
    log_run("xgboost-location", params={"target": args.target, "features": FEATURES}, metrics=metrics)
    print(json.dumps(metrics, indent=2))


if __name__ == "__main__":
    main()
