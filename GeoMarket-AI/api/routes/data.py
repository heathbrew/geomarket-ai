from __future__ import annotations

from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel

from api.services.market_service import get_service

router = APIRouter()


class CollectRequest(BaseModel):
    source: Literal["synthetic", "osm", "processed"] = "processed"  # real data; synthetic must be asked for


@router.post("/collect")
def collect(req: CollectRequest):
    """(Re)build the dataset. `osm` queries Overpass (network, can take minutes)
    and needs data/processed/population.csv. `synthetic` is demo data only."""
    # Synthetic demo data is never written to disk, so it can not overwrite the real dataset.
    meta = get_service().build(req.source, save=req.source != "synthetic")
    return {"status": "built", "meta": meta}


@router.get("/status")
def status():
    svc = get_service()
    return {"ready": svc.cells is not None, **svc.meta}
