import React, { useEffect, useState } from "react";
import { api } from "../api.js";

export default function Watchlist({
  list,
  currentSymbol,
  onSelect,
  onRemove,
}) {
  const [quotes, setQuotes] = useState({});

  useEffect(() => {
    if (!list?.length) {
      setQuotes({});
      return;
    }
    let alive = true;
    api
      .batchQuotes(list.join(","))
      .then((r) => {
        if (!alive) return;
        const m = {};
        (r.quotes || []).forEach((q) => {
          if (q && q.symbol) m[q.symbol] = q;
        });
        setQuotes(m);
      })
      .catch(() => {});
    return () => {
      alive = false;
    };
  }, [list]);

  return (
    <div className="bg-ink-800 border border-ink-700 rounded-xl p-3">
      <div className="text-xs uppercase tracking-wider text-gray-500 mb-2 px-1">
        Watchlist
      </div>
      {list.length === 0 ? (
        <div className="text-[11px] text-gray-500 px-1 py-2">
          Tap ☆ next to a ticker to follow it.
        </div>
      ) : (
        <div className="space-y-1">
          {list.map((sym) => {
            const q = quotes[sym] || {};
            const up = (q.changePct ?? 0) >= 0;
            return (
              <div
                key={sym}
                className={`flex items-center justify-between gap-2 px-2 py-1.5 rounded-md group ${
                  sym === currentSymbol
                    ? "bg-accent-cyan/15 border border-accent-cyan/40"
                    : "border border-transparent hover:bg-ink-700"
                }`}
              >
                <button
                  onClick={() => onSelect(sym)}
                  className="flex-1 text-left"
                >
                  <div className="font-mono text-xs text-white">{sym}</div>
                  <div className="text-[10px] text-gray-500 font-mono">
                    {q.price != null ? `$${q.price.toFixed(2)}` : "—"}
                  </div>
                </button>
                <div
                  className={`text-[10px] font-mono ${
                    up ? "text-accent-green" : "text-accent-red"
                  }`}
                >
                  {q.changePct != null
                    ? `${up ? "+" : ""}${q.changePct.toFixed(1)}%`
                    : ""}
                </div>
                <button
                  onClick={() => onRemove(sym)}
                  className="opacity-0 group-hover:opacity-100 text-gray-500 hover:text-accent-red text-sm transition"
                  title="Remove"
                >
                  ×
                </button>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
