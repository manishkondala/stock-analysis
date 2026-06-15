"""Technical indicators + feature engineering for the ML pipeline."""
from __future__ import annotations

import numpy as np
import pandas as pd


def _ema(s: pd.Series, span: int) -> pd.Series:
    return s.ewm(span=span, adjust=False).mean()


def rsi(close: pd.Series, period: int = 14) -> pd.Series:
    delta = close.diff()
    gain = delta.clip(lower=0).rolling(period).mean()
    loss = -delta.clip(upper=0).rolling(period).mean()
    rs = gain / loss.replace(0, np.nan)
    return 100 - (100 / (1 + rs))


def macd(close: pd.Series, fast: int = 12, slow: int = 26, signal: int = 9):
    ema_fast = _ema(close, fast)
    ema_slow = _ema(close, slow)
    macd_line = ema_fast - ema_slow
    signal_line = _ema(macd_line, signal)
    hist = macd_line - signal_line
    return macd_line, signal_line, hist


def bollinger(close: pd.Series, period: int = 20, std: float = 2.0):
    ma = close.rolling(period).mean()
    sd = close.rolling(period).std()
    upper = ma + std * sd
    lower = ma - std * sd
    width = (upper - lower) / ma
    pct_b = (close - lower) / (upper - lower)
    return ma, upper, lower, width, pct_b


def atr(df: pd.DataFrame, period: int = 14) -> pd.Series:
    high, low, close = df["high"], df["low"], df["close"]
    prev_close = close.shift(1)
    tr = pd.concat(
        [
            high - low,
            (high - prev_close).abs(),
            (low - prev_close).abs(),
        ],
        axis=1,
    ).max(axis=1)
    return tr.rolling(period).mean()


def stochastic(df: pd.DataFrame, k_period: int = 14, d_period: int = 3):
    low = df["low"].rolling(k_period).min()
    high = df["high"].rolling(k_period).max()
    k = 100 * (df["close"] - low) / (high - low)
    d = k.rolling(d_period).mean()
    return k, d


def obv(df: pd.DataFrame) -> pd.Series:
    direction = np.sign(df["close"].diff().fillna(0))
    return (direction * df["volume"]).cumsum()


def williams_r(df: pd.DataFrame, period: int = 14) -> pd.Series:
    high = df["high"].rolling(period).max()
    low = df["low"].rolling(period).min()
    return -100 * (high - df["close"]) / (high - low).replace(0, np.nan)


def roc(close: pd.Series, period: int = 10) -> pd.Series:
    return close.pct_change(period) * 100


def cmf(df: pd.DataFrame, period: int = 20) -> pd.Series:
    """Chaikin Money Flow — volume-weighted measure of buying vs selling pressure."""
    high, low, close, vol = df["high"], df["low"], df["close"], df["volume"]
    mfm = ((close - low) - (high - close)) / (high - low).replace(0, np.nan)
    mfv = mfm * vol
    return mfv.rolling(period).sum() / vol.rolling(period).sum().replace(0, np.nan)


def mfi(df: pd.DataFrame, period: int = 14) -> pd.Series:
    """Money Flow Index — volume-weighted RSI."""
    typical = (df["high"] + df["low"] + df["close"]) / 3
    raw_mf = typical * df["volume"]
    diff = typical.diff()
    pos_mf = raw_mf.where(diff > 0, 0).rolling(period).sum()
    neg_mf = raw_mf.where(diff < 0, 0).rolling(period).sum()
    mfr = pos_mf / neg_mf.replace(0, np.nan)
    return 100 - (100 / (1 + mfr))


def aroon(df: pd.DataFrame, period: int = 25):
    high_idx = df["high"].rolling(period + 1).apply(np.argmax, raw=True)
    low_idx = df["low"].rolling(period + 1).apply(np.argmin, raw=True)
    aroon_up = 100 * high_idx / period
    aroon_down = 100 * low_idx / period
    return aroon_up, aroon_down


def rolling_sharpe(returns: pd.Series, period: int = 20) -> pd.Series:
    """Rolling Sharpe ratio (assumes 0 risk-free rate; daily)."""
    mean = returns.rolling(period).mean()
    std = returns.rolling(period).std()
    return (mean / std.replace(0, np.nan)) * np.sqrt(252)


def build_features(df: pd.DataFrame) -> pd.DataFrame:
    """Return a DataFrame of features aligned to df.index. Drops leading NaNs."""
    out = df.copy()
    close = out["close"]

    # Returns at multiple horizons + lagged returns (give the model momentum/reversal context).
    out["return_1d"] = close.pct_change()
    out["return_2d"] = close.pct_change(2)
    out["return_5d"] = close.pct_change(5)
    out["return_10d"] = close.pct_change(10)
    out["return_20d"] = close.pct_change(20)
    out["return_60d"] = close.pct_change(60)

    out["return_lag1"] = out["return_1d"].shift(1)
    out["return_lag2"] = out["return_1d"].shift(2)
    out["return_lag3"] = out["return_1d"].shift(3)
    out["return_lag5"] = out["return_1d"].shift(5)

    # Trend / MA structure.
    out["sma_10"] = close.rolling(10).mean()
    out["sma_20"] = close.rolling(20).mean()
    out["sma_50"] = close.rolling(50).mean()
    out["sma_200"] = close.rolling(200).mean()
    out["ema_12"] = _ema(close, 12)
    out["ema_26"] = _ema(close, 26)

    out["price_over_sma20"] = close / out["sma_20"] - 1
    out["price_over_sma50"] = close / out["sma_50"] - 1
    out["price_over_sma200"] = close / out["sma_200"] - 1
    out["sma20_over_sma50"] = out["sma_20"] / out["sma_50"] - 1
    out["sma50_over_sma200"] = out["sma_50"] / out["sma_200"] - 1

    # Momentum oscillators.
    out["rsi_14"] = rsi(close, 14)
    out["rsi_28"] = rsi(close, 28)

    macd_line, signal_line, hist = macd(close)
    out["macd"] = macd_line
    out["macd_signal"] = signal_line
    out["macd_hist"] = hist

    out["roc_10"] = roc(close, 10)
    out["roc_20"] = roc(close, 20)

    out["williams_r_14"] = williams_r(out, 14)

    k, d = stochastic(out)
    out["stoch_k"] = k
    out["stoch_d"] = d
    out["stoch_kd"] = k - d

    # Volatility.
    ma, upper, lower, width, pct_b = bollinger(close)
    out["bb_width"] = width
    out["bb_pct_b"] = pct_b

    out["atr_14"] = atr(out, 14)
    out["atr_pct"] = out["atr_14"] / close

    out["vol_of_vol_20"] = out["return_1d"].rolling(20).std()
    out["vol_of_vol_60"] = out["return_1d"].rolling(60).std()

    out["sharpe_20"] = rolling_sharpe(out["return_1d"], 20)

    # Volume / money flow.
    out["obv"] = obv(out)
    out["obv_sma"] = out["obv"].rolling(20).mean()
    out["obv_ratio"] = out["obv"] / out["obv_sma"].replace(0, np.nan)

    out["vol_sma_20"] = out["volume"].rolling(20).mean()
    out["vol_ratio"] = out["volume"] / out["vol_sma_20"].replace(0, np.nan)

    out["cmf_20"] = cmf(out, 20)
    out["mfi_14"] = mfi(out, 14)

    aroon_up, aroon_down = aroon(out, 25)
    out["aroon_up"] = aroon_up
    out["aroon_down"] = aroon_down
    out["aroon_diff"] = aroon_up - aroon_down

    # Calendar features (very light seasonality signal).
    if hasattr(out.index, "dayofweek"):
        out["dow"] = out.index.dayofweek.astype(float)
        out["month"] = out.index.month.astype(float)

    return out


FEATURE_COLUMNS = [
    # Returns & lags
    "return_1d", "return_2d", "return_5d", "return_10d", "return_20d", "return_60d",
    "return_lag1", "return_lag2", "return_lag3", "return_lag5",
    # Trend
    "price_over_sma20", "price_over_sma50", "price_over_sma200",
    "sma20_over_sma50", "sma50_over_sma200",
    # Momentum
    "rsi_14", "rsi_28",
    "macd", "macd_signal", "macd_hist",
    "roc_10", "roc_20",
    "williams_r_14",
    "stoch_k", "stoch_d", "stoch_kd",
    # Volatility
    "bb_width", "bb_pct_b",
    "atr_pct",
    "vol_of_vol_20", "vol_of_vol_60",
    "sharpe_20",
    # Volume / money flow
    "obv_ratio", "vol_ratio",
    "cmf_20", "mfi_14",
    "aroon_up", "aroon_down", "aroon_diff",
    # Calendar
    "dow", "month",
]


def latest_indicator_snapshot(df: pd.DataFrame) -> dict:
    """Human-readable snapshot of the most recent indicator values."""
    feats = build_features(df).iloc[-1]
    last_close = df["close"].iloc[-1]

    def safe(v):
        try:
            f = float(v)
            return None if (f != f) else f  # NaN check
        except Exception:  # noqa: BLE001
            return None

    return {
        "close": safe(last_close),
        "rsi14": safe(feats.get("rsi_14")),
        "macd": safe(feats.get("macd")),
        "macdSignal": safe(feats.get("macd_signal")),
        "macdHist": safe(feats.get("macd_hist")),
        "sma20": safe(feats.get("sma_20")),
        "sma50": safe(feats.get("sma_50")),
        "sma200": safe(feats.get("sma_200")),
        "bbPctB": safe(feats.get("bb_pct_b")),
        "bbWidth": safe(feats.get("bb_width")),
        "atrPct": safe(feats.get("atr_pct")),
        "stochK": safe(feats.get("stoch_k")),
        "stochD": safe(feats.get("stoch_d")),
        "volRatio": safe(feats.get("vol_ratio")),
        "return5d": safe(feats.get("return_5d")),
        "return20d": safe(feats.get("return_20d")),
    }
