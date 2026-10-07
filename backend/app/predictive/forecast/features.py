"""Point-in-time features and targets.

Every feature at date T is built only from closes dated on or before T
(backward rolling windows and shifts on the symbol's own trading days), so
inserting a later price can never change an earlier row. Rows without enough
history are dropped — never filled.

Closes are Yahoo's split-adjusted (not dividend-adjusted) daily closes, so
returns slightly understate total return; documented in the UI.
"""

import math

import numpy as np
import pandas as pd

HORIZONS = (5, 21, 63)
TRADING_DAYS = 252
MIN_HISTORY = 253  # 12-1 momentum needs close[T-252]
FEATURE_SET = "pit-v1"
NUMERIC_FEATURES = ["vol_21", "vol_63", "mom_12_1", "rev_1m", "dist_200", "excess_63"]
FEATURE_LABELS = {
    "vol_21": "21-day realized volatility",
    "vol_63": "63-day realized volatility",
    "mom_12_1": "12-1 month momentum",
    "rev_1m": "1-month reversal",
    "dist_200": "Distance from 200-day average",
    "excess_63": "63-day excess return vs SPY",
    "sector": "Sector (GICS, static)",
}


def flat_band(horizon: int) -> float:
    """|excess| below this counts as flat: 1% over 21 days, scaled by sqrt(time)."""
    return 0.01 * math.sqrt(horizon / 21)


def classify(excess: float, horizon: int) -> str:
    band = flat_band(horizon)
    if excess > band:
        return "up"
    if excess < -band:
        return "down"
    return "flat"


def symbol_features(closes: pd.Series, spy: pd.Series) -> pd.DataFrame:
    """Features for one symbol, indexed by its own trading dates. `closes`
    and `spy` are close series indexed by date (any order). Rows lacking any
    feature are dropped."""
    closes = closes.sort_index().astype(float)
    closes = closes[closes > 0]
    spy_on_dates = spy.sort_index().astype(float).reindex(closes.index)
    returns = closes.pct_change()

    frame = pd.DataFrame(index=closes.index)
    frame["close"] = closes
    frame["vol_21"] = returns.rolling(21).std() * math.sqrt(TRADING_DAYS)
    frame["vol_63"] = returns.rolling(63).std() * math.sqrt(TRADING_DAYS)
    frame["mom_12_1"] = closes.shift(21) / closes.shift(252) - 1.0
    frame["rev_1m"] = closes / closes.shift(21) - 1.0
    frame["dist_200"] = closes / closes.rolling(200).mean() - 1.0
    frame["excess_63"] = (closes / closes.shift(63) - 1.0) - (spy_on_dates / spy_on_dates.shift(63) - 1.0)
    frame = frame.replace([np.inf, -np.inf], np.nan)
    return frame.dropna(subset=NUMERIC_FEATURES)


def symbol_targets(closes: pd.Series, spy: pd.Series, horizons=HORIZONS) -> pd.DataFrame:
    """Forward excess return vs SPY over each horizon, plus the date the
    label becomes known (T+h on the symbol's own calendar). NaN where the
    future isn't in the data yet."""
    closes = closes.sort_index().astype(float)
    closes = closes[closes > 0]
    spy_on_dates = spy.sort_index().astype(float).reindex(closes.index)
    dates = pd.Series(closes.index, index=closes.index)
    frame = pd.DataFrame(index=closes.index)
    for h in horizons:
        own = closes.shift(-h) / closes - 1.0
        bench = spy_on_dates.shift(-h) / spy_on_dates - 1.0
        frame[f"excess_{h}d"] = own - bench
        frame[f"label_end_{h}d"] = dates.shift(-h)
    return frame


def build_panel(
    closes_by_symbol: dict[str, pd.Series],
    spy: pd.Series,
    sectors: dict[str, str] | None = None,
    horizons=HORIZONS,
) -> pd.DataFrame:
    """Long panel: one row per (date, symbol) with features, targets and
    label-end dates. Symbols with fewer than MIN_HISTORY closes contribute no
    rows."""
    sectors = sectors or {}
    frames = []
    for symbol, closes in closes_by_symbol.items():
        if closes is None or len(closes) < MIN_HISTORY:
            continue
        features = symbol_features(closes, spy)
        if features.empty:
            continue
        targets = symbol_targets(closes, spy, horizons).reindex(features.index)
        frame = features.join(targets)
        frame["symbol"] = symbol
        frame["sector"] = sectors.get(symbol) or "Unknown"
        frames.append(frame)
    if not frames:
        return pd.DataFrame(columns=["date", "symbol", "sector", *NUMERIC_FEATURES])
    panel = pd.concat(frames)
    panel.index.name = "date"
    return panel.reset_index()


def features_as_of(
    closes_by_symbol: dict[str, pd.Series], spy: pd.Series, as_of, sectors: dict[str, str] | None = None
) -> dict[str, dict | None]:
    """Each symbol's feature row exactly at `as_of`, or None (short history,
    or no close on that date). Only data dated <= as_of is ever read."""
    sectors = sectors or {}
    as_of = pd.Timestamp(as_of)
    spy_past = spy[spy.index <= as_of]
    result: dict[str, dict | None] = {}
    for symbol, closes in closes_by_symbol.items():
        past = closes[closes.index <= as_of] if closes is not None else None
        if past is None or len(past) < MIN_HISTORY or past.index.max() != as_of:
            result[symbol] = None
            continue
        features = symbol_features(past, spy_past)
        if features.empty or features.index.max() != as_of:
            result[symbol] = None
            continue
        row = features.loc[as_of]
        result[symbol] = {
            **{name: float(row[name]) for name in NUMERIC_FEATURES},
            "sector": sectors.get(symbol) or "Unknown",
        }
    return result
