"""Real-market-data enrichment for the Holdings page — invested/current
value, unrealized P&L, and day-over-day change per position and for the
account as a whole. Deliberately separate from `service.py` (trade/account
business logic) and `crud.py` (raw persistence): this module is read-only
presentation aggregation over data both of those already produce.

`last_price`/`previous_close` come from the two most recent `PriceHistory`
rows already ingested via `app.live_data` — the same real data source the
predictive pages' "My Holdings" mode and `DailyIntelligencePipeline` use.
This is *not* a live intraday tick: "day change" here means the most recent
ingested trading day's close vs. the one before it, which for an
end-of-day-updated app is the honest equivalent, not an approximation of
real-time movement.

Realized P&L (from closed/sold positions) is not computed here — this
codebase doesn't track cost basis at the moment of each historical sale
(`Position.avg_cost` is a running weighted average that trade execution
overwrites, not a ledger), so a real realized-gain figure would need a
schema change (e.g. recording each SELL's gain at execution time) rather
than being derived after the fact. Left out entirely rather than
approximated or fabricated.
"""

from sqlalchemy.orm import Session

from app.db.models.position import Position
from app.market_data import price_history_service
from app.portfolio.schemas import PortfolioMarketSummary, PositionMarketData


def _enrich_position(db: Session, position: Position) -> PositionMarketData:
    invested_value = position.quantity * position.avg_cost
    series = price_history_service.get_price_series(db, position.instrument.symbol)
    points = series.points

    if not points:
        return PositionMarketData(
            id=position.id,
            symbol=position.instrument.symbol,
            name=position.instrument.name,
            sector=position.instrument.sector,
            exchange=position.instrument.exchange,
            quantity=position.quantity,
            avg_cost=position.avg_cost,
            invested_value=invested_value,
            has_price_data=False,
            last_price=None,
            previous_close=None,
            price_as_of=None,
            current_value=invested_value,
            unrealized_pnl=None,
            unrealized_pnl_pct=None,
            day_change_pct=None,
            day_pnl=None,
        )

    last_price = points[-1].close_price
    previous_close = points[-2].close_price if len(points) >= 2 else None
    current_value = position.quantity * last_price
    unrealized_pnl = current_value - invested_value
    unrealized_pnl_pct = (unrealized_pnl / invested_value) if invested_value else 0.0

    if previous_close:
        day_change_pct = (last_price - previous_close) / previous_close
        day_pnl = position.quantity * (last_price - previous_close)
    else:
        day_change_pct = None
        day_pnl = None

    return PositionMarketData(
        id=position.id,
        symbol=position.instrument.symbol,
        name=position.instrument.name,
        sector=position.instrument.sector,
        exchange=position.instrument.exchange,
        quantity=position.quantity,
        avg_cost=position.avg_cost,
        invested_value=invested_value,
        has_price_data=True,
        last_price=last_price,
        previous_close=previous_close,
        price_as_of=points[-1].price_date,
        current_value=current_value,
        unrealized_pnl=unrealized_pnl,
        unrealized_pnl_pct=unrealized_pnl_pct,
        day_change_pct=day_change_pct,
        day_pnl=day_pnl,
    )


def build_portfolio_market_summary(db: Session, positions: list[Position]) -> PortfolioMarketSummary:
    rows = [_enrich_position(db, position) for position in positions]

    invested_value = sum(row.invested_value for row in rows)
    current_value = sum(row.current_value for row in rows)
    unrealized_pnl = current_value - invested_value
    unrealized_pnl_pct = (unrealized_pnl / invested_value) if invested_value else 0.0
    day_pnl = sum(row.day_pnl for row in rows if row.day_pnl is not None)
    # Day % is relative to the total current value that actually has a known
    # previous close — positions without one don't contribute to `day_pnl`,
    # so they shouldn't be counted in the denominator either.
    day_base = sum(row.current_value for row in rows if row.day_change_pct is not None)
    day_pnl_pct = (day_pnl / day_base) if day_base else 0.0
    as_of_dates = [row.price_as_of for row in rows if row.price_as_of is not None]

    return PortfolioMarketSummary(
        invested_value=invested_value,
        current_value=current_value,
        unrealized_pnl=unrealized_pnl,
        unrealized_pnl_pct=unrealized_pnl_pct,
        day_pnl=day_pnl,
        day_pnl_pct=day_pnl_pct,
        positions=rows,
        as_of=max(as_of_dates) if as_of_dates else None,
    )
