"""Insider (corporate exec / 10% holder) trade scraping via openinsider.com.

openinsider serves clean HTML tables with class="tinytable" — we parse rows
into structured records. Covers Form 4 filings within last ~30 days by default.
"""
from __future__ import annotations

import logging
import re
from datetime import datetime, timedelta
from typing import Any

import requests
from bs4 import BeautifulSoup

from app.core.cache import INSIDER_CACHE
from app.core.config import USER_AGENT

log = logging.getLogger(__name__)

OI_BASE = "http://openinsider.com"


def _parse_money(s: str) -> float:
    s = (s or "").replace("$", "").replace(",", "").replace("+", "").strip()
    if not s:
        return 0.0
    try:
        return float(s)
    except ValueError:
        return 0.0


def _parse_int(s: str) -> int:
    s = re.sub(r"[^\d-]", "", s or "")
    try:
        return int(s)
    except ValueError:
        return 0


def _parse_pct(s: str) -> float | None:
    s = (s or "").replace("%", "").replace("+", "").replace(",", "").strip()
    if not s or s in {"-", "N/A"}:
        return None
    try:
        return float(s)
    except ValueError:
        return None


def _trade_kind(s: str) -> str:
    s = (s or "").lower()
    if "purchase" in s or s.startswith("p"):
        return "BUY"
    if "sale" in s or s.startswith("s"):
        return "SELL"
    return "OTHER"


_HEADER_ALIASES = {
    "filing\xa0date": "filingDate",
    "filing date": "filingDate",
    "trade\xa0date": "tradeDate",
    "trade date": "tradeDate",
    "ticker": "ticker",
    "company\xa0name": "company",
    "company name": "company",
    "insider\xa0name": "insider",
    "insider name": "insider",
    "title": "title",
    "trade\xa0type": "tradeType",
    "trade type": "tradeType",
    "price": "price",
    "qty": "qty",
    "owned": "owned",
    "δown": "ownChangePct",
    "value": "value",
    "1d": "ret1d",
    "1w": "ret1w",
    "1m": "ret1m",
    "6m": "ret6m",
}


def _scrape_table(url: str) -> list[dict[str, Any]]:
    log.info("Fetching insider page: %s", url)
    r = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=20)
    r.raise_for_status()
    soup = BeautifulSoup(r.text, "lxml")
    table = soup.find("table", class_="tinytable")
    if not table:
        return []

    # Map column index → semantic key based on the actual header row.
    headers = [
        th.get_text(strip=True).lower() for th in table.find_all("th")
    ]
    col_map = {i: _HEADER_ALIASES.get(h) for i, h in enumerate(headers)}

    out: list[dict[str, Any]] = []
    for tr in table.find_all("tr")[1:]:
        cells = [td.get_text(strip=True) for td in tr.find_all("td")]
        if len(cells) < 8:
            continue
        rec: dict[str, Any] = {}
        for i, key in col_map.items():
            if not key or i >= len(cells):
                continue
            rec[key] = cells[i]

        if not rec.get("ticker"):
            continue

        rec["ticker"] = rec["ticker"].upper()
        rec["tradeKind"] = _trade_kind(rec.get("tradeType", ""))
        rec["price"] = _parse_money(rec.get("price", ""))
        rec["qty"] = _parse_int(rec.get("qty", ""))
        rec["owned"] = _parse_int(rec.get("owned", ""))
        rec["ownChangePct"] = _parse_pct(rec.get("ownChangePct", ""))
        rec["value"] = _parse_money(rec.get("value", ""))
        for k in ("ret1d", "ret1w", "ret1m", "ret6m"):
            rec[k] = _parse_pct(rec.get(k, ""))
        rec.setdefault("company", "")
        rec.setdefault("insider", "")
        rec.setdefault("title", "")
        rec.setdefault("tradeType", "")
        out.append(rec)
    return out


def recent_buys(limit: int = 50) -> list[dict[str, Any]]:
    key = f"buys|{limit}"
    if key in INSIDER_CACHE:
        return INSIDER_CACHE[key]
    rows = _scrape_table(f"{OI_BASE}/insider-purchases-25k")[:limit]
    INSIDER_CACHE[key] = rows
    return rows


def recent_sells(limit: int = 50) -> list[dict[str, Any]]:
    key = f"sells|{limit}"
    if key in INSIDER_CACHE:
        return INSIDER_CACHE[key]
    # /top-insider-sales-of-the-month gives the biggest dollar sales.
    rows = _scrape_table(f"{OI_BASE}/top-insider-sales-of-the-month")[:limit]
    INSIDER_CACHE[key] = rows
    return rows


def trades_for_ticker(ticker: str, limit: int = 25) -> list[dict[str, Any]]:
    sym = ticker.upper()
    key = f"sym|{sym}|{limit}"
    if key in INSIDER_CACHE:
        return INSIDER_CACHE[key]
    rows = _scrape_table(f"{OI_BASE}/screener?s={sym}")[:limit]
    INSIDER_CACHE[key] = rows
    return rows


def _parse_filing(d: str) -> datetime | None:
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
        try:
            return datetime.strptime(d, fmt)
        except (ValueError, TypeError):
            continue
    return None


def smart_money_score(ticker: str, lookback_days: int = 180) -> dict[str, Any]:
    """Insider buying minus selling, dollar-weighted, recent window only."""
    sym = ticker.upper()
    cutoff = datetime.now() - timedelta(days=lookback_days)
    buy_dollars = sell_dollars = 0.0
    buys = sells = 0
    insiders = set()
    for t in trades_for_ticker(ticker, limit=50):
        d = _parse_filing(t["filingDate"]) or _parse_filing(t["tradeDate"])
        if not d or d < cutoff:
            continue
        insiders.add(t["insider"])
        if t["tradeKind"] == "BUY":
            buys += 1
            buy_dollars += abs(t["value"])
        elif t["tradeKind"] == "SELL":
            sells += 1
            sell_dollars += abs(t["value"])
    total = buy_dollars + sell_dollars
    bias = 0.0 if total == 0 else (buy_dollars - sell_dollars) / total
    return {
        "ticker": sym,
        "lookbackDays": lookback_days,
        "buys": buys,
        "sells": sells,
        "buyDollarsEstimate": buy_dollars,
        "sellDollarsEstimate": sell_dollars,
        "uniqueInsiders": len(insiders),
        "biasScore": bias,  # in [-1, 1]
    }
