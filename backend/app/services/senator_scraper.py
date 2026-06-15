"""US Senate stock-trading disclosures.

Source: github.com/timothycarambat/senate-stock-watcher-data — a mirror of
disclosures filed on efdsearch.senate.gov. Returns ticker-aggregated buy/sell
counts so we can score 'smart money' bias per symbol.
"""
from __future__ import annotations

import logging
import re
from datetime import datetime, timedelta
from typing import Any

import requests

from app.core.cache import SENATOR_CACHE
from app.core.config import USER_AGENT

log = logging.getLogger(__name__)

SENATE_URL = (
    "https://raw.githubusercontent.com/timothycarambat/"
    "senate-stock-watcher-data/master/aggregate/all_transactions.json"
)

_AMOUNT_MIDPOINTS = {
    "$1,001 - $15,000": 8000,
    "$15,001 - $50,000": 32500,
    "$50,001 - $100,000": 75000,
    "$100,001 - $250,000": 175000,
    "$250,001 - $500,000": 375000,
    "$500,001 - $1,000,000": 750000,
    "$1,000,001 - $5,000,000": 3000000,
    "$5,000,001 - $25,000,000": 15000000,
    "$25,000,001 - $50,000,000": 37500000,
    "Over $50,000,000": 75000000,
}


def _parse_date(s: str) -> datetime | None:
    for fmt in ("%m/%d/%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(s, fmt)
        except (ValueError, TypeError):
            continue
    return None


def _amount_estimate(amount: str) -> float:
    if not amount:
        return 0.0
    if amount in _AMOUNT_MIDPOINTS:
        return float(_AMOUNT_MIDPOINTS[amount])
    nums = re.findall(r"[\d,]+", amount.replace("$", ""))
    if len(nums) >= 2:
        try:
            lo = float(nums[0].replace(",", ""))
            hi = float(nums[1].replace(",", ""))
            return (lo + hi) / 2
        except ValueError:
            return 0.0
    return 0.0


def _classify(tx_type: str) -> str:
    t = (tx_type or "").lower()
    if "purchase" in t or t.startswith("p"):
        return "BUY"
    if "sale" in t or t.startswith("s"):
        return "SELL"
    if "exchange" in t:
        return "EXCHANGE"
    return "OTHER"


def _all_trades() -> list[dict[str, Any]]:
    if "ALL" in SENATOR_CACHE:
        return SENATOR_CACHE["ALL"]
    log.info("Fetching senate trade dataset...")
    r = requests.get(SENATE_URL, headers={"User-Agent": USER_AGENT}, timeout=30)
    r.raise_for_status()
    data = r.json()
    cleaned = []
    for t in data:
        ticker = (t.get("ticker") or "").upper().strip()
        if not ticker or ticker == "N/A" or ticker == "--":
            continue
        d = _parse_date(t.get("transaction_date", ""))
        if not d:
            continue
        cleaned.append(
            {
                "ticker": ticker,
                "date": d.strftime("%Y-%m-%d"),
                "_dt": d,
                "type": _classify(t.get("type", "")),
                "rawType": t.get("type"),
                "owner": t.get("owner"),
                "senator": t.get("senator"),
                "amount": t.get("amount"),
                "amountEstimate": _amount_estimate(t.get("amount", "")),
                "asset": t.get("asset_description"),
                "ptrLink": t.get("ptr_link"),
            }
        )
    cleaned.sort(key=lambda x: x["_dt"], reverse=True)
    SENATOR_CACHE["ALL"] = cleaned
    return cleaned


def trades_for_ticker(ticker: str, limit: int = 25) -> list[dict[str, Any]]:
    sym = ticker.upper()
    out = []
    for t in _all_trades():
        if t["ticker"] == sym:
            entry = {k: v for k, v in t.items() if not k.startswith("_")}
            out.append(entry)
            if len(out) >= limit:
                break
    return out


def recent_trades(limit: int = 50) -> list[dict[str, Any]]:
    out = []
    for t in _all_trades()[:limit]:
        out.append({k: v for k, v in t.items() if not k.startswith("_")})
    return out


def smart_money_score(ticker: str, lookback_days: int = 365) -> dict[str, Any]:
    """Senator buying minus selling over recent window, dollar-weighted."""
    sym = ticker.upper()
    cutoff = datetime.now() - timedelta(days=lookback_days)
    buys = sells = 0
    buy_dollars = sell_dollars = 0.0
    senators = set()
    for t in _all_trades():
        if t["ticker"] != sym or t["_dt"] < cutoff:
            continue
        senators.add(t["senator"])
        amt = t["amountEstimate"]
        if t["type"] == "BUY":
            buys += 1
            buy_dollars += amt
        elif t["type"] == "SELL":
            sells += 1
            sell_dollars += amt
    total_dollars = buy_dollars + sell_dollars
    bias = 0.0 if total_dollars == 0 else (buy_dollars - sell_dollars) / total_dollars
    return {
        "ticker": sym,
        "lookbackDays": lookback_days,
        "buys": buys,
        "sells": sells,
        "buyDollarsEstimate": buy_dollars,
        "sellDollarsEstimate": sell_dollars,
        "uniqueSenators": len(senators),
        "biasScore": bias,  # in [-1, 1]; positive = net buying
    }
