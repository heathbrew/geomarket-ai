from __future__ import annotations

import pandas as pd
from fastapi import APIRouter
from pydantic import BaseModel, Field

from api.services.market_service import get_service
from models.nlp.ner import extract_entities
from models.nlp.sentiment import complaint_summary

router = APIRouter()


class EntityRequest(BaseModel):
    texts: list[str] = Field(min_length=1, max_length=200)


class SearchRequest(BaseModel):
    query: str = Field(min_length=2, max_length=300)
    k: int = Field(5, ge=1, le=25)


@router.post("/entities")
def entities(req: EntityRequest):
    """Brands, localities, known businesses and prices mentioned in each text."""
    svc = get_service()
    names = svc.pois["name"].dropna().unique().tolist() if svc.pois is not None else []
    return {"results": [{"text": t, "entities": extract_entities(t[:2000], names)} for t in req.texts]}


@router.post("/search")
def search(req: SearchRequest):
    """Semantic search over loaded reviews (Qdrant). 409 when no reviews are loaded."""
    return {"query": req.query, "results": get_service().review_index().search(req.query, req.k)}


class SentimentRequest(BaseModel):
    texts: list[str] = Field(min_length=1, max_length=500)


@router.post("/sentiment")
def sentiment(req: SentimentRequest):
    results = get_service().analyzer.analyse([t[:2000] for t in req.texts])
    df = pd.DataFrame(results).rename(columns={"label": "pred_label"})
    return {"engine": results[0]["engine"], "results": results,
            "aspect_summary": complaint_summary(df).to_dict("records")}
