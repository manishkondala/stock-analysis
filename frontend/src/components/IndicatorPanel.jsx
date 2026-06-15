import React from "react";

function fmt(v, digits = 2) {
  if (v == null || Number.isNaN(v)) return "—";
  return Number(v).toFixed(digits);
}

function rsiTone(v) {
  if (v == null) return "text-gray-300";
  if (v > 70) return "text-accent-red";
  if (v < 30) return "text-accent-green";
  return "text-gray-300";
}

export default function IndicatorPanel({ indicators }) {
  if (!indicators) return null;
  const stats = [
    { label: "RSI(14)", value: fmt(indicators.rsi14, 1), tone: rsiTone(indicators.rsi14) },
    { label: "MACD hist", value: fmt(indicators.macdHist, 3), tone: indicators.macdHist > 0 ? "text-accent-green" : "text-accent-red" },
    { label: "BB %B", value: fmt(indicators.bbPctB, 2) },
    { label: "ATR %", value: fmt((indicators.atrPct || 0) * 100, 2) + "%" },
    { label: "Stoch %K", value: fmt(indicators.stochK, 1) },
    { label: "5d return", value: fmt((indicators.return5d || 0) * 100, 2) + "%", tone: indicators.return5d > 0 ? "text-accent-green" : "text-accent-red" },
    { label: "20d return", value: fmt((indicators.return20d || 0) * 100, 2) + "%", tone: indicators.return20d > 0 ? "text-accent-green" : "text-accent-red" },
    { label: "Vol ratio", value: fmt(indicators.volRatio, 2) + "×" },
  ];
  return (
    <div className="bg-ink-800 border border-ink-700 rounded-xl p-4">
      <div className="text-sm font-semibold text-white mb-3">Technical snapshot</div>
      <div className="grid grid-cols-4 gap-2">
        {stats.map((s) => (
          <div key={s.label} className="bg-ink-900 rounded-md p-2 border border-ink-700">
            <div className="text-[10px] uppercase tracking-wider text-gray-500">
              {s.label}
            </div>
            <div className={`mt-0.5 font-mono text-sm ${s.tone || "text-gray-200"}`}>
              {s.value}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
