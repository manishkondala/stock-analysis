"""FastAPI app entrypoint."""
import logging
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

# Load backend/.env BEFORE importing services that read env vars (chatbot).
load_dotenv(Path(__file__).parent / ".env")

from app.api import (
    chat,
    insiders,
    portfolio,
    predictions,
    recommendations,
    senators,
    stocks,
    watchlist,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)

app = FastAPI(
    title="Manish's Stock Analysis API",
    description="ML-powered stock recommendation + prediction with senator/insider signals + Claude chatbot",
    version="2.0.0",
)

# Permissive CORS for local dev — Vite serves on a different port.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(stocks.router)
app.include_router(predictions.router)
app.include_router(recommendations.router)
app.include_router(senators.router)
app.include_router(insiders.router)
app.include_router(portfolio.router)
app.include_router(watchlist.router)
app.include_router(chat.router)


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/")
def root():
    return {
        "service": "stock-analysis",
        "endpoints": [
            "/api/health",
            "/api/stocks/universe",
            "/api/stocks/{ticker}/quote",
            "/api/stocks/{ticker}/history",
            "/api/predict/{ticker}",
            "/api/recommend/top",
            "/api/recommend/{ticker}",
            "/api/senators/recent",
            "/api/senators/{ticker}",
            "/api/insiders/buys",
            "/api/insiders/sells",
            "/api/insiders/{ticker}",
        ],
    }
