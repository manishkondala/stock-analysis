"""ML engine: buy-signal classifier + price-forecast regressor.

Pipeline per ticker:
  1. Pull ~3y of daily OHLCV from yfinance.
  2. Build a 40-feature technical-indicator vector (indicators.build_features).
  3. Train an ensemble of two classifiers (HistGradientBoosting + RandomForest)
     and a HistGradientBoosting regressor.
  4. Cross-validate on TimeSeriesSplit (5 folds) for an honest accuracy estimate;
     the live model is then refit on 80% (time-aware) and validated on the
     last 20% as a hold-out.
  5. Iteratively roll the regressor forward N days to produce a forecast curve,
     re-injecting predictions back into the feature stream.
  6. Score the latest snapshot through the classifier ensemble for buy probability.

The ensemble averages two complementary models — gradient boosting catches
non-linear interactions, random forest is more robust to noise. Their average
is consistently better than either alone on time-series financial data.

Smart-money fusion (insider/senate trades) happens in `recommendations.py`.
"""
from __future__ import annotations

import logging
import math
from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import (
    HistGradientBoostingClassifier,
    HistGradientBoostingRegressor,
    RandomForestClassifier,
)
from sklearn.metrics import accuracy_score, mean_absolute_error, roc_auc_score
from sklearn.model_selection import TimeSeriesSplit
from sklearn.preprocessing import StandardScaler

from app.core.cache import ML_CACHE
from app.services import stock_data
from app.services.indicators import (
    FEATURE_COLUMNS,
    build_features,
    latest_indicator_snapshot,
)

log = logging.getLogger(__name__)


@dataclass
class TrainResult:
    clf_hgb: HistGradientBoostingClassifier
    clf_rf: RandomForestClassifier
    regressor: HistGradientBoostingRegressor
    scaler: StandardScaler
    classifier_accuracy: float       # holdout
    classifier_cv_accuracy: float    # mean across TimeSeriesSplit folds
    classifier_cv_auc: float
    regressor_mae: float
    feature_importance: dict[str, float]
    horizon: int
    threshold: float


def _prep_xy(
    feats: pd.DataFrame, horizon: int = 5, threshold: float = 0.01
) -> tuple[pd.DataFrame, pd.Series, pd.Series]:
    """Build aligned X / y_class / y_reg from feature dataframe."""
    forward_close = feats["close"].shift(-horizon)
    forward_return = forward_close / feats["close"] - 1
    next_log_return = np.log(feats["close"].shift(-1) / feats["close"])

    y_class = (forward_return > threshold).astype(int)
    y_reg = next_log_return

    X = feats[FEATURE_COLUMNS].copy()
    df = pd.concat([X, y_class.rename("y_class"), y_reg.rename("y_reg")], axis=1)
    df = df.replace([np.inf, -np.inf], np.nan).dropna()

    return df[FEATURE_COLUMNS], df["y_class"], df["y_reg"]


def _ensemble_proba(
    clf_hgb: HistGradientBoostingClassifier,
    clf_rf: RandomForestClassifier,
    X: pd.DataFrame,
) -> np.ndarray:
    """Average the positive-class probabilities of the two classifiers."""
    p1 = clf_hgb.predict_proba(X)[:, 1]
    p2 = clf_rf.predict_proba(X)[:, 1]
    return (p1 + p2) / 2.0


def train_models(
    df: pd.DataFrame, horizon: int = 5, threshold: float = 0.01
) -> TrainResult:
    feats = build_features(df)
    X, y_cls, y_reg = _prep_xy(feats, horizon=horizon, threshold=threshold)

    if len(X) < 150:
        raise ValueError("Not enough history to train (need at least 150 rows).")

    scaler = StandardScaler().fit(X)
    X_s = pd.DataFrame(
        scaler.transform(X), columns=FEATURE_COLUMNS, index=X.index
    )

    # ---- Cross-validation for honest accuracy estimate ----
    # TimeSeriesSplit respects temporal ordering — never trains on the future.
    tscv = TimeSeriesSplit(n_splits=5)
    cv_accs: list[float] = []
    cv_aucs: list[float] = []
    for train_idx, val_idx in tscv.split(X_s):
        # Build a fresh ensemble per fold.
        fold_hgb = HistGradientBoostingClassifier(
            max_iter=200, max_depth=4, learning_rate=0.05, random_state=42
        )
        fold_rf = RandomForestClassifier(
            n_estimators=200, max_depth=8, min_samples_leaf=5,
            n_jobs=-1, random_state=42,
        )
        fold_hgb.fit(X_s.iloc[train_idx], y_cls.iloc[train_idx])
        fold_rf.fit(X_s.iloc[train_idx], y_cls.iloc[train_idx])
        proba = _ensemble_proba(fold_hgb, fold_rf, X_s.iloc[val_idx])
        preds = (proba >= 0.5).astype(int)
        cv_accs.append(accuracy_score(y_cls.iloc[val_idx], preds))
        # AUC needs both classes present in the val fold.
        if len(set(y_cls.iloc[val_idx])) > 1:
            cv_aucs.append(roc_auc_score(y_cls.iloc[val_idx], proba))
    cv_acc = float(np.mean(cv_accs)) if cv_accs else 0.0
    cv_auc = float(np.mean(cv_aucs)) if cv_aucs else 0.5

    # ---- Final 80/20 holdout for the live model ----
    split = int(len(X_s) * 0.8)
    X_train, X_val = X_s.iloc[:split], X_s.iloc[split:]
    yc_train, yc_val = y_cls.iloc[:split], y_cls.iloc[split:]
    yr_train, yr_val = y_reg.iloc[:split], y_reg.iloc[split:]

    clf_hgb = HistGradientBoostingClassifier(
        max_iter=300, max_depth=4, learning_rate=0.05, random_state=42
    )
    clf_rf = RandomForestClassifier(
        n_estimators=300, max_depth=8, min_samples_leaf=5,
        n_jobs=-1, random_state=42,
    )
    clf_hgb.fit(X_train, yc_train)
    clf_rf.fit(X_train, yc_train)

    if len(X_val):
        proba_val = _ensemble_proba(clf_hgb, clf_rf, X_val)
        cls_acc = accuracy_score(yc_val, (proba_val >= 0.5).astype(int))
    else:
        cls_acc = 0.0

    reg = HistGradientBoostingRegressor(
        max_iter=300, max_depth=4, learning_rate=0.05, random_state=42
    )
    reg.fit(X_train, yr_train)
    reg_mae = mean_absolute_error(yr_val, reg.predict(X_val)) if len(X_val) else 0.0

    # RandomForest exposes feature_importances_; use it for the dashboard.
    importance = dict(zip(FEATURE_COLUMNS, clf_rf.feature_importances_.tolist()))

    return TrainResult(
        clf_hgb=clf_hgb,
        clf_rf=clf_rf,
        regressor=reg,
        scaler=scaler,
        classifier_accuracy=float(cls_acc),
        classifier_cv_accuracy=cv_acc,
        classifier_cv_auc=cv_auc,
        regressor_mae=float(reg_mae),
        feature_importance=importance,
        horizon=horizon,
        threshold=threshold,
    )


def _iterative_forecast(
    df: pd.DataFrame, trained: TrainResult, days: int
) -> list[dict[str, Any]]:
    """Walk forward `days` steps, predicting log-return each step then appending
    a synthetic OHLCV bar so indicators can advance.
    """
    sim = df.copy()
    forecasts: list[dict[str, Any]] = []
    last_date = sim.index[-1]

    # Recent volatility used to widen the prediction band over time.
    recent_vol = sim["close"].pct_change().rolling(20).std().iloc[-1]
    if pd.isna(recent_vol):
        recent_vol = 0.02

    for step in range(1, days + 1):
        feats = build_features(sim).iloc[-1:][FEATURE_COLUMNS]
        feats = feats.replace([np.inf, -np.inf], np.nan).fillna(0)
        x = pd.DataFrame(
            trained.scaler.transform(feats), columns=FEATURE_COLUMNS, index=feats.index
        )
        log_ret = float(trained.regressor.predict(x)[0])

        last_close = float(sim["close"].iloc[-1])
        next_close = last_close * math.exp(log_ret)
        # Synthetic bar — small body, no gap, volume = recent average.
        next_open = last_close
        spread = abs(log_ret) * last_close + recent_vol * last_close * 0.25
        next_high = max(next_open, next_close) + spread * 0.5
        next_low = min(next_open, next_close) - spread * 0.5
        next_volume = float(sim["volume"].rolling(20).mean().iloc[-1])

        next_date = last_date + pd.tseries.offsets.BDay(step)
        new_row = pd.DataFrame(
            {
                "open": [next_open],
                "high": [next_high],
                "low": [next_low],
                "close": [next_close],
                "volume": [next_volume],
            },
            index=[next_date],
        )
        sim = pd.concat([sim, new_row])

        # Confidence band widens with sqrt(time) — standard forecast-band heuristic.
        band = recent_vol * math.sqrt(step) * last_close
        forecasts.append(
            {
                "date": next_date.strftime("%Y-%m-%d"),
                "predicted": float(next_close),
                "lower": float(next_close - band),
                "upper": float(next_close + band),
            }
        )

    return forecasts


def analyze(ticker: str, horizon: int = 5, forecast_days: int = 30) -> dict[str, Any]:
    """Top-level: train + forecast + signal. Cached for 30 minutes."""
    key = f"{ticker.upper()}|h{horizon}|f{forecast_days}"
    if key in ML_CACHE:
        return ML_CACHE[key]

    df = stock_data.get_history(ticker, period="3y")
    trained = train_models(df, horizon=horizon)

    feats = build_features(df).iloc[-1:][FEATURE_COLUMNS]
    feats = feats.replace([np.inf, -np.inf], np.nan).fillna(0)
    x = pd.DataFrame(
        trained.scaler.transform(feats), columns=FEATURE_COLUMNS, index=feats.index
    )
    buy_proba = float(_ensemble_proba(trained.clf_hgb, trained.clf_rf, x)[0])
    next_log_ret = float(trained.regressor.predict(x)[0])
    last_close = float(df["close"].iloc[-1])
    next_close_pred = last_close * math.exp(next_log_ret)

    forecast = _iterative_forecast(df, trained, forecast_days)

    # Signal label.
    if buy_proba >= 0.65:
        signal = "STRONG_BUY"
    elif buy_proba >= 0.55:
        signal = "BUY"
    elif buy_proba >= 0.45:
        signal = "HOLD"
    elif buy_proba >= 0.35:
        signal = "SELL"
    else:
        signal = "STRONG_SELL"

    top_features = sorted(
        trained.feature_importance.items(), key=lambda kv: kv[1], reverse=True
    )[:6]

    snapshot = latest_indicator_snapshot(df)

    result = {
        "symbol": ticker.upper(),
        "asOf": df.index[-1].strftime("%Y-%m-%d"),
        "lastClose": last_close,
        "horizonDays": horizon,
        "buyProbability": buy_proba,
        "predictedNextClose": next_close_pred,
        "predictedNextReturnPct": (math.exp(next_log_ret) - 1) * 100,
        "signal": signal,
        "modelAccuracy": trained.classifier_accuracy,
        "modelCvAccuracy": trained.classifier_cv_accuracy,
        "modelCvAuc": trained.classifier_cv_auc,
        "modelMae": trained.regressor_mae,
        "topFeatures": [{"feature": f, "importance": i} for f, i in top_features],
        "forecast": forecast,
        "indicators": snapshot,
        "ensemble": ["HistGradientBoosting", "RandomForest"],
        "featureCount": len(FEATURE_COLUMNS),
    }
    ML_CACHE[key] = result
    return result
