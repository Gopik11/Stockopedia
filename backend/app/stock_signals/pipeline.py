"""Fetches real inputs for every universe symbol, scores them, and stores one
StockSignal row per symbol for the run date.

Synchronous and slow by design (a full S&P 500 run is ~15-25 minutes on the
free Yahoo endpoints) — callers must run it off the event loop
(`asyncio.to_thread`), never inline in an async handler or at startup. One
symbol's fetch failure becomes a recorded assumption for that symbol, never an
aborted batch.
"""

import logging
import time
from datetime import date, datetime, timezone

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.exceptions import ExternalServiceError
from app.db.models.price_history import PriceHistory
from app.db.models.stock_signal import StockSignal
from app.jobs import run_lock
from app.live_data.fetch_fundamentals import get_fundamentals
from app.live_data.fetch_market_data import RATE_LIMIT_SECONDS, fetch_ohlcv
from app.live_data.fetch_news import get_news
from app.market_data import cache
from app.portfolio.crud import get_or_create_instrument
from app.stock_signals import sentiment
from app.stock_signals.scoring import ENGINE_VERSION, SymbolInputs, score_universe
from app.stock_signals.universe import load_universe

logger = logging.getLogger(__name__)

MACRO_SYMBOL = "SPY"
FULL_HISTORY_THRESHOLD = 130  # rows; below this, pull a full year instead of the last month
RUN_LOCK_KEY = "stock_signals:run_lock"
# Heartbeated lock (see app.jobs.run_lock): a process that dies mid-run frees
# it within RUN_LOCK_TTL_SECONDS instead of blocking runs for hours.
RUN_LOCK_TTL_SECONDS = run_lock.DEFAULT_TTL_SECONDS
RUN_LOCK_HEARTBEAT_SECONDS = run_lock.DEFAULT_HEARTBEAT_SECONDS
_LOCK = run_lock.RunLock(RUN_LOCK_KEY, RUN_LOCK_TTL_SECONDS)


def acquire_run_lock() -> str | None:
    """Returns the owner token if the lock was taken, None if another run holds it."""
    token = _LOCK.new_token()
    if _LOCK.try_set(token):
        return token
    # Locks written before heartbeating carried a 3-hour TTL and a timestamp
    # value; their owner can't refresh them, so don't let one block for hours.
    legacy = cache.redis_client.get(RUN_LOCK_KEY)
    if legacy and cache.redis_client.ttl(RUN_LOCK_KEY) > RUN_LOCK_TTL_SECONDS and release_run_lock(legacy):
        logger.warning("Stock signals: cleared a legacy run lock with no heartbeat (%s)", legacy)
        if _LOCK.try_set(token):
            return token
    return None


def refresh_run_lock(token: str) -> bool:
    """Extends the lock's TTL; False means it expired or now belongs to someone else."""
    return _LOCK.refresh(token)


def release_run_lock(token: str) -> bool:
    """Deletes the lock only if this owner still holds it."""
    return _LOCK.release(token)


def run_in_progress() -> bool:
    return _LOCK.in_progress()


def _upsert_closes(db: Session, instrument_id: int, rows: list[dict]) -> None:
    existing = {
        row.price_date: row
        for row in db.scalars(select(PriceHistory).where(PriceHistory.instrument_id == instrument_id))
    }
    for row in rows:
        current = existing.get(row["date"])
        if current is None:
            db.add(PriceHistory(instrument_id=instrument_id, price_date=row["date"], close_price=row["close"]))
        elif current.close_price != row["close"]:
            current.close_price = row["close"]
    db.commit()


class StockSignalPipeline:
    def __init__(self, db: Session, rate_limit_seconds: float = RATE_LIMIT_SECONDS) -> None:
        self.db = db
        self.rate_limit_seconds = rate_limit_seconds

    def _closes(self, symbol: str, assumptions: list[str]) -> list[float]:
        instrument = get_or_create_instrument(self.db, symbol)
        existing_count = len(
            self.db.scalars(select(PriceHistory.id).where(PriceHistory.instrument_id == instrument.id)).all()
        )
        range_ = "1mo" if existing_count >= FULL_HISTORY_THRESHOLD else "1y"
        try:
            rows = fetch_ohlcv(symbol, range_=range_)
            _upsert_closes(self.db, instrument.id, rows)
        except ExternalServiceError as exc:
            self.db.rollback()
            assumptions.append(f"Price refresh failed ({exc}); scored on previously stored history")

        closes = self.db.scalars(
            select(PriceHistory.close_price)
            .where(PriceHistory.instrument_id == instrument.id)
            .order_by(PriceHistory.price_date)
        ).all()
        return list(closes)

    def run(self, run_date: date | None = None, limit: int | None = None) -> int:
        run_date = run_date or datetime.now(timezone.utc).date()
        members, universe_as_of = load_universe(limit=limit)

        inputs: list[SymbolInputs] = []
        headlines: dict[str, list[str]] = {}
        for index, member in enumerate(members):
            if index and self.rate_limit_seconds:
                time.sleep(self.rate_limit_seconds)
            assumptions: list[str] = []
            closes = self._closes(member.symbol, assumptions)

            try:
                fundamentals = get_fundamentals(member.symbol)
            except ExternalServiceError as exc:
                fundamentals = None
                assumptions.append(f"Fundamentals unavailable ({exc})")

            try:
                headlines[member.symbol] = [item["title"] for item in get_news(member.symbol, limit=sentiment.MAX_HEADLINES)]
            except ExternalServiceError as exc:
                headlines[member.symbol] = []
                assumptions.append(f"Headlines unavailable ({exc})")

            inputs.append(
                SymbolInputs(
                    symbol=member.symbol,
                    name=member.name,
                    sector=member.sector,
                    closes=closes,
                    fundamentals=fundamentals,
                    assumptions=assumptions,
                )
            )

        try:
            headlines[MACRO_SYMBOL] = [item["title"] for item in get_news(MACRO_SYMBOL, limit=sentiment.MAX_HEADLINES)]
        except ExternalServiceError:
            headlines[MACRO_SYMBOL] = []

        scored, notes = sentiment.score_headlines(headlines, run_date)
        for note in notes:
            logger.warning("Stock signals: %s", note)
        macro = scored.get(MACRO_SYMBOL)
        for item in inputs:
            if item.symbol in scored:
                item.company_sentiment, item.sentiment_rationale = scored[item.symbol]
            if notes and item.symbol not in scored and headlines.get(item.symbol):
                item.assumptions.append("Headline sentiment could not be scored this run (LLM unavailable or unparseable)")

        scores = score_universe(inputs, macro_sentiment=macro[0] if macro else None)

        computed_at = datetime.now(timezone.utc)
        self.db.execute(delete(StockSignal).where(StockSignal.run_date == run_date))
        for rank, score in enumerate(scores, start=1):
            self.db.add(
                StockSignal(
                    run_date=run_date,
                    symbol=score.symbol,
                    company_name=score.name,
                    sector=score.sector,
                    rank=rank,
                    financial_score=score.financial_score,
                    trend_score_day=score.trend_scores["day"],
                    trend_score_week=score.trend_scores["week"],
                    trend_score_month=score.trend_scores["month"],
                    sector_score=score.sector_score,
                    sentiment_score=score.sentiment_score,
                    composite_day=score.composites["day"],
                    composite_week=score.composites["week"],
                    composite_month=score.composites["month"],
                    direction_day=score.directions["day"],
                    direction_week=score.directions["week"],
                    direction_month=score.directions["month"],
                    key_reasons=score.key_reasons,
                    assumptions=score.assumptions,
                    inputs=score.inputs,
                    universe_as_of=universe_as_of,
                    engine_version=ENGINE_VERSION,
                    computed_at=computed_at,
                )
            )
        self.db.commit()
        logger.info("Stock signals: scored %d symbols for %s", len(scores), run_date)
        return len(scores)
