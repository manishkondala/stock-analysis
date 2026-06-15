import React, { useState } from "react";

export default function AddToPortfolioButton({ symbol, currentPrice, onAdd }) {
  const [open, setOpen] = useState(false);
  const [shares, setShares] = useState("");
  const [cost, setCost] = useState("");

  const submit = (e) => {
    e.preventDefault();
    const sh = parseFloat(shares);
    if (!Number.isFinite(sh) || sh <= 0) return;
    const cb = cost.trim() === "" ? null : parseFloat(cost);
    onAdd({
      symbol,
      shares: sh,
      costBasis: cb != null && Number.isFinite(cb) ? cb : null,
    });
    setOpen(false);
    setShares("");
    setCost("");
  };

  if (!open) {
    return (
      <button
        onClick={() => {
          setOpen(true);
          if (currentPrice) setCost(String(currentPrice.toFixed(2)));
        }}
        className="text-[11px] px-2 py-1 rounded-md bg-accent-cyan/15 border border-accent-cyan/40 text-accent-cyan hover:bg-accent-cyan/25"
      >
        + Portfolio
      </button>
    );
  }
  return (
    <form
      onSubmit={submit}
      className="flex items-center gap-1 bg-ink-900 border border-accent-cyan/40 rounded-md p-1"
    >
      <input
        autoFocus
        value={shares}
        onChange={(e) => setShares(e.target.value)}
        placeholder="Shares"
        type="number"
        step="any"
        min="0"
        className="w-20 bg-ink-800 border border-ink-700 rounded px-2 py-0.5 text-xs font-mono text-white focus:outline-none focus:border-accent-cyan"
      />
      <input
        value={cost}
        onChange={(e) => setCost(e.target.value)}
        placeholder="Cost"
        type="number"
        step="any"
        min="0"
        className="w-20 bg-ink-800 border border-ink-700 rounded px-2 py-0.5 text-xs font-mono text-white focus:outline-none focus:border-accent-cyan"
      />
      <button
        type="submit"
        className="text-[11px] px-2 py-0.5 bg-accent-cyan text-ink-950 rounded font-semibold"
      >
        Add
      </button>
      <button
        type="button"
        onClick={() => setOpen(false)}
        className="text-[11px] px-2 py-0.5 text-gray-400 hover:text-white"
      >
        ×
      </button>
    </form>
  );
}
