import React, { useState, useMemo } from "react";

export default function StockSelector({ tickers, currentSymbol, onSelect }) {
  const [filter, setFilter] = useState("");

  const filtered = useMemo(() => {
    const q = filter.trim().toUpperCase();
    if (!q) return tickers;
    return tickers.filter((t) => t.includes(q));
  }, [filter, tickers]);

  const handleManual = (e) => {
    if (e.key === "Enter" && filter.trim()) {
      onSelect(filter.trim().toUpperCase());
      setFilter("");
    }
  };

  return (
    <div className="bg-ink-800 border border-ink-700 rounded-xl p-3 flex flex-col h-full">
      <div className="flex items-center gap-2 mb-3">
        <input
          value={filter}
          onChange={(e) => setFilter(e.target.value)}
          onKeyDown={handleManual}
          placeholder="Search or type ticker (Enter)"
          className="flex-1 bg-ink-900 border border-ink-700 rounded-md px-3 py-1.5 text-sm text-white placeholder-gray-500 focus:outline-none focus:border-accent-cyan"
        />
      </div>
      <div className="flex-1 overflow-y-auto pr-1 space-y-1">
        {filtered.map((t) => (
          <button
            key={t}
            onClick={() => onSelect(t)}
            className={`w-full text-left px-3 py-1.5 rounded-md text-sm font-mono transition ${
              t === currentSymbol
                ? "bg-accent-cyan/15 text-accent-cyan border border-accent-cyan/40"
                : "hover:bg-ink-700 text-gray-300 border border-transparent"
            }`}
          >
            {t}
          </button>
        ))}
        {filtered.length === 0 && (
          <div className="text-center text-xs text-gray-500 py-4">
            Press Enter to load <span className="font-mono">{filter.toUpperCase()}</span>
          </div>
        )}
      </div>
    </div>
  );
}
