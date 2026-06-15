import React from "react";

const SIGNAL_COLORS = {
  STRONG_BUY: "bg-accent-green/15 text-accent-green border-accent-green/40",
  BUY: "bg-accent-green/10 text-accent-green/90 border-accent-green/30",
  HOLD: "bg-accent-amber/10 text-accent-amber border-accent-amber/40",
  SELL: "bg-accent-red/10 text-accent-red/90 border-accent-red/30",
  STRONG_SELL: "bg-accent-red/15 text-accent-red border-accent-red/40",
};

export default function TopRecommendations({ items, onSelect, loading }) {
  return (
    <div className="bg-ink-800 border border-ink-700 rounded-xl p-4">
      <div className="flex items-center justify-between mb-3">
        <h3 className="text-sm font-semibold text-white">
          Today&rsquo;s top buy candidates
        </h3>
        <div className="text-xs text-gray-500">
          {loading ? "scoring universe…" : `${items.length} ranked by ML`}
        </div>
      </div>
      {loading && items.length === 0 && (
        <div className="text-center text-sm text-gray-500 py-8">
          Training {53} models across the default universe. First run takes ~60s,
          subsequent runs use the model cache.
        </div>
      )}
      <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-2">
        {items.map((r) => {
          const cls = SIGNAL_COLORS[r.signal] || SIGNAL_COLORS.HOLD;
          return (
            <button
              key={r.symbol}
              onClick={() => onSelect(r.symbol)}
              className="text-left bg-ink-900 border border-ink-700 rounded-lg p-2.5 hover:border-accent-cyan/60 transition"
            >
              <div className="flex items-center justify-between">
                <div className="font-mono text-sm text-white">{r.symbol}</div>
                <span className={`text-[10px] px-1.5 py-0.5 rounded border ${cls}`}>
                  {r.signal.replaceAll("_", " ")}
                </span>
              </div>
              <div className="text-[11px] text-gray-400 truncate mt-0.5">{r.name}</div>
              <div className="flex items-center justify-between mt-1.5 text-xs">
                <div className="font-mono text-gray-200">${r.lastClose?.toFixed(2)}</div>
                <div
                  className={`font-mono ${
                    (r.changePct ?? 0) >= 0 ? "text-accent-green" : "text-accent-red"
                  }`}
                >
                  {(r.changePct ?? 0) >= 0 ? "+" : ""}
                  {r.changePct?.toFixed(2)}%
                </div>
              </div>
              <div className="mt-2 h-1 bg-ink-700 rounded-full overflow-hidden">
                <div
                  className="h-full bg-accent-cyan"
                  style={{ width: `${(r.buyProbability * 100).toFixed(0)}%` }}
                />
              </div>
              <div className="flex items-center justify-between text-[10px] text-gray-500 mt-1">
                <span>buy prob</span>
                <span className="font-mono text-gray-400">
                  {(r.buyProbability * 100).toFixed(0)}%
                </span>
              </div>
            </button>
          );
        })}
      </div>
    </div>
  );
}
