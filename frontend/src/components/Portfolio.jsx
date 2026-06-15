import React, { useEffect, useState, useMemo, useCallback } from "react";
import {
  PieChart,
  Pie,
  Cell,
  ResponsiveContainer,
  Tooltip,
  Legend,
} from "recharts";
import { api } from "../api.js";

const COLORS = [
  "#06b6d4",
  "#22c55e",
  "#f59e0b",
  "#ef4444",
  "#a78bfa",
  "#ec4899",
  "#14b8a6",
  "#fb923c",
  "#84cc16",
  "#3b82f6",
  "#f43f5e",
  "#8b5cf6",
];

function fmtMoney(v) {
  if (v == null || Number.isNaN(v)) return "—";
  const a = Math.abs(v);
  const sign = v < 0 ? "-" : "";
  if (a >= 1e9) return `${sign}$${(a / 1e9).toFixed(2)}B`;
  if (a >= 1e6) return `${sign}$${(a / 1e6).toFixed(2)}M`;
  return `${sign}$${a.toLocaleString(undefined, { maximumFractionDigits: 2 })}`;
}

export default function Portfolio({
  holdings,
  onAdd,
  onUpdate,
  onRemove,
  onClear,
  onSelect,
  predictionMode = false,
}) {
  const [quotes, setQuotes] = useState({});
  const [predictions, setPredictions] = useState({}); // {symbol: {predictedNextClose, predictedNextReturnPct, forecast, signal, buyProbability}}
  const [refreshing, setRefreshing] = useState(false);
  const [predictingCount, setPredictingCount] = useState(0);

  // Form state
  const [symbol, setSymbol] = useState("");
  const [shares, setShares] = useState("");
  const [cost, setCost] = useState("");

  const refresh = useCallback(async () => {
    if (holdings.length === 0) {
      setQuotes({});
      return;
    }
    setRefreshing(true);
    try {
      const symbols = holdings.map((h) => h.symbol).join(",");
      const r = await api.batchQuotes(symbols);
      const map = {};
      (r.quotes || []).forEach((q) => {
        if (q && q.symbol) map[q.symbol] = q;
      });
      setQuotes(map);
    } catch {
      // noop
    } finally {
      setRefreshing(false);
    }
  }, [holdings]);

  useEffect(() => {
    refresh();
  }, [refresh]);

  // When prediction mode flips on, fetch ML forecasts for every holding.
  // We do these sequentially to avoid hammering the model server (each
  // /predict call retrains on demand the first time).
  useEffect(() => {
    if (!predictionMode || holdings.length === 0) return;
    let cancelled = false;
    (async () => {
      const missing = holdings.filter((h) => !predictions[h.symbol]);
      if (missing.length === 0) return;
      setPredictingCount(missing.length);
      const newPreds = {};
      for (const h of missing) {
        if (cancelled) break;
        try {
          const p = await api.predict(h.symbol, 5, 5);
          newPreds[h.symbol] = {
            buyProbability: p.buyProbability,
            signal: p.signal,
            predictedNextClose: p.predictedNextClose,
            predictedNextReturnPct: p.predictedNextReturnPct,
            forecast: p.forecast,
            horizonClose: p.forecast?.[p.forecast.length - 1]?.predicted,
            horizonDays: p.forecast?.length,
          };
        } catch {
          // skip — the holding may be a non-listed symbol
          newPreds[h.symbol] = null;
        }
        setPredictingCount((c) => c - 1);
      }
      if (!cancelled) {
        setPredictions((prev) => ({ ...prev, ...newPreds }));
      }
    })();
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [predictionMode, holdings.map((h) => h.symbol).join(",")]);

  const enriched = useMemo(() => {
    return holdings.map((h) => {
      const q = quotes[h.symbol] || {};
      const pred = predictions[h.symbol] || null;
      const price = q.price ?? null;
      const value = price != null ? price * h.shares : null;
      const costTotal =
        h.costBasis != null ? h.costBasis * h.shares : null;
      const pnl =
        value != null && costTotal != null ? value - costTotal : null;
      const pnlPct =
        pnl != null && costTotal ? (pnl / costTotal) * 100 : null;
      const dayChange =
        price != null && q.changePct != null
          ? value * (q.changePct / 100)
          : null;

      // Prediction-mode enrichment
      const horizonReturnPct =
        pred?.horizonClose && price
          ? ((pred.horizonClose - price) / price) * 100
          : null;
      const forecastValue =
        pred?.horizonClose != null ? pred.horizonClose * h.shares : null;
      const forecastGain =
        forecastValue != null && value != null ? forecastValue - value : null;

      return {
        ...h,
        name: q.name,
        price,
        value,
        costTotal,
        pnl,
        pnlPct,
        changePct: q.changePct,
        dayChange,
        sector: q.sector,
        // ML prediction fields
        signal: pred?.signal,
        buyProbability: pred?.buyProbability,
        predictedNextReturnPct: pred?.predictedNextReturnPct,
        horizonReturnPct,
        forecastValue,
        forecastGain,
      };
    });
  }, [holdings, quotes, predictions]);

  const totals = useMemo(() => {
    let value = 0;
    let cost = 0;
    let dayChange = 0;
    let valueKnown = 0;
    let forecastValue = 0;
    let forecastKnown = 0;
    enriched.forEach((h) => {
      if (h.value != null) {
        value += h.value;
        valueKnown += h.value;
      }
      if (h.costTotal != null) cost += h.costTotal;
      if (h.dayChange != null) dayChange += h.dayChange;
      if (h.forecastValue != null) {
        forecastValue += h.forecastValue;
        forecastKnown += h.value || 0;
      }
    });
    const pnl = cost > 0 ? value - cost : null;
    const pnlPct = cost > 0 ? (pnl / cost) * 100 : null;
    const dayPct = valueKnown > 0 ? (dayChange / valueKnown) * 100 : null;
    const forecastGain =
      forecastKnown > 0 ? forecastValue - forecastKnown : null;
    const forecastPct =
      forecastGain != null && forecastKnown > 0
        ? (forecastGain / forecastKnown) * 100
        : null;
    return {
      value,
      cost,
      pnl,
      pnlPct,
      dayChange,
      dayPct,
      forecastValue: forecastKnown > 0 ? forecastValue : null,
      forecastGain,
      forecastPct,
    };
  }, [enriched]);

  const allocation = useMemo(() => {
    return enriched
      .filter((h) => h.value != null && h.value > 0)
      .map((h) => ({ name: h.symbol, value: h.value }))
      .sort((a, b) => b.value - a.value);
  }, [enriched]);

  const submit = (e) => {
    e.preventDefault();
    const sym = symbol.trim().toUpperCase();
    const sh = parseFloat(shares);
    if (!sym || !Number.isFinite(sh) || sh <= 0) return;
    const cb = cost.trim() === "" ? null : parseFloat(cost);
    onAdd({
      symbol: sym,
      shares: sh,
      costBasis: cb != null && Number.isFinite(cb) ? cb : null,
    });
    setSymbol("");
    setShares("");
    setCost("");
  };

  return (
    <div className="space-y-4">
      <div className="grid grid-cols-1 md:grid-cols-4 gap-3">
        <SummaryCard label="Total Value" value={fmtMoney(totals.value)} accent />
        <SummaryCard
          label="Total P&L"
          value={fmtMoney(totals.pnl)}
          sub={totals.pnlPct != null ? `${totals.pnlPct >= 0 ? "+" : ""}${totals.pnlPct.toFixed(2)}%` : null}
          tone={totals.pnl == null ? null : totals.pnl >= 0 ? "green" : "red"}
        />
        <SummaryCard
          label="Today"
          value={fmtMoney(totals.dayChange)}
          sub={totals.dayPct != null ? `${totals.dayPct >= 0 ? "+" : ""}${totals.dayPct.toFixed(2)}%` : null}
          tone={totals.dayChange == null ? null : totals.dayChange >= 0 ? "green" : "red"}
        />
        {predictionMode ? (
          <SummaryCard
            label="ML 5-day forecast"
            value={
              totals.forecastValue != null
                ? fmtMoney(totals.forecastValue)
                : predictingCount > 0
                ? `${predictingCount} left…`
                : "—"
            }
            sub={
              totals.forecastGain != null
                ? `${totals.forecastGain >= 0 ? "+" : ""}${fmtMoney(totals.forecastGain)} (${totals.forecastPct >= 0 ? "+" : ""}${totals.forecastPct.toFixed(2)}%)`
                : "scoring holdings…"
            }
            tone={
              totals.forecastGain == null
                ? null
                : totals.forecastGain >= 0
                ? "green"
                : "red"
            }
          />
        ) : (
          <SummaryCard
            label="Holdings"
            value={String(holdings.length)}
            sub="positions"
          />
        )}
      </div>

      {predictionMode && holdings.length > 0 && totals.forecastValue != null && (
        <div className="bg-ink-800 border border-accent-cyan/30 rounded-xl p-3 text-xs text-gray-300">
          <span className="text-accent-cyan font-semibold">Prediction mode:</span>{" "}
          ML forecasts your portfolio at{" "}
          <span className="font-mono text-white">
            {fmtMoney(totals.forecastValue)}
          </span>{" "}
          in 5 trading days — a{" "}
          <span
            className={
              totals.forecastGain >= 0
                ? "text-accent-green font-mono"
                : "text-accent-red font-mono"
            }
          >
            {totals.forecastGain >= 0 ? "+" : ""}
            {fmtMoney(totals.forecastGain)}
          </span>{" "}
          move from today. Per-holding predictions in the table below.
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <div className="lg:col-span-2 bg-ink-800 border border-ink-700 rounded-xl p-4">
          <div className="flex items-center justify-between mb-3">
            <h3 className="text-sm font-semibold text-white">Holdings</h3>
            <div className="flex items-center gap-2">
              <button
                onClick={refresh}
                disabled={refreshing}
                className="text-xs text-gray-400 hover:text-white px-2 py-1 rounded border border-ink-700 hover:border-ink-600"
              >
                {refreshing ? "refreshing…" : "↻ refresh"}
              </button>
              {holdings.length > 0 && (
                <button
                  onClick={() => {
                    if (confirm("Clear all holdings?")) onClear();
                  }}
                  className="text-xs text-accent-red/70 hover:text-accent-red px-2 py-1 rounded border border-ink-700 hover:border-accent-red/40"
                >
                  clear all
                </button>
              )}
            </div>
          </div>

          <form onSubmit={submit} className="grid grid-cols-12 gap-2 mb-4">
            <input
              value={symbol}
              onChange={(e) => setSymbol(e.target.value)}
              placeholder="Ticker"
              className="col-span-3 bg-ink-900 border border-ink-700 rounded-md px-3 py-1.5 text-sm font-mono text-white placeholder-gray-500 focus:outline-none focus:border-accent-cyan"
            />
            <input
              value={shares}
              onChange={(e) => setShares(e.target.value)}
              placeholder="Shares"
              type="number"
              step="any"
              min="0"
              className="col-span-3 bg-ink-900 border border-ink-700 rounded-md px-3 py-1.5 text-sm font-mono text-white placeholder-gray-500 focus:outline-none focus:border-accent-cyan"
            />
            <input
              value={cost}
              onChange={(e) => setCost(e.target.value)}
              placeholder="Cost basis ($/share, optional)"
              type="number"
              step="any"
              min="0"
              className="col-span-4 bg-ink-900 border border-ink-700 rounded-md px-3 py-1.5 text-sm font-mono text-white placeholder-gray-500 focus:outline-none focus:border-accent-cyan"
            />
            <button
              type="submit"
              className="col-span-2 bg-accent-cyan text-ink-950 rounded-md px-3 py-1.5 text-sm font-semibold hover:bg-accent-cyan/90"
            >
              Add
            </button>
          </form>

          {enriched.length === 0 ? (
            <div className="text-center py-10 text-sm text-gray-500">
              No holdings yet — add one above.
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-xs">
                <thead>
                  <tr className="text-gray-500 text-left border-b border-ink-700">
                    <th className="px-2 py-2">Symbol</th>
                    <th className="px-2 py-2 text-right">Shares</th>
                    <th className="px-2 py-2 text-right">Price</th>
                    <th className="px-2 py-2 text-right">Today</th>
                    <th className="px-2 py-2 text-right">Cost basis</th>
                    <th className="px-2 py-2 text-right">Value</th>
                    <th className="px-2 py-2 text-right">P&amp;L</th>
                    {predictionMode && (
                      <>
                        <th className="px-2 py-2 text-right text-accent-cyan">
                          ML signal
                        </th>
                        <th className="px-2 py-2 text-right text-accent-cyan">
                          5d forecast
                        </th>
                      </>
                    )}
                    <th className="px-2 py-2 w-8"></th>
                  </tr>
                </thead>
                <tbody>
                  {enriched.map((h) => (
                    <tr
                      key={h.symbol}
                      className="border-b border-ink-700/50 hover:bg-ink-700/30"
                    >
                      <td className="px-2 py-2">
                        <button
                          onClick={() => onSelect?.(h.symbol)}
                          className="font-mono text-white hover:text-accent-cyan"
                        >
                          {h.symbol}
                        </button>
                        <div className="text-[10px] text-gray-500 truncate max-w-[160px]">
                          {h.name || ""}
                        </div>
                      </td>
                      <td className="px-2 py-2 text-right font-mono text-gray-300">
                        {h.shares}
                      </td>
                      <td className="px-2 py-2 text-right font-mono text-gray-300">
                        {h.price != null ? `$${h.price.toFixed(2)}` : "—"}
                      </td>
                      <td
                        className={`px-2 py-2 text-right font-mono ${
                          (h.changePct ?? 0) >= 0
                            ? "text-accent-green"
                            : "text-accent-red"
                        }`}
                      >
                        {h.changePct != null
                          ? `${h.changePct >= 0 ? "+" : ""}${h.changePct.toFixed(2)}%`
                          : "—"}
                      </td>
                      <td className="px-2 py-2 text-right font-mono text-gray-400">
                        {h.costBasis != null ? `$${h.costBasis.toFixed(2)}` : "—"}
                      </td>
                      <td className="px-2 py-2 text-right font-mono text-white">
                        {fmtMoney(h.value)}
                      </td>
                      <td
                        className={`px-2 py-2 text-right font-mono ${
                          h.pnl == null
                            ? "text-gray-500"
                            : h.pnl >= 0
                            ? "text-accent-green"
                            : "text-accent-red"
                        }`}
                      >
                        {h.pnl != null ? fmtMoney(h.pnl) : "—"}
                        {h.pnlPct != null && (
                          <div className="text-[10px]">
                            {h.pnlPct >= 0 ? "+" : ""}
                            {h.pnlPct.toFixed(2)}%
                          </div>
                        )}
                      </td>
                      {predictionMode && (
                        <>
                          <td className="px-2 py-2 text-right">
                            {h.signal ? (
                              <SignalChip signal={h.signal} prob={h.buyProbability} />
                            ) : (
                              <span className="text-gray-600 font-mono">…</span>
                            )}
                          </td>
                          <td
                            className={`px-2 py-2 text-right font-mono ${
                              h.horizonReturnPct == null
                                ? "text-gray-600"
                                : h.horizonReturnPct >= 0
                                ? "text-accent-green"
                                : "text-accent-red"
                            }`}
                          >
                            {h.forecastValue != null ? fmtMoney(h.forecastValue) : "…"}
                            {h.horizonReturnPct != null && (
                              <div className="text-[10px]">
                                {h.horizonReturnPct >= 0 ? "+" : ""}
                                {h.horizonReturnPct.toFixed(2)}%
                              </div>
                            )}
                          </td>
                        </>
                      )}
                      <td className="px-2 py-2 text-right">
                        <button
                          onClick={() => onRemove(h.symbol)}
                          className="text-gray-500 hover:text-accent-red text-sm"
                          title="Remove"
                        >
                          ×
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>

        <div className="bg-ink-800 border border-ink-700 rounded-xl p-4">
          <h3 className="text-sm font-semibold text-white mb-3">Allocation</h3>
          {allocation.length === 0 ? (
            <div className="text-center py-12 text-xs text-gray-500">
              No data yet
            </div>
          ) : (
            <div className="h-[280px]">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={allocation}
                    dataKey="value"
                    nameKey="name"
                    cx="50%"
                    cy="50%"
                    innerRadius={50}
                    outerRadius={90}
                    paddingAngle={2}
                  >
                    {allocation.map((_, i) => (
                      <Cell key={i} fill={COLORS[i % COLORS.length]} />
                    ))}
                  </Pie>
                  <Tooltip
                    contentStyle={{
                      background: "#10151f",
                      border: "1px solid #252b3d",
                      borderRadius: 8,
                      fontSize: 12,
                    }}
                    formatter={(v) => fmtMoney(v)}
                  />
                  <Legend
                    wrapperStyle={{ fontSize: 11 }}
                    iconType="circle"
                  />
                </PieChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

function SignalChip({ signal, prob }) {
  const colors = {
    STRONG_BUY: "bg-accent-green/20 border-accent-green/50 text-accent-green",
    BUY: "bg-accent-green/10 border-accent-green/30 text-accent-green/90",
    HOLD: "bg-accent-amber/10 border-accent-amber/40 text-accent-amber",
    SELL: "bg-accent-red/10 border-accent-red/30 text-accent-red/90",
    STRONG_SELL: "bg-accent-red/20 border-accent-red/50 text-accent-red",
  };
  const cls = colors[signal] || colors.HOLD;
  return (
    <div className="inline-flex flex-col items-end gap-0.5">
      <span
        className={`text-[10px] px-1.5 py-0.5 rounded border font-medium ${cls}`}
      >
        {signal.replaceAll("_", " ")}
      </span>
      {prob != null && (
        <span className="text-[10px] text-gray-500 font-mono">
          {(prob * 100).toFixed(0)}%
        </span>
      )}
    </div>
  );
}

function SummaryCard({ label, value, sub, tone, accent }) {
  const valCls = accent
    ? "text-accent-cyan"
    : tone === "green"
    ? "text-accent-green"
    : tone === "red"
    ? "text-accent-red"
    : "text-white";
  return (
    <div className="bg-ink-800 border border-ink-700 rounded-xl p-3">
      <div className="text-[10px] uppercase tracking-wider text-gray-500">
        {label}
      </div>
      <div className={`mt-1 font-mono text-xl ${valCls}`}>{value}</div>
      {sub && <div className="text-[11px] text-gray-400 mt-0.5">{sub}</div>}
    </div>
  );
}
