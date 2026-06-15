import React from "react";

export default function SenatorTrades({ data }) {
  const trades = data?.trades || [];
  return (
    <div className="bg-ink-800 border border-ink-700 rounded-xl p-4">
      <div className="flex items-center justify-between mb-3">
        <h3 className="text-sm font-semibold text-white">
          US Senator Disclosures
        </h3>
        <div className="text-xs text-gray-500">efdsearch.senate.gov · STOCK Act</div>
      </div>
      {trades.length === 0 ? (
        <div className="text-sm text-gray-500 py-6 text-center">
          No senator disclosures for this ticker.
        </div>
      ) : (
        <div className="overflow-x-auto -mx-2">
          <table className="w-full text-xs">
            <thead>
              <tr className="text-gray-500 text-left border-b border-ink-700">
                <th className="px-2 py-2">Date</th>
                <th className="px-2 py-2">Senator</th>
                <th className="px-2 py-2">Type</th>
                <th className="px-2 py-2">Owner</th>
                <th className="px-2 py-2">Amount</th>
              </tr>
            </thead>
            <tbody>
              {trades.slice(0, 15).map((t, i) => (
                <tr
                  key={i}
                  className="border-b border-ink-700/50 hover:bg-ink-700/30"
                >
                  <td className="px-2 py-1.5 text-gray-400 font-mono">{t.date}</td>
                  <td className="px-2 py-1.5 text-gray-200">{t.senator}</td>
                  <td
                    className={`px-2 py-1.5 font-medium ${
                      t.type === "BUY"
                        ? "text-accent-green"
                        : t.type === "SELL"
                        ? "text-accent-red"
                        : "text-gray-400"
                    }`}
                  >
                    {t.type}
                  </td>
                  <td className="px-2 py-1.5 text-gray-400">{t.owner}</td>
                  <td className="px-2 py-1.5 text-gray-300">{t.amount}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
