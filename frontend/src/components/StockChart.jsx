import React, { useEffect, useRef } from "react";
import {
  createChart,
  CandlestickSeries,
  HistogramSeries,
  LineSeries,
  AreaSeries,
  LineStyle,
  CrosshairMode,
} from "lightweight-charts";

const PERIODS = [
  { label: "1D", value: "1d" },
  { label: "1W", value: "5d" },
  { label: "1M", value: "1mo" },
  { label: "3M", value: "3mo" },
  { label: "6M", value: "6mo" },
  { label: "YTD", value: "ytd" },
  { label: "1Y", value: "1y" },
  { label: "5Y", value: "5y" },
  { label: "MAX", value: "max" },
];

const INTRADAY = new Set(["1m", "5m", "15m", "30m", "1h"]);

export default function StockChart({
  history,
  prediction,
  predictionMode,
  period,
  onPeriodChange,
  loading,
}) {
  const containerRef = useRef(null);
  const chartRef = useRef(null);
  const candleRef = useRef(null);
  const volumeRef = useRef(null);
  const forecastLineRef = useRef(null);
  const forecastBandRef = useRef(null);

  // Init chart once.
  useEffect(() => {
    if (!containerRef.current) return;

    const chart = createChart(containerRef.current, {
      width: containerRef.current.clientWidth,
      height: containerRef.current.clientHeight,
      layout: {
        background: { color: "transparent" },
        textColor: "#9ca3af",
        fontFamily: "ui-sans-serif, system-ui",
      },
      grid: {
        vertLines: { color: "rgba(26, 32, 48, 0.6)" },
        horzLines: { color: "rgba(26, 32, 48, 0.6)" },
      },
      crosshair: {
        mode: CrosshairMode.Normal,
        vertLine: { color: "#3a4257", width: 1, style: LineStyle.Dashed },
        horzLine: { color: "#3a4257", width: 1, style: LineStyle.Dashed },
      },
      rightPriceScale: {
        borderColor: "#252b3d",
        scaleMargins: { top: 0.08, bottom: 0.28 },
      },
      timeScale: {
        borderColor: "#252b3d",
        timeVisible: true,
        secondsVisible: false,
        rightOffset: 12,
      },
      handleScroll: {
        mouseWheel: true,
        pressedMouseMove: true,
        horzTouchDrag: true,
        vertTouchDrag: false,
      },
      handleScale: {
        axisPressedMouseMove: true,
        mouseWheel: true,
        pinch: true,
      },
    });
    chartRef.current = chart;

    candleRef.current = chart.addSeries(CandlestickSeries, {
      upColor: "#22c55e",
      downColor: "#ef4444",
      wickUpColor: "#22c55e",
      wickDownColor: "#ef4444",
      borderVisible: false,
    });

    volumeRef.current = chart.addSeries(HistogramSeries, {
      priceFormat: { type: "volume" },
      priceScaleId: "volume",
      color: "#3a4257",
    });
    chart.priceScale("volume").applyOptions({
      scaleMargins: { top: 0.78, bottom: 0 },
    });

    forecastBandRef.current = chart.addSeries(AreaSeries, {
      lineColor: "transparent",
      topColor: "rgba(6, 182, 212, 0.18)",
      bottomColor: "rgba(6, 182, 212, 0.0)",
      priceLineVisible: false,
      lastValueVisible: false,
    });

    forecastLineRef.current = chart.addSeries(LineSeries, {
      color: "#06b6d4",
      lineWidth: 2,
      lineStyle: LineStyle.Dashed,
      priceLineVisible: false,
      lastValueVisible: false,
    });

    const ro = new ResizeObserver(() => {
      if (!containerRef.current || !chartRef.current) return;
      chartRef.current.applyOptions({
        width: containerRef.current.clientWidth,
        height: containerRef.current.clientHeight,
      });
    });
    ro.observe(containerRef.current);

    return () => {
      ro.disconnect();
      chart.remove();
      chartRef.current = null;
    };
  }, []);

  // Push data + forecast on changes.
  useEffect(() => {
    if (!candleRef.current || !history?.candles?.length) return;

    const isIntraday = INTRADAY.has(history.interval);
    const toTime = (c) => (isIntraday ? c.epoch : c.date);

    const candles = history.candles.map((c) => ({
      time: toTime(c),
      open: c.open,
      high: c.high,
      low: c.low,
      close: c.close,
    }));
    candleRef.current.setData(candles);

    const vols = history.candles.map((c) => ({
      time: toTime(c),
      value: c.volume,
      color:
        c.close >= c.open
          ? "rgba(34, 197, 94, 0.35)"
          : "rgba(239, 68, 68, 0.35)",
    }));
    volumeRef.current.setData(vols);

    // Forecast overlay only when prediction mode is on AND chart is daily+
    // (the forecast model produces daily bars).
    forecastLineRef.current.setData([]);
    forecastBandRef.current.setData([]);

    if (predictionMode && !isIntraday && prediction?.forecast?.length) {
      const last = history.candles[history.candles.length - 1];
      const lineData = [
        { time: last.date, value: last.close },
        ...prediction.forecast.map((f) => ({ time: f.date, value: f.predicted })),
      ];
      forecastLineRef.current.setData(lineData);

      const bandData = prediction.forecast.map((f) => ({
        time: f.date,
        value: f.upper,
      }));
      // Use the upper band as the area top — the visual is a soft cyan halo
      // above current price. (Lightweight-charts area only supports one value;
      // the lower band is implicit via the line + price-scale floor.)
      forecastBandRef.current.setData(bandData);
    }

    chartRef.current?.timeScale().fitContent();
  }, [history, prediction, predictionMode]);

  return (
    <div className="bg-ink-800 border border-ink-700 rounded-xl p-4 h-full flex flex-col">
      <div className="flex items-center justify-between mb-3 gap-3 flex-wrap">
        <div>
          <h3 className="text-sm font-semibold text-white">
            {predictionMode ? "Price + Forecast" : "Price"}{" "}
            <span className="text-xs text-gray-500 font-normal ml-2">
              {history?.interval && `${history.interval} bars`}
            </span>
          </h3>
          <div className="text-[11px] text-gray-500 mt-0.5">
            scroll to zoom · drag to pan
          </div>
        </div>
        <div className="flex items-center gap-1 bg-ink-900 border border-ink-700 rounded-md p-0.5">
          {PERIODS.map((p) => (
            <button
              key={p.value}
              onClick={() => onPeriodChange?.(p.value)}
              disabled={loading}
              className={`text-[11px] font-medium px-2 py-1 rounded transition ${
                period === p.value
                  ? "bg-accent-cyan text-ink-950"
                  : "text-gray-400 hover:text-white hover:bg-ink-700"
              }`}
            >
              {p.label}
            </button>
          ))}
        </div>
      </div>
      <div className="flex-1 min-h-[300px] relative" ref={containerRef}>
        {loading && (
          <div className="absolute inset-0 flex items-center justify-center bg-ink-800/50 backdrop-blur-sm rounded-md text-xs text-gray-400 z-10">
            loading {period}…
          </div>
        )}
      </div>
    </div>
  );
}
