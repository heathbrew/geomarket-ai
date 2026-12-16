"""Experiment tracking: MLflow when installed and configured, else a JSON-lines log.

    log_run("xgboost-location", params={...}, metrics={...})
Set MLFLOW_TRACKING_URI to send runs to an MLflow server (see the `tracking`
profile in deployment/docker-compose.yml).
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path

from core.config import MODEL_DIR


def _flat(d: dict) -> dict:
    out = {}
    for k, v in d.items():
        if isinstance(v, (int, float, str, bool)) or v is None:
            out[k] = v
        else:
            out[k] = json.dumps(v, default=str)
    return out


def log_run(name: str, params: dict | None = None, metrics: dict | None = None, tags: dict | None = None) -> dict:
    """Record one run; returns {'backend': 'mlflow'|'jsonl', 'where': ...}."""
    params, metrics, tags = params or {}, metrics or {}, tags or {}
    numeric = {k: float(v) for k, v in metrics.items() if isinstance(v, (int, float)) and not isinstance(v, bool)}
    if os.getenv("MLFLOW_TRACKING_URI"):
        try:
            import mlflow
            mlflow.set_experiment("geomarket-ai")
            with mlflow.start_run(run_name=name):
                mlflow.log_params({k: str(v)[:250] for k, v in _flat(params).items()})
                mlflow.log_metrics(numeric)
                if tags:
                    mlflow.set_tags({k: str(v) for k, v in tags.items()})
            return {"backend": "mlflow", "where": os.environ["MLFLOW_TRACKING_URI"]}
        except Exception as exc:  # fall through to the file log, and say so
            print(f"[tracking] MLflow unavailable ({exc}); writing JSON-lines log")
    path = Path(os.getenv("GEOMARKET_RUN_LOG", MODEL_DIR / "runs.jsonl"))
    path.parent.mkdir(parents=True, exist_ok=True)
    record = {"time": datetime.now(timezone.utc).isoformat(), "name": name, "params": _flat(params),
              "metrics": numeric, "tags": tags}
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record) + "\n")
    return {"backend": "jsonl", "where": str(path)}
