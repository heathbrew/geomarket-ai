from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field, model_validator

from api.services.market_service import get_service

router = APIRouter()


class CellRef(BaseModel):
    grid_id: str | None = None
    lat: float | None = Field(None, ge=-90, le=90)
    lon: float | None = Field(None, ge=-180, le=180)

    @model_validator(mode="after")
    def _need_one(self):
        if self.grid_id is None and (self.lat is None or self.lon is None):
            raise ValueError("provide grid_id or both lat and lon")
        return self


class ClusterRequest(BaseModel):
    method: Literal["dbscan", "hdbscan"] = "dbscan"
    eps_m: float = Field(300.0, gt=10, le=5000)
    min_samples: int = Field(3, ge=2, le=50)


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=500)


@router.post("/clusters")
def clusters(req: ClusterRequest):
    return get_service().competitors(req.method, req.eps_m, req.min_samples)


@router.post("/score")
def score(req: CellRef):
    return get_service().score(grid_id=req.grid_id, lat=req.lat, lon=req.lon)


@router.post("/report")
def report(req: CellRef):
    return get_service().report(grid_id=req.grid_id, lat=req.lat, lon=req.lon)


@router.get("/grid")
def grid(tier: list[str] | None = Query(None), min_score: float = Query(0, ge=0, le=100)):
    """GeoJSON of scored 500 m cells for the globe overlay."""
    return get_service().grid_geojson(tier, min_score)


@router.get("/segments")
def segments(k: int = Query(4, ge=2, le=8)):
    try:
        return get_service().segments(k)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@router.post("/analyst")
def analyst(req: AskRequest):
    return get_service().ask(req.question)
