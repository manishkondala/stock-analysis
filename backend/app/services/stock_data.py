"""Stock data fetching via yfinance with caching."""
from __future__ import annotations

import logging
from typing import Any

import pandas as pd
import yfinance as yf

from app.core.cache import HISTORY_CACHE, PRICE_CACHE, PROFILE_CACHE

log = logging.getLogger(__name__)


def get_history(ticker: str, period: str = "2y", interval: str = "1d") -> pd.DataFrame:
    key = f"{ticker.upper()}|{period}|{interval}"
    if key in HISTORY_CACHE:
        return HISTORY_CACHE[key].copy()
    df = yf.Ticker(ticker).history(period=period, interval=interval, auto_adjust=True)
    if df.empty:
        raise ValueError(f"No history returned for {ticker}")
    df = df.rename(columns=str.lower)
    df.index = pd.to_datetime(df.index)
    HISTORY_CACHE[key] = df.copy()
    return df


def get_quote(ticker: str) -> dict[str, Any]:
    key = ticker.upper()
    if key in PRICE_CACHE:
        return PRICE_CACHE[key]
    t = yf.Ticker(ticker)
    fast = getattr(t, "fast_info", {}) or {}
    info: dict[str, Any] = {}
    try:
        info = t.info or {}
    except Exception as e:  # noqa: BLE001
        log.debug("info() failed for %s: %s", ticker, e)

    price = (
        fast.get("last_price")
        or fast.get("lastPrice")
        or info.get("regularMarketPrice")
        or info.get("currentPrice")
    )
    prev = (
        fast.get("previous_close")
        or fast.get("previousClose")
        or info.get("regularMarketPreviousClose")
        or info.get("previousClose")
    )
    change = None
    change_pct = None
    if price is not None and prev:
        change = float(price) - float(prev)
        change_pct = (change / float(prev)) * 100 if prev else None

    quote = {
        "symbol": key,
        "name": info.get("shortName") or info.get("longName") or key,
        "price": float(price) if price is not None else None,
        "previousClose": float(prev) if prev is not None else None,
        "change": change,
        "changePct": change_pct,
        "currency": fast.get("currency") or info.get("currency") or "USD",
        "marketCap": info.get("marketCap"),
        "dayHigh": fast.get("day_high") or info.get("dayHigh"),
        "dayLow": fast.get("day_low") or info.get("dayLow"),
        "volume": fast.get("last_volume") or info.get("regularMarketVolume"),
        "sector": info.get("sector"),
        "industry": info.get("industry"),
    }
    PRICE_CACHE[key] = quote
    return quote


def get_profile(ticker: str) -> dict[str, Any]:
    key = ticker.upper()
    if key in PROFILE_CACHE:
        return PROFILE_CACHE[key]
    t = yf.Ticker(ticker)
    try:
        info = t.info or {}
    except Exception:  # noqa: BLE001
        info = {}
    profile = {
        "symbol": key,
        "name": info.get("shortName") or info.get("longName") or key,
        "sector": info.get("sector"),
        "industry": info.get("industry"),
        "summary": info.get("longBusinessSummary"),
        "website": info.get("website"),
        "country": info.get("country"),
        "employees": info.get("fullTimeEmployees"),
        "marketCap": info.get("marketCap"),
        "trailingPE": info.get("trailingPE"),
        "forwardPE": info.get("forwardPE"),
        "dividendYield": info.get("dividendYield"),
        "beta": info.get("beta"),
        "52wHigh": info.get("fiftyTwoWeekHigh"),
        "52wLow": info.get("fiftyTwoWeekLow"),
    }
    PROFILE_CACHE[key] = profile
    return profile


def history_to_records(df: pd.DataFrame) -> list[dict[str, Any]]:
    out = []
    for idx, row in df.iterrows():
        ts = pd.Timestamp(idx)
        # ISO-8601 with timezone where present; lightweight-charts uses time-as-string.
        date_str = ts.strftime("%Y-%m-%d")
        time_str = ts.strftime("%Y-%m-%dT%H:%M:%S")
        out.append(
            {
                "date": date_str,
                "time": time_str,
                "epoch": int(ts.timestamp()),
                "open": float(row["open"]),
                "high": float(row["high"]),
                "low": float(row["low"]),
                "close": float(row["close"]),
                "volume": int(row["volume"]) if not pd.isna(row["volume"]) else 0,
            }
        )
    return out
