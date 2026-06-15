"""Stock data endpoints: quote, history, profile, search."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query

from app.core.config import DEFAULT_UNIVERSE
from app.services import stock_data
from app.services.indicators import latest_indicator_snapshot

router = APIRouter(prefix="/api/stocks", tags=["stocks"])


@router.get("/universe")
def universe():
    """Default tickers shown in the UI."""
    return {"tickers": DEFAULT_UNIVERSE}


@router.get("/{ticker}/quote")
def quote(ticker: str):
    try:
        return stock_data.get_quote(ticker)
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=502, detail=str(e))


@router.get("/{ticker}/profile")
def profile(ticker: str):
    try:
        return stock_data.get_profile(ticker)
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=502, detail=str(e))


# Default interval per period — short windows use intraday so a "1D" chart
# actually shows minute bars rather than a single dot.
_DEFAULT_INTERVAL = {
    "1d": "5m",
    "5d": "15m",
    "1mo": "1d",
    "3mo": "1d",
    "6mo": "1d",
    "ytd": "1d",
    "1y": "1d",
    "2y": "1d",
    "5y": "1wk",
    "10y": "1wk",
    "max": "1mo",
}


@router.get("/{ticker}/history")
def history(
    ticker: str,
    period: str = Query("1y", pattern="^(1d|5d|1mo|3mo|6mo|ytd|1y|2y|5y|10y|max)$"),
    interval: str | None = Query(None, pattern="^(1m|5m|15m|30m|1h|1d|1wk|1mo)$"),
):
    iv = interval or _DEFAULT_INTERVAL.get(period, "1d")
    try:
        df = stock_data.get_history(ticker, period=period, interval=iv)
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=404, detail=f"No data for {ticker}: {e}")
    # Indicator snapshot is only meaningful on daily+ data.
    snap = latest_indicator_snapshot(df) if iv in ("1d", "1wk", "1mo") else None
    return {
        "symbol": ticker.upper(),
        "period": period,
        "interval": iv,
        "candles": stock_data.history_to_records(df),
        "indicators": snap,
    }


@router.get("/quotes/batch")
def quotes_batch(symbols: str = Query(..., description="Comma-separated tickers")):
    syms = [s.strip().upper() for s in symbols.split(",") if s.strip()][:25]
    out = []
    for s in syms:
        try:
            out.append(stock_data.get_quote(s))
        except Exception as e:  # noqa: BLE001
            out.append({"symbol": s, "error": str(e)})
    return {"quotes": out}
