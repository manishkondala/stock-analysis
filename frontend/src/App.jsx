import React, { useEffect, useState, useCallback } from "react";
import Header from "./components/Header.jsx";
import StockSelector from "./components/StockSelector.jsx";
import StockChart from "./components/StockChart.jsx";
import RecommendationCard from "./components/RecommendationCard.jsx";
import IndicatorPanel from "./components/IndicatorPanel.jsx";
import InsiderTrades from "./components/InsiderTrades.jsx";
import SenatorTrades from "./components/SenatorTrades.jsx";
import TopRecommendations from "./components/TopRecommendations.jsx";
import Portfolio from "./components/Portfolio.jsx";
import Watchlist from "./components/Watchlist.jsx";
import AddToPortfolioButton from "./components/AddToPortfolioButton.jsx";
import Chatbot from "./components/Chatbot.jsx";
import { usePortfolio, useWatchlist } from "./hooks/useLocalStorage.js";
import { api } from "./api.js";

export default function App() {
  const [tickers, setTickers] = useState([]);
  const [currentSymbol, setCurrentSymbol] = useState("AAPL");
  const [predictionMode, setPredictionMode] = useState(false);
  const [view, setView] = useState("dashboard"); // "dashboard" | "portfolio"
  const [period, setPeriod] = useState("1y");

  const [quote, setQuote] = useState(null);
  const [history, setHistory] = useState(null);
  const [historyLoading, setHistoryLoading] = useState(false);
  const [recommendation, setRecommendation] = useState(null);
  const [forecast, setForecast] = useState(null);
  const [insiders, setInsiders] = useState(null);
  const [senators, setSenators] = useState(null);
  const [topRecs, setTopRecs] = useState([]);
  const [topLoading, setTopLoading] = useState(false);
  const [analysisLoading, setAnalysisLoading] = useState(false);
  const [error, setError] = useState(null);

  const portfolio = usePortfolio();
  const watchlist = useWatchlist();

  useEffect(() => {
    api.universe().then((d) => setTickers(d.tickers)).catch(() => {});
  }, []);

  useEffect(() => {
    setTopLoading(true);
    api
      .topRecommendations(12)
      .then((d) => setTopRecs(d.recommendations || []))
      .catch((e) => console.warn("topRecs failed", e))
      .finally(() => setTopLoading(false));
  }, []);

  // Fetch chart history when symbol or period changes — independent of analysis.
  useEffect(() => {
    if (!currentSymbol) return;
    let alive = true;
    setHistoryLoading(true);
    api
      .history(currentSymbol, period)
      .then((h) => alive && setHistory(h))
      .catch(() => alive && setHistory(null))
      .finally(() => alive && setHistoryLoading(false));
    return () => {
      alive = false;
    };
  }, [currentSymbol, period]);

  // Fetch quote + ML analysis when symbol changes (period-independent).
  const loadAnalysis = useCallback(async (sym) => {
    setAnalysisLoading(true);
    setError(null);
    try {
      const [q, r, p] = await Promise.all([
        api.quote(sym).catch(() => null),
        api.recommend(sym, 5, 30).catch((e) => {
          throw new Error(e?.response?.data?.detail || e.message);
        }),
        api.predict(sym, 5, 30).catch(() => null),
      ]);
      setQuote(q);
      setRecommendation(r);
      setForecast(p);

      api.insiders(sym).then(setInsiders).catch(() => setInsiders(null));
      api.senators(sym).then(setSenators).catch(() => setSenators(null));
    } catch (e) {
      setError(e.message || "Failed to load");
    } finally {
      setAnalysisLoading(false);
    }
  }, []);

  useEffect(() => {
    if (currentSymbol) loadAnalysis(currentSymbol);
  }, [currentSymbol, loadAnalysis]);

  const horizonReturn =
    forecast && forecast.forecast?.length
      ? ((forecast.forecast[forecast.forecast.length - 1].predicted -
          forecast.lastClose) /
          forecast.lastClose) *
        100
      : null;

  const goToSymbol = (sym) => {
    setCurrentSymbol(sym.toUpperCase());
    setView("dashboard");
  };

  return (
    <div className="min-h-screen flex flex-col">
      <Header
        predictionMode={predictionMode}
        onToggle={() => setPredictionMode((v) => !v)}
        currentSymbol={currentSymbol}
        currentQuote={quote}
        view={view}
        onViewChange={setView}
        portfolioCount={portfolio.holdings.length}
      />

      {view === "portfolio" ? (
        <main className="flex-1 max-w-[1600px] w-full mx-auto px-6 py-6">
          <Portfolio
            holdings={portfolio.holdings}
            onAdd={portfolio.upsert}
            onUpdate={portfolio.update}
            onRemove={portfolio.remove}
            onClear={portfolio.clear}
            onSelect={goToSymbol}
            predictionMode={predictionMode}
          />
        </main>
      ) : (
        <main className="flex-1 max-w-[1600px] w-full mx-auto px-6 py-6 grid grid-cols-12 gap-4">
          <aside className="col-span-12 lg:col-span-2 space-y-3">
            <Watchlist
              list={watchlist.list}
              currentSymbol={currentSymbol}
              onSelect={setCurrentSymbol}
              onRemove={watchlist.remove}
            />
            <StockSelector
              tickers={tickers}
              currentSymbol={currentSymbol}
              onSelect={setCurrentSymbol}
            />
          </aside>

          <section className="col-span-12 lg:col-span-7 space-y-4">
            {error && (
              <div className="bg-accent-red/10 border border-accent-red/40 text-accent-red rounded-lg p-3 text-sm">
                {error}
              </div>
            )}

            <div className="flex items-center justify-end gap-2">
              <button
                onClick={() =>
                  watchlist.has(currentSymbol)
                    ? watchlist.remove(currentSymbol)
                    : watchlist.add(currentSymbol)
                }
                className={`text-[11px] px-2 py-1 rounded-md border transition ${
                  watchlist.has(currentSymbol)
                    ? "bg-accent-amber/15 border-accent-amber/40 text-accent-amber"
                    : "border-ink-700 text-gray-400 hover:text-white hover:border-ink-600"
                }`}
              >
                {watchlist.has(currentSymbol) ? "★ Watching" : "☆ Watchlist"}
              </button>
              <AddToPortfolioButton
                symbol={currentSymbol}
                currentPrice={quote?.price}
                onAdd={portfolio.upsert}
              />
            </div>

            <div className="h-[460px]">
              <StockChart
                history={history}
                prediction={forecast}
                predictionMode={predictionMode}
                period={period}
                onPeriodChange={setPeriod}
                loading={historyLoading}
              />
            </div>

            {predictionMode && forecast && (
              <ForecastDetail
                forecast={forecast}
                horizonReturn={horizonReturn}
              />
            )}

            <IndicatorPanel indicators={recommendation?.ml?.indicators} />

            <TopRecommendations
              items={topRecs}
              loading={topLoading}
              onSelect={setCurrentSymbol}
            />

            <InsiderTrades data={insiders} />
            <SenatorTrades data={senators} />
          </section>

          <aside className="col-span-12 lg:col-span-3 space-y-4">
            {analysisLoading && !recommendation && (
              <div className="bg-ink-800 border border-ink-700 rounded-xl p-6 text-center text-sm text-gray-400">
                Training models for{" "}
                <span className="font-mono text-white">{currentSymbol}</span>…
              </div>
            )}
            {recommendation && <RecommendationCard rec={recommendation} />}
          </aside>
        </main>
      )}

      <footer className="text-center text-[11px] text-gray-600 py-4 border-t border-ink-700/60">
        Local dev · ML predictions are not financial advice ·{" "}
        {new Date().getFullYear()}
      </footer>

      <Chatbot
        contextHint={
          view === "portfolio"
            ? `User is on the My Portfolio page (${portfolio.holdings.length} holdings).`
            : `User is on the Dashboard viewing ${currentSymbol}.`
        }
      />
    </div>
  );
}

function ForecastDetail({ forecast, horizonReturn }) {
  if (!forecast?.forecast?.length) return null;
  const first = forecast.forecast[0];
  const last = forecast.forecast[forecast.forecast.length - 1];
  return (
    <div className="bg-ink-800 border border-ink-700 rounded-xl p-4">
      <div className="flex items-center justify-between mb-2">
        <div>
          <h3 className="text-sm font-semibold text-white">
            {forecast.forecast.length}-day forecast
          </h3>
          <div className="text-[11px] text-gray-500">
            iterative gradient-boosted regressor · band widens with √time
          </div>
        </div>
        <div
          className={`text-sm font-mono ${
            horizonReturn >= 0 ? "text-accent-green" : "text-accent-red"
          }`}
        >
          {horizonReturn >= 0 ? "+" : ""}
          {horizonReturn?.toFixed(2)}% over horizon
        </div>
      </div>
      <div className="grid grid-cols-3 gap-2 text-xs">
        <Box
          label="Tomorrow"
          value={`$${first.predicted.toFixed(2)}`}
          sub={first.date}
        />
        <Box
          label={`+${forecast.forecast.length}d`}
          value={`$${last.predicted.toFixed(2)}`}
          sub={last.date}
        />
        <Box
          label="Range at horizon"
          value={`$${last.lower.toFixed(2)} – $${last.upper.toFixed(2)}`}
          sub="confidence band"
        />
      </div>
    </div>
  );
}

function Box({ label, value, sub }) {
  return (
    <div className="bg-ink-900 rounded-md p-2 border border-ink-700">
      <div className="text-[10px] uppercase tracking-wider text-gray-500">
        {label}
      </div>
      <div className="font-mono text-sm text-white">{value}</div>
      <div className="text-[10px] text-gray-500">{sub}</div>
    </div>
  );
}
