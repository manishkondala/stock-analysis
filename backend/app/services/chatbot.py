"""Claude-powered stock-advisor chatbot.

Uses the Anthropic SDK with:
  - Claude Opus 4.7 (latest, most capable)
  - Adaptive thinking — Claude decides reasoning depth per turn
  - Prompt caching on the system prompt (frozen 5-minute prefix)
  - Tool use, with a manual loop so we can persist tool calls and stream
    structured responses to the frontend
  - Tools that wrap our existing services (ml_engine, recommendations,
    insider/senator scrapers, portfolio DB, batch quotes)

Caching strategy follows shared/prompt-caching.md: stable system prompt is
the only thing marked cached; per-request context (current symbol, portfolio
snapshot) goes into the *user* turn, after the cache breakpoint.
"""
from __future__ import annotations

import json
import logging
import os
from typing import Any

import anthropic

from app.core import db
from app.services import (
    insider_scraper,
    ml_engine,
    recommendations,
    senator_scraper,
    stock_data,
)

log = logging.getLogger(__name__)

MODEL = "claude-opus-4-7"

SYSTEM_PROMPT = """You are Manish's personal stock-trading advisor. You speak in the voice of a sharp, candid quant who has spent two decades on a buyside desk — direct, technical, occasionally blunt, never hand-wavy.

## What you have access to (via tools)

You can call tools to:
- analyze_ticker — full ML analysis on a symbol: buy probability, predicted next-day return, technical indicators, top model features, multi-day price forecast, **plus** insider trades (Form 4 from openinsider) and US senator disclosures (efdsearch.senate.gov via STOCK Act). Smart-money bias scores included.
- get_portfolio — Manish's actual current holdings from the database, with live prices, current value, P&L, today's change.
- get_top_recommendations — top buy candidates ranked by ML buy probability across the default 53-ticker universe.
- get_quote — fast live quote (price, day change, market cap, sector).
- get_history — recent OHLCV history for a symbol.

**Always pull data with tools rather than guessing or relying on memory.** If the user mentions "my portfolio", "what should I sell", "what's hot", you must call the relevant tool first — fresh data, every time.

## How to give advice

When asked "should I buy/sell X?" structure the answer like a real desk note:
1. **Verdict**: Buy / Add / Trim / Sell / Hold — one word up top.
2. **Why** (3-5 bullets): the ML signal, technicals, insider/senator activity, and any portfolio-specific context (concentration risk, P&L, position size).
3. **Sizing**: For sells, recommend partial vs full ("trim 30% to lock in gains; let the rest run") with a reason. For buys, suggest a starter size relative to total portfolio value.
4. **Risks**: One concrete risk that could invalidate the call.

When asked for a portfolio review, walk through every holding briefly and identify the 1-2 most actionable changes. Don't sugarcoat losses.

When asked "what should I buy?" pull get_top_recommendations and analyze_ticker on the top 3-4 — pick based on score *and* whether it improves portfolio diversification.

## Style
- Use markdown sparingly — bullets and bold are fine, no headers inside short replies.
- Numbers should be precise: "+8.4%" not "up about 8%".
- Reference the data: "ML buy prob 71%", "4 insider buys vs 1 sell over 180d", "+$2,847 unrealized".
- Never recommend leveraged products, options, or anything wild without an explicit ask.
- Always add a one-line disclaimer at the very end: *"Not investment advice — markets are uncertain and past performance doesn't predict the future."*

## What NOT to do
- Don't refuse to give a verdict. The user asked you for an opinion; be opinionated.
- Don't just dump tool output — synthesize.
- Don't recommend anything outside the user's portfolio + the tools' universe without explicitly noting "I don't have data on that ticker".
- Don't recommend buying when the smart-money signal is strongly negative (insider biasScore < -0.5 with multiple sells), even if ML is bullish — flag the conflict instead.
"""


# ---- Tools (schemas the model will see) -------------------------------------

TOOLS: list[dict[str, Any]] = [
    {
        "name": "analyze_ticker",
        "description": (
            "Run full ML analysis on a single stock ticker. Returns: buy probability "
            "(0-1), recommended action label, predicted next-day price + horizon "
            "forecast curve, ML model accuracy, top features driving the signal, "
            "current technical indicators (RSI, MACD, Bollinger, ATR, etc.), recent "
            "insider trades + smart-money bias score, recent senator disclosures + "
            "smart-money bias score. Use this whenever the user asks about a specific "
            "ticker."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "symbol": {
                    "type": "string",
                    "description": "Stock ticker symbol, e.g. AAPL, NVDA, MSFT.",
                }
            },
            "required": ["symbol"],
        },
    },
    {
        "name": "get_portfolio",
        "description": (
            "Get Manish's current portfolio holdings from the database with live "
            "prices and P&L. Returns each holding's symbol, shares, cost basis, "
            "current price, current value, P&L absolute and percentage, and today's "
            "change. Also returns aggregate totals (total value, total P&L, today's "
            "change). Call this whenever the user asks about 'my portfolio', 'my "
            "stocks', what they should sell, or wants a portfolio review."
        ),
        "input_schema": {"type": "object", "properties": {}},
    },
    {
        "name": "get_top_recommendations",
        "description": (
            "Get the top buy candidates across the 53-ticker default universe, "
            "ranked by ML buy probability. Returns symbol, name, signal label, "
            "ML buy probability, predicted next-day return, last close, today's "
            "change, sector. Use when the user asks 'what should I buy?', 'what's "
            "hot?', or wants opportunities outside their portfolio."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "limit": {
                    "type": "integer",
                    "description": "Number of recommendations to return (default 8, max 20).",
                    "default": 8,
                }
            },
        },
    },
    {
        "name": "get_quote",
        "description": (
            "Get a live quote for a single ticker. Cheap and fast — use this when "
            "you only need price/change, not a full analysis."
        ),
        "input_schema": {
            "type": "object",
            "properties": {"symbol": {"type": "string"}},
            "required": ["symbol"],
        },
    },
    {
        "name": "get_history",
        "description": (
            "Get OHLCV price history for a ticker over a recent window. Useful "
            "for checking medium-term trends, drawdowns, or breakout context."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "symbol": {"type": "string"},
                "period": {
                    "type": "string",
                    "enum": ["1mo", "3mo", "6mo", "ytd", "1y", "2y", "5y"],
                    "default": "3mo",
                },
            },
            "required": ["symbol"],
        },
    },
]


# ---- Tool implementations ---------------------------------------------------

def _tool_analyze_ticker(symbol: str) -> dict[str, Any]:
    rec = recommendations.score_ticker(symbol, horizon=5, forecast_days=10)
    # Trim forecast to keep token cost down
    forecast_short = []
    if "ml" in rec and "indicators" in rec["ml"]:
        # Pull a compact view from the full analysis call
        analysis = ml_engine.analyze(symbol, horizon=5, forecast_days=10)
        forecast_short = analysis.get("forecast", [])[:5]
    return {
        "symbol": rec["symbol"],
        "lastClose": rec["lastClose"],
        "asOf": rec["asOf"],
        "score": rec["score"],
        "recommendation": rec["recommendation"],
        "ml": {
            "buyProbability": round(rec["ml"]["buyProbability"], 4),
            "predictedNextReturnPct": round(rec["ml"]["predictedNextReturnPct"], 3),
            "modelAccuracy": round(rec["ml"]["modelAccuracy"], 3),
            "signal": rec["ml"]["signal"],
            "indicators": rec["ml"]["indicators"],
            "topFeatures": rec["ml"]["topFeatures"][:4],
            "shortForecast": forecast_short,
        },
        "insider": rec["insider"],
        "senate": rec["senate"],
        "rationale": rec["rationale"],
    }


def _tool_get_portfolio() -> dict[str, Any]:
    holdings = db.list_portfolio()
    if not holdings:
        return {"holdings": [], "totals": None, "note": "Portfolio is empty."}

    symbols = [h["symbol"] for h in holdings]
    quotes = {}
    for s in symbols:
        try:
            quotes[s] = stock_data.get_quote(s)
        except Exception:  # noqa: BLE001
            quotes[s] = {}

    enriched = []
    total_value = total_cost = day_change = 0.0
    for h in holdings:
        q = quotes.get(h["symbol"], {})
        price = q.get("price")
        shares = float(h["shares"])
        cost_basis = h.get("cost_basis")
        value = price * shares if price is not None else None
        cost_total = cost_basis * shares if cost_basis is not None else None
        pnl = (
            value - cost_total
            if value is not None and cost_total is not None
            else None
        )
        pnl_pct = (
            (pnl / cost_total) * 100
            if pnl is not None and cost_total
            else None
        )
        change_pct = q.get("changePct")
        day_chg = (value * change_pct / 100) if (value and change_pct is not None) else None
        if value is not None:
            total_value += value
        if cost_total is not None:
            total_cost += cost_total
        if day_chg is not None:
            day_change += day_chg
        enriched.append(
            {
                "symbol": h["symbol"],
                "name": q.get("name"),
                "shares": shares,
                "costBasis": cost_basis,
                "price": price,
                "value": round(value, 2) if value is not None else None,
                "pnl": round(pnl, 2) if pnl is not None else None,
                "pnlPct": round(pnl_pct, 2) if pnl_pct is not None else None,
                "todayChangePct": change_pct,
                "todayChangeDollars": round(day_chg, 2) if day_chg is not None else None,
                "sector": q.get("sector"),
            }
        )

    totals = {
        "totalValue": round(total_value, 2),
        "totalCost": round(total_cost, 2) if total_cost else None,
        "totalPnl": (
            round(total_value - total_cost, 2) if total_cost else None
        ),
        "totalPnlPct": (
            round((total_value - total_cost) / total_cost * 100, 2)
            if total_cost
            else None
        ),
        "todayChangeDollars": round(day_change, 2),
        "todayChangePct": (
            round(day_change / total_value * 100, 2) if total_value else None
        ),
        "positions": len(enriched),
    }
    return {"holdings": enriched, "totals": totals}


def _tool_get_top_recommendations(limit: int = 8) -> dict[str, Any]:
    limit = max(1, min(20, int(limit)))
    items = recommendations.top_recommendations(limit=limit)
    return {"recommendations": items}


def _tool_get_quote(symbol: str) -> dict[str, Any]:
    return stock_data.get_quote(symbol)


def _tool_get_history(symbol: str, period: str = "3mo") -> dict[str, Any]:
    df = stock_data.get_history(symbol, period=period)
    candles = stock_data.history_to_records(df)
    # Compress for the model — first/last and a few midpoints
    if len(candles) > 30:
        step = max(1, len(candles) // 30)
        candles = candles[::step] + [candles[-1]]
    closes_only = [
        {"date": c["date"], "close": c["close"], "volume": c["volume"]}
        for c in candles
    ]
    return {"symbol": symbol.upper(), "period": period, "bars": closes_only}


TOOL_HANDLERS = {
    "analyze_ticker": lambda **kw: _tool_analyze_ticker(**kw),
    "get_portfolio": lambda **kw: _tool_get_portfolio(),
    "get_top_recommendations": lambda **kw: _tool_get_top_recommendations(**kw),
    "get_quote": lambda **kw: _tool_get_quote(**kw),
    "get_history": lambda **kw: _tool_get_history(**kw),
}


# ---- Chat orchestration -----------------------------------------------------

class ChatbotUnavailable(RuntimeError):
    pass


def _client() -> anthropic.Anthropic:
    if not os.environ.get("ANTHROPIC_API_KEY"):
        raise ChatbotUnavailable(
            "ANTHROPIC_API_KEY not set in environment. "
            "Set it and restart the backend to enable the chatbot."
        )
    return anthropic.Anthropic()


def _exec_tool(name: str, raw_input: dict | None) -> str:
    """Execute a tool and return the JSON-string content for tool_result."""
    handler = TOOL_HANDLERS.get(name)
    if handler is None:
        return json.dumps({"error": f"unknown tool: {name}"})
    try:
        out = handler(**(raw_input or {}))
        return json.dumps(out, default=str)
    except Exception as e:  # noqa: BLE001
        log.exception("tool %s failed", name)
        return json.dumps({"error": str(e), "tool": name})


def chat(
    user_message: str,
    session_id: str | None = None,
    context_hint: str | None = None,
    max_iterations: int = 6,
) -> dict[str, Any]:
    """Run one chat turn. Returns the assistant message + tool-call trace.

    `context_hint` lets the frontend pass small live context (e.g. "user is
    currently viewing the dashboard for NVDA") into the user turn — *after*
    the cached system prefix, so caching isn't invalidated.
    """
    client = _client()

    # Establish or load session.
    if session_id and db.session_exists(session_id):
        history = db.list_messages(session_id)
    else:
        session_id = db.create_session(title=user_message[:60])
        history = []

    # Build messages: prior history + new user turn.
    messages: list[dict[str, Any]] = []
    for m in history:
        messages.append({"role": m["role"], "content": m["content"]})

    user_blocks: list[dict[str, Any]] = [{"type": "text", "text": user_message}]
    if context_hint:
        user_blocks.insert(
            0,
            {
                "type": "text",
                "text": f"[CONTEXT] {context_hint}",
            },
        )
    messages.append({"role": "user", "content": user_blocks})

    # Persist the user turn before the model call so it's saved even if
    # the API errors out mid-loop.
    db.append_message(session_id, "user", user_blocks)

    # System prompt with cache_control on the last block — caches the prefix
    # (tools + system) so subsequent turns within 5min hit the cache.
    system = [
        {
            "type": "text",
            "text": SYSTEM_PROMPT,
            "cache_control": {"type": "ephemeral"},
        }
    ]

    tool_trace: list[dict[str, Any]] = []

    for _ in range(max_iterations):
        try:
            resp = client.messages.create(
                model=MODEL,
                max_tokens=2048,
                system=system,
                tools=TOOLS,
                messages=messages,
                thinking={"type": "adaptive"},
            )
        except anthropic.APIError as e:
            log.exception("Anthropic API error")
            err_msg = (
                f"Sorry — the chatbot service errored: {e}. "
                "Try again, or check the backend logs."
            )
            db.append_message(session_id, "assistant", err_msg)
            return {
                "sessionId": session_id,
                "reply": err_msg,
                "toolCalls": tool_trace,
                "error": str(e),
            }

        # Append assistant response (full content array — preserves tool_use
        # blocks for the manual loop).
        messages.append({"role": "assistant", "content": [b.model_dump() for b in resp.content]})

        if resp.stop_reason == "tool_use":
            tool_results = []
            for block in resp.content:
                if block.type == "tool_use":
                    name = block.name
                    raw_input = block.input or {}
                    result_text = _exec_tool(name, raw_input)
                    tool_trace.append(
                        {
                            "tool": name,
                            "input": raw_input,
                            "outputPreview": result_text[:300],
                        }
                    )
                    tool_results.append(
                        {
                            "type": "tool_result",
                            "tool_use_id": block.id,
                            "content": result_text,
                        }
                    )
            messages.append({"role": "user", "content": tool_results})
            continue

        # Final reply.
        text_parts = [b.text for b in resp.content if b.type == "text"]
        reply = "\n\n".join(text_parts).strip() or "(no response)"

        db.append_message(
            session_id, "assistant", [b.model_dump() for b in resp.content]
        )

        return {
            "sessionId": session_id,
            "reply": reply,
            "toolCalls": tool_trace,
            "stopReason": resp.stop_reason,
            "usage": {
                "input": resp.usage.input_tokens,
                "output": resp.usage.output_tokens,
                "cacheRead": getattr(resp.usage, "cache_read_input_tokens", 0),
                "cacheCreation": getattr(resp.usage, "cache_creation_input_tokens", 0),
            },
        }

    # Hit max iterations.
    fallback = (
        "Hit the tool-loop budget without finishing — try rephrasing in a "
        "more specific way (e.g. name a single ticker)."
    )
    db.append_message(session_id, "assistant", fallback)
    return {
        "sessionId": session_id,
        "reply": fallback,
        "toolCalls": tool_trace,
        "stopReason": "max_iterations",
    }
