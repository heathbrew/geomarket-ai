"""Inference for the supervised location model (if a trained artifact exists)."""
from __future__ import annotations

from pathlib import Path

import pandas as pd
from xgboost import XGBRegressor

from core.config import XGB_MODEL_PATH
from models.prediction.train_xgboost import FEATURES


def available(path: Path = XGB_MODEL_PATH) -> bool:
    return Path(path).exists()


def predict(cells: pd.DataFrame, path: Path = XGB_MODEL_PATH) -> pd.Series:
    if not available(path):
        raise FileNotFoundError(
            f"No trained model at {path}. Train one with models.prediction.train_xgboost "
            "once validated outlet-performance data is available.")
    model = XGBRegressor()
    model.load_model(str(path))
    return pd.Series(model.predict(cells[FEATURES]), index=cells.index, name="predicted_performance")
