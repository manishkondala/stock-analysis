# Manish's Stock Analysis (local)

A full-stack, locally-hosted app for daily stock decisions. Combines a
40-feature ensemble ML model (HistGradientBoosting + RandomForest) with
**alt-data signals** (US senator disclosures + corporate insider Form-4
filings) and a Claude-powered AI advisor that has live tool access to
your portfolio and the model.

```
┌───────────────────────────────────────────────────────────────────────┐
│  Manish's Stock Analysis        [Dashboard | My Portfolio]   [🔘 ML] │
├──────┬──────────────────────────────────────────────┬─────────────────┤
│ ☆    │  Candle + volume chart (lightweight-charts)  │ Recommendation  │
│ List │  1D · 1W · 1M · 3M · 6M · YTD · 1Y · 5Y · MAX│  STRONG_BUY     │
│      │  Wheel-zoom · drag-pan · forecast overlay    │  score 78/100   │
│      │  Top buy candidates · indicators             │  why · feats    │
│      │  Insider trades · Senator trades             │                 │
└──────┴──────────────────────────────────────────────┴─────────────────┘
                                                       💬 Ask AI ──┐
                                                                    │
                                            Floating Claude chatbot │
                                            with live tool access   │
                                            to portfolio + ML       │
                                                                    ┘
```

## Quick start

```bash
# 1. (Optional) enable the AI advisor — drop your Anthropic API key in:
cp backend/.env.example backend/.env
# edit backend/.env and set ANTHROPIC_API_KEY=sk-ant-...

# 2. Launch everything:
./start.sh
# backend  → http://127.0.0.1:8765
# frontend → http://127.0.0.1:5173    ← open this
```

To stop:
```bash
./stop.sh
```

First run installs the Python venv + npm deps. Subsequent runs are instant.

## Persistence

Portfolio holdings, watchlist, and chat history are persisted to **SQLite**
at `backend/data/stocklab.db`. Survives restarts, crashes, restarts of
the dev server. Existing localStorage data from earlier versions is
auto-migrated to the database on first load.

## Features

### Dashboard
- **TradingView-style candle chart** (lightweight-charts) with mouse-wheel
  zoom, drag pan, pinch zoom, volume bars in a separate pane
- **Time-range chips**: 1D (5min bars), 1W, 1M, 3M, 6M, YTD, 1Y, 5Y, MAX
- **Prediction toggle** (top right) — flips chart to history + 30-day
  forecast curve with √time confidence band
- **Top recommendations grid** ranking the default 53-ticker universe
- **Recommendation card** — score 0-100, label, why, top features, bias scores
- **Watchlist** in the left sidebar with live prices
- **Add to portfolio** button next to the symbol
- Per-symbol panels: indicators, insider trades, senator trades

### My Portfolio
- Add/remove holdings (ticker + shares + optional cost basis)
- Live valuation, total P&L (abs + %), today's change
- **Allocation donut** showing relative weights
- Per-row: live price, today's %, cost basis, current value, P&L
- Adding the same ticker twice → **weighted-average cost basis**
- **In prediction mode**: extra columns for ML signal + 5-day forecast,
  totals card swaps to show forecasted portfolio value and projected gain

### AI Advisor (💬 floating button)
Click "Ask AI" anywhere — it sees your current page context (which symbol
you're on, or whether you're in the portfolio view).

The advisor is **Claude Opus 4.7** with 5 tools wired to live backend data:
- `analyze_ticker` — full ML + insider + senator analysis on any symbol
- `get_portfolio` — your real holdings with live prices and P&L
- `get_top_recommendations` — ranked buy candidates from the 53-ticker universe
- `get_quote` — fast live quote
- `get_history` — recent OHLCV

Try asking:
- *"Review my portfolio and tell me what to do"*
- *"What should I buy today?"*
- *"Should I sell NVDA? Full position or trim?"*
- *"Which of my stocks have insiders selling?"*

System prompt: senior buyside-quant persona, structured verdicts, sizing
recommendations. Adaptive thinking enabled. Conversations are persisted to
SQLite by `sessionId`.

## ML model

**Per ticker, on demand**:
1. Pull 3y of daily OHLCV from yfinance.
2. Build a **41-feature** technical-indicator vector:
   - **Returns/lags**: 1/2/5/10/20/60-day returns, lagged 1-5d
   - **Trend**: SMA 10/20/50/200 ratios + crosses, EMA 12/26
   - **Momentum**: RSI 14/28, MACD line/signal/hist, ROC 10/20, Williams %R, Stochastic K/D, %K-%D
   - **Volatility**: Bollinger width/%B, ATR%, vol-of-vol 20d/60d, rolling Sharpe 20d
   - **Volume / money flow**: OBV ratio, volume ratio, Chaikin Money Flow, Money Flow Index, Aroon up/down/diff
   - **Calendar**: day of week, month
3. Train an **ensemble**: HistGradientBoosting + RandomForest classifier
   (averaged probability) + HistGradientBoosting regressor for next-day log-return.
4. **5-fold TimeSeriesSplit cross-validation** for honest accuracy estimate
   (the holdout split alone is too noisy on time-series data).
5. **Iterative multi-day forecast**: roll the regressor forward N days,
   re-injecting predictions into the feature stream. Confidence band widens
   with √time.

CV accuracy is honest — usually 51-58% (which is meaningful for daily
direction). A model claiming >65% CV accuracy on this data is overfitting.
Models are cached for 30 minutes per ticker.

### Recommendation engine

Per-ticker score in `[0, 100]`:
```
score = 100 × (0.65·ml_buy_prob
             + 0.20·normalize(insider_bias)
             + 0.15·normalize(senator_bias))
```
Maps to: `STRONG_BUY ≥ 70 > BUY ≥ 58 > HOLD ≥ 45 > SELL ≥ 30 > STRONG_SELL`.

### Alt-data sources

- **Insider trades** — scraped from `openinsider.com` (Form 4 filings)
- **Senate trades** — `timothycarambat/senate-stock-watcher-data` GitHub
  mirror of disclosures filed on `efdsearch.senate.gov` (8000+ records)

## Endpoints

| route | what |
|---|---|
| `GET /api/health` | liveness |
| `GET /api/stocks/universe` | default tickers |
| `GET /api/stocks/{sym}/quote` | live quote |
| `GET /api/stocks/quotes/batch?symbols=A,B,C` | bulk quotes |
| `GET /api/stocks/{sym}/history?period=1y` | OHLCV + indicator snapshot |
| `GET /api/predict/{sym}` | ML buy prob + price forecast |
| `GET /api/recommend/top` | ranked buy candidates |
| `GET /api/recommend/{sym}` | full recommendation |
| `GET /api/insiders/{sym}` | recent insider trades + score |
| `GET /api/senators/{sym}` | senator trades + score |
| `GET /api/portfolio` · `POST` · `PATCH /{sym}` · `DELETE /{sym}` | portfolio CRUD |
| `GET /api/watchlist` · `POST /{sym}` · `DELETE /{sym}` | watchlist CRUD |
| `POST /api/chat` | AI advisor — body: `{message, sessionId?, contextHint?}` |
| `GET /api/chat/health` | chatbot availability |

## Layout

```
stock_analysis/
├── start.sh / stop.sh
├── README.md
├── backend/
│   ├── main.py
│   ├── requirements.txt
│   ├── .env.example          ← copy to .env and add ANTHROPIC_API_KEY
│   ├── data/stocklab.db      ← SQLite (auto-created)
│   └── app/
│       ├── api/              FastAPI routers
│       │   ├── stocks.py
│       │   ├── predictions.py
│       │   ├── recommendations.py
│       │   ├── insiders.py
│       │   ├── senators.py
│       │   ├── portfolio.py  ← NEW (DB-backed)
│       │   ├── watchlist.py  ← NEW (DB-backed)
│       │   └── chat.py       ← NEW (Claude chatbot)
│       ├── services/
│       │   ├── stock_data.py
│       │   ├── indicators.py     ← 41 features
│       │   ├── ml_engine.py      ← HistGB + RF ensemble + TimeSeriesSplit CV
│       │   ├── recommendations.py
│       │   ├── senator_scraper.py
│       │   ├── insider_scraper.py
│       │   └── chatbot.py        ← NEW (Anthropic SDK + tool use)
│       └── core/
│           ├── cache.py
│           ├── config.py
│           └── db.py             ← NEW (SQLite layer)
└── frontend/
    └── src/
        ├── App.jsx
        ├── api.js
        ├── hooks/useLocalStorage.js  ← now backend-backed with localStorage migration
        └── components/
            ├── Header.jsx
            ├── StockChart.jsx        ← lightweight-charts
            ├── StockSelector.jsx
            ├── RecommendationCard.jsx
            ├── IndicatorPanel.jsx
            ├── InsiderTrades.jsx
            ├── SenatorTrades.jsx
            ├── TopRecommendations.jsx
            ├── Portfolio.jsx         ← prediction-mode aware
            ├── Watchlist.jsx
            ├── AddToPortfolioButton.jsx
            └── Chatbot.jsx           ← NEW (floating AI advisor)
```

## Notes / not financial advice

- The default universe is 53 large/mega-caps. Type any ticker — yfinance
  fetches it on demand.
- First load of `/recommend/top` trains 53 models in series (~60–90s on the
  expanded feature set). After that it's cached for 30 min.
- The senate dataset is curated from filings — it lags by days/weeks, so
  it's a slow signal, not a day-trading edge.
- Insider data updates throughout the day from openinsider.com.

This is a research/learning project. Not investment advice.
