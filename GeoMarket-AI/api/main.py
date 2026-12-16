"""GeoMarket AI FastAPI application.

Run:  uvicorn api.main:app --reload --port 8000
"""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pathlib import Path

from api.routes import data, market, nlp, vision
from api.services.market_service import NotReady, get_service
from core.config import BOOT_SOURCE, PROCESSED_DIR


@asynccontextmanager
async def lifespan(app: FastAPI):
    svc = get_service()
    if svc.cells is None:
        try:
            if BOOT_SOURCE == "synthetic":
                svc.build("synthetic", save=False)  # demo data, only when explicitly requested
            else:
                svc.build("processed")  # the real dataset in data/processed
        except NotReady as exc:
            print(f"[startup] NO DATASET LOADED: {exc}")
            print("[startup] Real data is expected in data/processed. Synthetic demo data is never used "
                  "unless GEOMARKET_BOOT_SOURCE=synthetic is set.")
    if svc.cells is not None:
        kind = "SYNTHETIC DEMO DATA" if svc.meta.get("synthetic") else "real data"
        print(f"[startup] Dataset: {svc.meta.get('source')} ({kind}); {svc.meta.get('n_pois')} POIs, "
              f"{svc.meta.get('n_cells')} cells")
    yield


app = FastAPI(title="GeoMarket AI", version="0.1.0", lifespan=lifespan,
              description="Competitor intelligence & geospatial market-opportunity API for God's Eye View.")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:4173", "http://127.0.0.1:4173", "http://localhost:5173"],
    allow_methods=["GET", "POST"], allow_headers=["*"],
)


@app.exception_handler(NotReady)
async def _not_ready(_: Request, exc: NotReady):
    return JSONResponse(status_code=409, content={"detail": str(exc)})


@app.exception_handler(LookupError)
async def _not_found(_: Request, exc: LookupError):
    return JSONResponse(status_code=404, content={"detail": str(exc.args[0] if exc.args else exc)})


@app.exception_handler(ValueError)
async def _bad_value(_: Request, exc: ValueError):
    return JSONResponse(status_code=422, content={"detail": str(exc)})


@app.get("/api/health", tags=["system"])
def health():
    svc = get_service()
    return {"status": "ok", "dataset_ready": svc.cells is not None, "meta": svc.meta}


STATIC = Path(__file__).parent / "static"
app.mount("/ui", StaticFiles(directory=STATIC, html=True), name="ui")


@app.get("/", include_in_schema=False)
def root():
    return RedirectResponse("/ui/")


app.include_router(data.router, prefix="/api/data", tags=["data"])
app.include_router(vision.router, prefix="/api/vision", tags=["vision"])
app.include_router(nlp.router, prefix="/api/nlp", tags=["nlp"])
app.include_router(market.router, prefix="/api/market", tags=["market"])
