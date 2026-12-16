"""Build the Bhubaneswar market dataset and print a data-quality summary.

    python scripts/build_dataset.py --source synthetic     # offline demo data
    python scripts/build_dataset.py --source osm           # needs network + data/processed/population.csv
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from api.services.market_service import MarketService  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", choices=["synthetic", "osm"], default="synthetic")
    args = ap.parse_args(argv)
    meta = MarketService().build(args.source, save=True)
    print(json.dumps(meta, indent=2, default=str))
    from core.tracking import log_run
    log_run(f"dataset-{args.source}", params={"cell_size_m": meta["cell_size_m"], "source": meta["source"]},
            metrics={"pois": meta["n_pois"], "cells": meta["n_cells"], "reviews": meta["n_reviews"],
                     **{f"tier_{k}": v for k, v in meta["tier_counts"].items()}})
    if meta.get("synthetic"):
        print("\nNOTE: synthetic demo data. Do not present these scores as real market intelligence.")


if __name__ == "__main__":
    main()
