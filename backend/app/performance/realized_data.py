from datetime import date as date_type

import numpy as np
from sqlalchemy.orm import Session

from app.market_data import price_history_service
from app.predictive.regime_detection import classify_regime

MIN_REGIME_POINTS = 6


def get_realized_outcomes(db: Session, symbol: str, signal_date: date_type) -> dict | None:
    """Looks up what actually happened to `symbol` starting on `signal_date`, using
    the persisted, calendar-date-indexed `PriceHistory` table — not the mock tick
    stream `DailyIntelligencePipeline` reads from to generate signals in the first
    place. The mock stream's rolling window has no notion of trading day and can't
    answer "what happened after date D"; `PriceHistory` can, but only for symbols
    that have been ingested via `/market_data/price_history/ingest`. This is a
    deliberate, documented split: signals are generated against an always-available
    mock feed (see the Daily Intelligence design notes), but evaluating them against
    reality requires real, dated data — so the evaluation pipeline stays dormant for
    a symbol until that data exists, rather than fabricating an outcome.

    Horizons are counted in trading days actually present in `PriceHistory` (i.e.
    the 1st/3rd/7th row on or after `signal_date`), not literal calendar-day
    offsets — robust to weekends/holidays/gaps in what was ingested. Returns None if
    there isn't at least one price on or after `signal_date` to anchor on.
    """
    series = price_history_service.get_price_series(db, symbol, start=signal_date)
    points = series.points
    if not points:
        return None

    anchor_price = points[0].close_price

    def horizon_return(n: int) -> float | None:
        if len(points) <= n or anchor_price == 0:
            return None
        return points[n].close_price / anchor_price - 1.0

    forward_prices = [p.close_price for p in points[: min(len(points), 8)]]

    realized_vol = None
    if len(forward_prices) >= 3:
        returns = np.diff(forward_prices) / np.asarray(forward_prices[:-1])
        realized_vol = float(np.std(returns, ddof=1) * np.sqrt(252)) if len(returns) > 1 else 0.0

    realized_regime = None
    if len(forward_prices) >= MIN_REGIME_POINTS:
        window = max(1, min(5, len(forward_prices) - 5))
        try:
            realized_regime = classify_regime(forward_prices, window=window)["label"]
        except Exception:
            realized_regime = None

    return {
        "horizon_return_1d": horizon_return(1),
        "horizon_return_3d": horizon_return(3),
        "horizon_return_7d": horizon_return(7),
        "realized_vol": realized_vol,
        "realized_regime": realized_regime,
    }
