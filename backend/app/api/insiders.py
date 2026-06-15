"""Corporate insider trading endpoints (Form 4 via openinsider)."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query

from app.services import insider_scraper

router = APIRouter(prefix="/api/insiders", tags=["insiders"])


@router.get("/buys")
def buys(limit: int = Query(50, ge=1, le=100)):
    try:
        return {"trades": insider_scraper.recent_buys(limit=limit)}
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=502, detail=str(e))


@router.get("/sells")
def sells(limit: int = Query(50, ge=1, le=100)):
    try:
        return {"trades": insider_scraper.recent_sells(limit=limit)}
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=502, detail=str(e))


@router.get("/{ticker}")
def by_ticker(ticker: str, limit: int = Query(25, ge=1, le=100)):
    try:
        return {
            "symbol": ticker.upper(),
            "trades": insider_scraper.trades_for_ticker(ticker, limit=limit),
            "score": insider_scraper.smart_money_score(ticker),
        }
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=502, detail=str(e))
