"""Real portfolio-vs-benchmark comparison.

Closes a documented, deliberate gap: `market_data.portfolio_series.build_portfolio_return_series`'s
`factor_returns["market"]` (and `streaming.risk_engine`'s market proxy) is an
equal-weighted average of the account's *own held symbols*, explicitly
because this app has no real index feed — a reasonable stand-in for factor-
model purposes, but it can't answer "how did I do vs. the S&P 500", since the
equal-weighted proxy of your own holdings isn't the market. This module
answers that for real: `benchmark_symbol` (default: the market's benchmark,
SPY or NIFTY50, already in the market's default universe) is ingested and read exactly like any
other instrument via the existing `live_data`/`price_history_service`
pipeline — no new data source.
"""

from sqlalchemy.orm import Session

import numpy as np

from app.core.exceptions import ValidationAppError
from app.market_data import price_history_service
from app.market_data.portfolio_series import build_portfolio_return_series
from app.markets.registry import get_market
from app.portfolio import crud

MIN_OVERLAPPING_DAYS = 5


def default_benchmark_symbol() -> str:
    """The deployment market's benchmark: SPY on the US, NIFTY50 on India."""
    return get_market().benchmark.symbol


def compute_benchmark_comparison(db: Session, account_id: int, benchmark_symbol: str | None = None) -> dict:
    benchmark_symbol = benchmark_symbol or default_benchmark_symbol()
    positions = crud.list_positions(db, account_id)
    series = build_portfolio_return_series(db, positions)
    if not series.symbols:
        raise ValidationAppError(
            "No held symbol has enough ingested price history yet to compare against a benchmark."
        )

    position_values = {
        position.instrument.symbol: position.quantity * position.avg_cost
        for position in positions
        if position.instrument.symbol in series.symbols
    }
    subset_total = sum(position_values.values()) or 1.0
    weights = {symbol: value / subset_total for symbol, value in position_values.items()}

    benchmark_symbol = benchmark_symbol.upper().strip()
    benchmark_series = price_history_service.get_price_series(db, benchmark_symbol)
    benchmark_price_by_date = {point.price_date.isoformat(): point.close_price for point in benchmark_series.points}

    # Aligned by real calendar date on both sides — the portfolio's held-symbol
    # dates and the benchmark's own ingested dates aren't guaranteed to come
    # from the exact same fetch, so only dates present in both series are kept,
    # rather than assuming they share a trading calendar by trailing count alone.
    portfolio_dates = series.dates_by_symbol[series.symbols[0]]
    aligned_dates: list[str] = []
    portfolio_returns: list[float] = []
    benchmark_returns: list[float] = []
    for i in range(1, len(portfolio_dates)):
        prev_date, curr_date = portfolio_dates[i - 1], portfolio_dates[i]
        if prev_date not in benchmark_price_by_date or curr_date not in benchmark_price_by_date:
            continue

        portfolio_return = sum(
            weights.get(symbol, 0.0) * series.returns_by_symbol[symbol][i - 1] for symbol in series.symbols
        )
        benchmark_prev = benchmark_price_by_date[prev_date]
        benchmark_curr = benchmark_price_by_date[curr_date]

        aligned_dates.append(curr_date)
        portfolio_returns.append(portfolio_return)
        benchmark_returns.append((benchmark_curr - benchmark_prev) / benchmark_prev)

    if len(aligned_dates) < MIN_OVERLAPPING_DAYS:
        raise ValidationAppError(
            f"Not enough overlapping ingested price history between this portfolio and {benchmark_symbol} yet "
            "— ingest more history for both, or pick a different benchmark symbol."
        )

    portfolio_returns_arr = np.array(portfolio_returns)
    benchmark_returns_arr = np.array(benchmark_returns)

    portfolio_cumulative = (np.cumprod(1 + portfolio_returns_arr) - 1).tolist()
    benchmark_cumulative = (np.cumprod(1 + benchmark_returns_arr) - 1).tolist()

    total_portfolio_return = float(portfolio_cumulative[-1])
    total_benchmark_return = float(benchmark_cumulative[-1])

    benchmark_variance = float(np.var(benchmark_returns_arr, ddof=1)) if len(benchmark_returns_arr) > 1 else 0.0
    beta = (
        float(np.cov(portfolio_returns_arr, benchmark_returns_arr)[0, 1] / benchmark_variance)
        if benchmark_variance > 0
        else None
    )
    correlation = (
        float(np.corrcoef(portfolio_returns_arr, benchmark_returns_arr)[0, 1])
        if len(portfolio_returns_arr) > 1 and np.std(portfolio_returns_arr) > 0 and np.std(benchmark_returns_arr) > 0
        else None
    )

    return {
        "account_id": account_id,
        "benchmark_symbol": benchmark_symbol,
        "dates": aligned_dates,
        "portfolio_cumulative_returns": portfolio_cumulative,
        "benchmark_cumulative_returns": benchmark_cumulative,
        "total_portfolio_return": total_portfolio_return,
        "total_benchmark_return": total_benchmark_return,
        "excess_return": total_portfolio_return - total_benchmark_return,
        "beta": beta,
        "correlation": correlation,
    }
