from dataclasses import dataclass, field

import numpy as np
from sqlalchemy.orm import Session

from app.db.models.position import Position
from app.market_data import price_history_service
from app.predictive.utils import returns_from_prices

MIN_HISTORY_LENGTH = 35
# About two years of trading days. The forecast backfill stores ~10 years per
# S&P 500 name; the per-account pipelines (intelligence, alerts, benchmark,
# /predict/portfolio_data) fit models on this series and were never meant to
# run on a decade of history: doing so made the intelligence pipeline slow
# and memory-hungry enough to be OOM-killed.
MAX_HISTORY_LENGTH = 504


@dataclass
class PortfolioReturnSeries:
    symbols: list[str]
    prices_by_symbol: dict[str, list[float]]
    dates_by_symbol: dict[str, list[str]]
    returns_by_symbol: dict[str, list[float]]
    factor_returns: dict[str, list[float]]
    weights: dict[str, float]
    skipped_symbols: list[str] = field(default_factory=list)


def build_portfolio_return_series(
    db: Session, positions: list[Position], min_history_length: int = MIN_HISTORY_LENGTH
) -> PortfolioReturnSeries:
    """Assembles equal-length, aligned real price/return series (plus an
    equal-weighted market-proxy factor and cost-basis weights) from an
    account's held positions' ingested `PriceHistory`. This is the exact
    alignment `intelligence.pipeline.DailyIntelligencePipeline` used inline
    before it was extracted here, so `/predict/portfolio_data` (and anything
    else that needs "this account's real return data") shares one
    implementation instead of a second, possibly-drifting copy."""
    held_symbols = [
        position.instrument.symbol for position in positions if position.quantity * position.avg_cost != 0
    ]

    raw_prices: dict[str, list[float]] = {}
    raw_dates: dict[str, list[str]] = {}
    skipped: list[str] = []
    for symbol in held_symbols:
        series = price_history_service.get_price_series(db, symbol)
        points = series.points[-MAX_HISTORY_LENGTH:]
        prices = [point.close_price for point in points]
        if len(prices) >= min_history_length:
            raw_prices[symbol] = prices
            raw_dates[symbol] = [point.price_date.isoformat() for point in points]
        else:
            skipped.append(symbol)

    if not raw_prices:
        return PortfolioReturnSeries(
            symbols=[],
            prices_by_symbol={},
            dates_by_symbol={},
            returns_by_symbol={},
            factor_returns={},
            weights={},
            skipped_symbols=skipped,
        )

    min_length = min(len(prices) for prices in raw_prices.values())
    aligned_prices = {symbol: prices[-min_length:] for symbol, prices in raw_prices.items()}
    aligned_dates = {symbol: dates[-min_length:] for symbol, dates in raw_dates.items()}
    aligned_returns = {
        symbol: returns_from_prices(prices).tolist() for symbol, prices in aligned_prices.items()
    }

    symbols = list(aligned_returns.keys())

    # Equal-weighted cross-sectional proxy standing in for a real market index —
    # this codebase has no real index feed, so this is the same documented
    # stand-in `performance.evaluation_pipeline`'s benchmark and
    # `streaming.risk_engine.compute_market_proxy` use elsewhere.
    series_length = len(next(iter(aligned_returns.values())))
    factor_returns = {
        "market": [
            float(np.mean([aligned_returns[symbol][i] for symbol in symbols])) for i in range(series_length)
        ]
    }

    weights = {
        position.instrument.symbol: position.quantity * position.avg_cost
        for position in positions
        if position.instrument.symbol in symbols
    }
    if not weights:
        weights = {symbol: 1.0 for symbol in symbols}

    return PortfolioReturnSeries(
        symbols=symbols,
        prices_by_symbol=aligned_prices,
        dates_by_symbol=aligned_dates,
        returns_by_symbol=aligned_returns,
        factor_returns=factor_returns,
        weights=weights,
        skipped_symbols=skipped,
    )
