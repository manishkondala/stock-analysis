"""Senator trading disclosure endpoints."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query

from app.services import senator_scraper

router = APIRouter(prefix="/api/senators", tags=["senators"])


@router.get("/recent")
def recent(limit: int = Query(50, ge=1, le=200)):
    try:
        return {"trades": senator_scraper.recent_trades(limit=limit)}
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=502, detail=str(e))


@router.get("/{ticker}")
def by_ticker(ticker: str, limit: int = Query(25, ge=1, le=100)):
    try:
        return {
            "symbol": ticker.upper(),
            "trades": senator_scraper.trades_for_ticker(ticker, limit=limit),
            "score": senator_scraper.smart_money_score(ticker),
        }
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=502, detail=str(e))
