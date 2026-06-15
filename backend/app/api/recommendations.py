"""Buy-recommendation endpoints."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query

from app.services import recommendations

router = APIRouter(prefix="/api/recommend", tags=["recommendations"])


@router.get("/top")
def top(limit: int = Query(10, ge=1, le=30)):
    try:
        return {"recommendations": recommendations.top_recommendations(limit=limit)}
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/{ticker}")
def detail(
    ticker: str,
    horizon: int = Query(5, ge=1, le=20),
    forecastDays: int = Query(30, ge=1, le=90),
    includeAlt: bool = Query(True),
):
    try:
        return recommendations.score_ticker(
            ticker, horizon=horizon, forecast_days=forecastDays, include_alt=includeAlt
        )
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=str(e))
