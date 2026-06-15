import React from "react";

const SIGNAL_COLORS = {
  STRONG_BUY: "bg-accent-green/15 text-accent-green border-accent-green/40",
  BUY: "bg-accent-green/10 text-accent-green/90 border-accent-green/30",
  HOLD: "bg-accent-amber/10 text-accent-amber border-accent-amber/40",
  SELL: "bg-accent-red/10 text-accent-red/90 border-accent-red/30",
  STRONG_SELL: "bg-accent-red/15 text-accent-red border-accent-red/40",
};

function pct(v, digits = 2) {
  if (v == null || Number.isNaN(v)) return "—";
  return `${v >= 0 ? "+" : ""}${v.toFixed(digits)}%`;
}

function num(v, digits = 2) {
  if (v == null || Number.isNaN(v)) return "—";
  return v.toFixed(digits);
}

export default function RecommendationCard({ rec }) {
  if (!rec) return null;
  const signalCls = SIGNAL_COLORS[rec.recommendation] || SIGNAL_COLORS.HOLD;
  return (
    <div className="bg-ink-800 border border-ink-700 rounded-xl p-4">
      <div className="flex items-start justify-between gap-3">
        <div>
          <div className="text-xs uppercase tracking-wider text-gray-500">Recommendation</div>
          <div className={`mt-1 inline-flex px-3 py-1 rounded-md border text-sm font-semibold ${signalCls}`}>
            {rec.recommendation.replaceAll("_", " ")}
          </div>
          <div className="text-xs text-gray-500 mt-1">
            score <span className="font-mono text-gray-300">{rec.score}</span> / 100
          </div>
        </div>
        <div className="text-right">
          <div className="text-xs uppercase tracking-wider text-gray-500">Last close</div>
          <div className="font-mono text-white text-lg">${num(rec.lastClose)}</div>
          <div className="text-xs text-gray-400">as of {rec.asOf}</div>
        </div>
      </div>

      <div className="grid grid-cols-3 gap-3 mt-4">
        <Stat label="Buy probability" value={`${num(rec.ml.buyProbability * 100, 1)}%`} accent />
        <Stat label="Pred next-day" value={pct(rec.ml.predictedNextReturnPct)} />
        <Stat label="Model accuracy" value={`${num(rec.ml.modelAccuracy * 100, 1)}%`} />
      </div>

      <div className="mt-4">
        <div className="text-xs uppercase tracking-wider text-gray-500 mb-1">Why</div>
        <ul className="space-y-1">
          {rec.rationale.map((r, i) => (
            <li key={i} className="text-sm text-gray-200 flex items-start gap-2">
              <span className="text-accent-cyan mt-1">•</span>
              <span>{r}</span>
            </li>
          ))}
        </ul>
      </div>

      <div className="grid grid-cols-2 gap-3 mt-4 pt-4 border-t border-ink-700">
        <BiasBox
          title="Insiders (180d)"
          buys={rec.insider.buys}
          sells={rec.insider.sells}
          bias={rec.insider.biasScore}
          subtitle={`${rec.insider.uniqueInsiders ?? 0} unique`}
        />
        <BiasBox
          title="Senators (1y)"
          buys={rec.senate.buys}
          sells={rec.senate.sells}
          bias={rec.senate.biasScore}
          subtitle={`${rec.senate.uniqueSenators ?? 0} unique`}
        />
      </div>

      <div className="mt-4 pt-4 border-t border-ink-700">
        <div className="text-xs uppercase tracking-wider text-gray-500 mb-2">
          Top model features
        </div>
        <div className="space-y-1">
          {rec.ml.topFeatures.map((f) => (
            <div key={f.feature} className="flex items-center gap-2 text-xs">
              <div className="w-32 text-gray-400 font-mono">{f.feature}</div>
              <div className="flex-1 h-1.5 bg-ink-700 rounded-full overflow-hidden">
                <div
                  className="h-full bg-accent-cyan"
                  style={{ width: `${Math.min(100, f.importance * 250)}%` }}
                />
              </div>
              <div className="w-12 text-right font-mono text-gray-300">
                {(f.importance * 100).toFixed(1)}%
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

function Stat({ label, value, accent }) {
  return (
    <div className="bg-ink-900 rounded-lg p-3 border border-ink-700">
      <div className="text-[10px] uppercase tracking-wider text-gray-500">{label}</div>
      <div
        className={`mt-1 font-mono text-lg ${
          accent ? "text-accent-cyan" : "text-white"
        }`}
      >
        {value}
      </div>
    </div>
  );
}

function BiasBox({ title, buys, sells, bias, subtitle }) {
  const tone =
    bias > 0.3 ? "text-accent-green" : bias < -0.3 ? "text-accent-red" : "text-gray-400";
  const pctVal = bias == null ? 0 : bias * 100;
  return (
    <div className="bg-ink-900 rounded-lg p-3 border border-ink-700">
      <div className="flex items-center justify-between">
        <div className="text-xs text-gray-400">{title}</div>
        <div className="text-[10px] text-gray-500">{subtitle}</div>
      </div>
      <div className={`mt-1 text-base font-mono ${tone}`}>
        {pctVal >= 0 ? "+" : ""}
        {pctVal.toFixed(0)}% net
      </div>
      <div className="text-[11px] text-gray-500 mt-1">
        <span className="text-accent-green">{buys}↑</span>{" "}
        <span className="mx-1">/</span>
        <span className="text-accent-red">{sells}↓</span>
      </div>
    </div>
  );
}
