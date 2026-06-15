"""Prediction + ML analysis endpoints."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query

from app.services import ml_engine

router = APIRouter(prefix="/api/predict", tags=["predictions"])


@router.get("/{ticker}")
def predict(
    ticker: str,
    horizon: int = Query(5, ge=1, le=20),
    forecastDays: int = Query(30, ge=1, le=90),
):
    try:
        return ml_engine.analyze(
            ticker, horizon=horizon, forecast_days=forecastDays
        )
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=str(e))
