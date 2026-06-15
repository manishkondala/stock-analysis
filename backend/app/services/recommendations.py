"""Recommendation engine: fuses the ML buy-probability with senator/insider
smart-money bias to produce a final ranked recommendation per ticker.

Scoring (in [0, 100]):
  base    = ml.buyProbability  (0..1)
  insider = insider.biasScore  (-1..1) — recent corporate insiders
  senate  = senator.biasScore  (-1..1) — congressional disclosures
  final   = 100 * (0.65 * base + 0.20 * normalize(insider) + 0.15 * normalize(senate))

We weight ML highest because it sees daily features. Insider gets the next
biggest weight (recent execs/10% holders are the freshest informed signal).
Senate is third — disclosures are slower but persistently predictive.
"""
from __future__ import annotations

import logging
from typing import Any

from app.core.config import DEFAULT_UNIVERSE
from app.services import insider_scraper, ml_engine, senator_scraper, stock_data

log = logging.getLogger(__name__)


def _normalize(b: float) -> float:
    """Map bias [-1, 1] → [0, 1]."""
    return (b + 1) / 2


def _label(score: float) -> str:
    if score >= 70:
        return "STRONG_BUY"
    if score >= 58:
        return "BUY"
    if score >= 45:
        return "HOLD"
    if score >= 30:
        return "SELL"
    return "STRONG_SELL"


def score_ticker(
    ticker: str,
    horizon: int = 5,
    forecast_days: int = 30,
    include_alt: bool = True,
) -> dict[str, Any]:
    sym = ticker.upper()
    ml = ml_engine.analyze(sym, horizon=horizon, forecast_days=forecast_days)

    insider_data = {"biasScore": 0.0, "buys": 0, "sells": 0}
    senate_data = {"biasScore": 0.0, "buys": 0, "sells": 0}
    if include_alt:
        try:
            insider_data = insider_scraper.smart_money_score(sym)
        except Exception as e:  # noqa: BLE001
            log.warning("insider score failed for %s: %s", sym, e)
        try:
            senate_data = senator_scraper.smart_money_score(sym)
        except Exception as e:  # noqa: BLE001
            log.warning("senate score failed for %s: %s", sym, e)

    base = ml["buyProbability"]
    final = 100 * (
        0.65 * base
        + 0.20 * _normalize(insider_data["biasScore"])
        + 0.15 * _normalize(senate_data["biasScore"])
    )

    rationale = []
    if base >= 0.6:
        rationale.append(f"ML model favors upside ({int(base*100)}% buy probability)")
    elif base <= 0.4:
        rationale.append(f"ML model favors downside ({int(base*100)}% buy probability)")
    else:
        rationale.append("ML model is neutral on direction")

    if insider_data["buys"] > 0 or insider_data["sells"] > 0:
        ib = insider_data["biasScore"]
        if ib > 0.3:
            rationale.append(
                f"Insiders net buying ({insider_data['buys']} buys vs {insider_data['sells']} sells)"
            )
        elif ib < -0.3:
            rationale.append(
                f"Insiders net selling ({insider_data['sells']} sells vs {insider_data['buys']} buys)"
            )

    if senate_data["buys"] > 0 or senate_data["sells"] > 0:
        sb = senate_data["biasScore"]
        if sb > 0.3:
            rationale.append(
                f"Senators net buying ({senate_data['buys']} buys vs {senate_data['sells']} sells)"
            )
        elif sb < -0.3:
            rationale.append(
                f"Senators net selling ({senate_data['sells']} sells vs {senate_data['buys']} buys)"
            )

    return {
        "symbol": sym,
        "score": round(final, 2),
        "recommendation": _label(final),
        "ml": {
            "buyProbability": ml["buyProbability"],
            "predictedNextClose": ml["predictedNextClose"],
            "predictedNextReturnPct": ml["predictedNextReturnPct"],
            "modelAccuracy": ml["modelAccuracy"],
            "modelMae": ml["modelMae"],
            "topFeatures": ml["topFeatures"],
            "indicators": ml["indicators"],
            "signal": ml["signal"],
        },
        "insider": insider_data,
        "senate": senate_data,
        "rationale": rationale,
        "lastClose": ml["lastClose"],
        "asOf": ml["asOf"],
    }


def top_recommendations(
    universe: list[str] | None = None, limit: int = 10
) -> list[dict[str, Any]]:
    universe = universe or DEFAULT_UNIVERSE
    results = []
    for sym in universe:
        try:
            # Quick scoring — skip alt data here for speed; it's per-ticker on demand.
            ml = ml_engine.analyze(sym, horizon=5, forecast_days=5)
            quote = stock_data.get_quote(sym)
            results.append(
                {
                    "symbol": sym,
                    "name": quote.get("name") or sym,
                    "lastClose": ml["lastClose"],
                    "buyProbability": ml["buyProbability"],
                    "signal": ml["signal"],
                    "predictedNextReturnPct": ml["predictedNextReturnPct"],
                    "modelAccuracy": ml["modelAccuracy"],
                    "score": round(ml["buyProbability"] * 100, 2),
                    "sector": quote.get("sector"),
                    "changePct": quote.get("changePct"),
                }
            )
        except Exception as e:  # noqa: BLE001
            log.warning("scoring failed for %s: %s", sym, e)
    results.sort(key=lambda r: r["score"], reverse=True)
    return results[:limit]
