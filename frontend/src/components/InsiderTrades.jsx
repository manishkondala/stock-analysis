import React from "react";

function fmtMoney(v) {
  if (v == null) return "—";
  const a = Math.abs(v);
  if (a >= 1e6) return `${v < 0 ? "-" : ""}$${(a / 1e6).toFixed(2)}M`;
  if (a >= 1e3) return `${v < 0 ? "-" : ""}$${(a / 1e3).toFixed(0)}K`;
  return `${v < 0 ? "-" : ""}$${a.toFixed(0)}`;
}

export default function InsiderTrades({ data }) {
  const trades = data?.trades || [];
  return (
    <div className="bg-ink-800 border border-ink-700 rounded-xl p-4">
      <div className="flex items-center justify-between mb-3">
        <h3 className="text-sm font-semibold text-white">
          Insider Trades — execs &amp; 10% holders
        </h3>
        <div className="text-xs text-gray-500">openinsider · Form 4</div>
      </div>
      {trades.length === 0 ? (
        <div className="text-sm text-gray-500 py-6 text-center">
          No recent insider filings for this ticker.
        </div>
      ) : (
        <div className="overflow-x-auto -mx-2">
          <table className="w-full text-xs">
            <thead>
              <tr className="text-gray-500 text-left border-b border-ink-700">
                <th className="px-2 py-2">Filed</th>
                <th className="px-2 py-2">Insider</th>
                <th className="px-2 py-2">Title</th>
                <th className="px-2 py-2">Type</th>
                <th className="px-2 py-2 text-right">Price</th>
                <th className="px-2 py-2 text-right">Qty</th>
                <th className="px-2 py-2 text-right">Value</th>
              </tr>
            </thead>
            <tbody>
              {trades.slice(0, 15).map((t, i) => (
                <tr
                  key={i}
                  className="border-b border-ink-700/50 hover:bg-ink-700/30"
                >
                  <td className="px-2 py-1.5 text-gray-400 font-mono">
                    {(t.filingDate || "").split(" ")[0]}
                  </td>
                  <td className="px-2 py-1.5 text-gray-200">{t.insider}</td>
                  <td className="px-2 py-1.5 text-gray-400">{t.title}</td>
                  <td
                    className={`px-2 py-1.5 font-medium ${
                      t.tradeKind === "BUY"
                        ? "text-accent-green"
                        : t.tradeKind === "SELL"
                        ? "text-accent-red"
                        : "text-gray-400"
                    }`}
                  >
                    {t.tradeKind}
                  </td>
                  <td className="px-2 py-1.5 text-right font-mono text-gray-300">
                    ${t.price?.toFixed(2)}
                  </td>
                  <td className="px-2 py-1.5 text-right font-mono text-gray-300">
                    {t.qty?.toLocaleString()}
                  </td>
                  <td className="px-2 py-1.5 text-right font-mono text-gray-200">
                    {fmtMoney(t.value)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
