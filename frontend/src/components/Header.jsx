import React from "react";

const TABS = [
  { id: "dashboard", label: "Dashboard" },
  { id: "portfolio", label: "My Portfolio" },
];

export default function Header({
  predictionMode,
  onToggle,
  currentSymbol,
  currentQuote,
  view,
  onViewChange,
  portfolioCount,
}) {
  return (
    <header className="sticky top-0 z-20 backdrop-blur bg-ink-950/85 border-b border-ink-700">
      <div className="max-w-[1600px] mx-auto px-6 py-3 flex items-center justify-between gap-4 flex-wrap">
        <div className="flex items-center gap-4">
          <div className="flex items-center gap-3">
            <div className="text-2xl">📈</div>
            <div>
              <h1 className="text-lg font-semibold tracking-tight text-white">
                Manish&apos;s <span className="text-accent-cyan">Stock Analysis</span>
              </h1>
              <p className="text-[11px] text-gray-500 -mt-0.5">
                ML recommendations · senator + insider intel · AI advisor
              </p>
            </div>
          </div>

          <nav className="flex items-center gap-1 ml-4 bg-ink-800 border border-ink-700 rounded-lg p-0.5">
            {TABS.map((t) => {
              const active = view === t.id;
              return (
                <button
                  key={t.id}
                  onClick={() => onViewChange(t.id)}
                  className={`text-xs font-medium px-3 py-1.5 rounded-md transition ${
                    active
                      ? "bg-accent-cyan text-ink-950"
                      : "text-gray-300 hover:text-white"
                  }`}
                >
                  {t.label}
                  {t.id === "portfolio" && portfolioCount > 0 && (
                    <span
                      className={`ml-1.5 text-[10px] px-1.5 py-0.5 rounded-full ${
                        active
                          ? "bg-ink-950 text-accent-cyan"
                          : "bg-ink-700 text-gray-300"
                      }`}
                    >
                      {portfolioCount}
                    </span>
                  )}
                </button>
              );
            })}
          </nav>
        </div>

        {view === "dashboard" && currentSymbol && currentQuote && (
          <div className="hidden md:flex items-center gap-4 px-3 py-1.5 rounded-lg bg-ink-800 border border-ink-700">
            <div>
              <div className="text-xs text-gray-500">{currentQuote.name || currentSymbol}</div>
              <div className="text-sm font-mono text-white">{currentSymbol}</div>
            </div>
            <div className="text-right">
              <div className="text-base font-mono text-white">
                ${currentQuote.price?.toFixed(2)}
              </div>
              <div
                className={`text-xs font-mono ${
                  (currentQuote.changePct ?? 0) >= 0
                    ? "text-accent-green"
                    : "text-accent-red"
                }`}
              >
                {(currentQuote.changePct ?? 0) >= 0 ? "+" : ""}
                {currentQuote.changePct?.toFixed(2)}%
              </div>
            </div>
          </div>
        )}

        <div className="flex items-center gap-3">
          <span
            className={`text-xs font-medium ${
              predictionMode ? "text-accent-cyan" : "text-gray-500"
            }`}
          >
            {predictionMode ? "Prediction Mode" : "Analysis Mode"}
          </span>
          <button
            onClick={onToggle}
            role="switch"
            aria-checked={predictionMode}
            className={`relative inline-flex h-6 w-11 items-center rounded-full transition-colors ${
              predictionMode ? "bg-accent-cyan" : "bg-ink-600"
            }`}
            title="Toggle stock prediction view"
          >
            <span
              className={`inline-block h-4 w-4 transform rounded-full bg-white transition ${
                predictionMode ? "translate-x-6" : "translate-x-1"
              }`}
            />
          </button>
          <span className="text-xs text-gray-400 hidden sm:inline">
            See Stock Prediction
          </span>
        </div>
      </div>
    </header>
  );
}
