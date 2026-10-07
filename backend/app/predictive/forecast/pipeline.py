"""Backfill, training and scoring jobs for the prediction layer.

Synchronous and slow (a full backfill + walk-forward is tens of minutes) —
callers run them off the event loop. One symbol's fetch failure is logged and
skipped, never fatal. Nothing here reads or writes lots, trades, tax or P&L
tables; prices go through the same price_history upsert the rest of the app
uses.
"""

import io
import logging
import time
from datetime import date, datetime, timezone

import joblib
import pandas as pd
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import ExternalServiceError
from app.db.models.forecast import ForecastModel, ForecastRun, ForecastScore
from app.db.models.instrument import Instrument
from app.db.models.position import Position
from app.db.models.price_history import PriceHistory
from app.live_data import fetch_market_data
from app.live_data.fetch_market_data import RATE_LIMIT_SECONDS
from app.portfolio.crud import get_or_create_instrument
from app.predictive.forecast import earnings
from app.predictive.forecast.features import FEATURE_SET, HORIZONS, build_panel, features_as_of
from app.predictive.forecast.walk_forward import fit_final, run_walk_forward
from app.stock_signals.pipeline import _upsert_closes
from app.stock_signals.universe import load_universe, to_yahoo_symbol

logger = logging.getLogger(__name__)

BENCHMARK = "SPY"
TRADING_DAYS_PER_YEAR = 252


def universe(db: Session, limit: int | None = None) -> tuple[list[str], dict[str, str]]:
    """S&P 500 list (optionally capped) plus every symbol currently held in
    any account; GICS sectors where known."""
    members, _as_of = load_universe(limit=limit or None)
    sectors = {member.symbol: member.sector for member in members}
    symbols = list(dict.fromkeys([member.symbol for member in members] + held_symbols(db)))
    return [s for s in symbols if s != BENCHMARK], sectors


def held_symbols(db: Session) -> list[str]:
    return sorted(
        set(
            db.scalars(
                select(Instrument.symbol)
                .join(Position, Position.instrument_id == Instrument.id)
                .where(Position.quantity != 0)
            ).all()
        )
    )


def _row_count(db: Session, symbol: str) -> int:
    return db.scalar(
        select(func.count(PriceHistory.id))
        .join(Instrument, Instrument.id == PriceHistory.instrument_id)
        .where(Instrument.symbol == symbol)
    ) or 0


def ensure_history(
    db: Session,
    symbols: list[str],
    years: int,
    rate_limit_seconds: float = RATE_LIMIT_SECONDS,
    refresh_range: str | None = None,
) -> dict[str, int]:
    """Backfills `years` of daily closes for any symbol holding less than
    ~95% of that; with `refresh_range`, also refreshes everyone else's recent
    closes. Returns {"backfilled", "refreshed", "failed"} counts."""
    target_rows = int(years * TRADING_DAYS_PER_YEAR * 0.95)
    counts = {"backfilled": 0, "refreshed": 0, "failed": 0}
    for index, symbol in enumerate(symbols):
        have = _row_count(db, symbol)
        if have >= target_rows and not refresh_range:
            continue
        range_ = f"{years}y" if have < target_rows else refresh_range
        if index and rate_limit_seconds:
            time.sleep(rate_limit_seconds)
        try:
            rows = fetch_market_data.fetch_ohlcv(to_yahoo_symbol(symbol), range_=range_)
            instrument = get_or_create_instrument(db, symbol)
            _upsert_closes(db, instrument.id, rows)
            counts["backfilled" if have < target_rows else "refreshed"] += 1
        except ExternalServiceError as exc:
            db.rollback()
            counts["failed"] += 1
            logger.warning("Forecast: price fetch failed for %s (%s)", symbol, exc)
    return counts


def load_closes(db: Session, symbols: list[str]) -> dict[str, pd.Series]:
    rows = db.execute(
        select(Instrument.symbol, PriceHistory.price_date, PriceHistory.close_price)
        .join(Instrument, Instrument.id == PriceHistory.instrument_id)
        .where(Instrument.symbol.in_(symbols))
        .order_by(Instrument.symbol, PriceHistory.price_date)
    ).all()
    if not rows:
        return {}
    frame = pd.DataFrame(rows, columns=["symbol", "date", "close"])
    frame["date"] = pd.to_datetime(frame["date"])
    return {symbol: group.set_index("date")["close"].astype(float) for symbol, group in frame.groupby("symbol")}


def complete_calendar(spy: pd.Series, today: date) -> pd.DatetimeIndex:
    """Benchmark trading dates strictly before `today`: today's bar may be
    incomplete, so it is never used."""
    return spy.index[spy.index < pd.Timestamp(today)]


def _dump(model) -> bytes:
    buffer = io.BytesIO()
    joblib.dump(model, buffer)
    return buffer.getvalue()


def _load(blob: bytes):
    return joblib.load(io.BytesIO(blob))


class ForecastTrainer:
    def __init__(self, db: Session, rate_limit_seconds: float = RATE_LIMIT_SECONDS) -> None:
        self.db = db
        self.rate_limit_seconds = rate_limit_seconds

    def run(self, today: date | None = None, limit: int | None = None, backfill: bool = True) -> str | None:
        today = today or datetime.now(timezone.utc).date()
        symbols, sectors = universe(self.db, limit or settings.FORECAST_UNIVERSE_LIMIT or None)
        if backfill:
            counts = ensure_history(self.db, [BENCHMARK, *symbols], settings.FORECAST_BACKFILL_YEARS, self.rate_limit_seconds)
            logger.info("Forecast: history check %s", counts)

        closes = load_closes(self.db, [BENCHMARK, *symbols])
        spy = closes.pop(BENCHMARK, None)
        if spy is None or spy.empty:
            logger.warning("Forecast: no %s history; training skipped", BENCHMARK)
            return None
        calendar = complete_calendar(spy, today)
        closes = {s: c[c.index < pd.Timestamp(today)] for s, c in closes.items()}
        panel = build_panel(closes, spy[spy.index < pd.Timestamp(today)], sectors)
        if panel.empty:
            logger.warning("Forecast: no symbol has enough history; training skipped")
            return None
        model_version = f"{FEATURE_SET}-{calendar[-1]:%Y%m%d}"
        universe_size = int(panel["symbol"].nunique())

        self.db.execute(delete(ForecastModel).where(ForecastModel.model_version == model_version))
        self.db.execute(delete(ForecastRun).where(ForecastRun.model_version == model_version))
        for horizon in HORIZONS:
            result = run_walk_forward(panel, calendar, horizon)
            model, trained_through, n_rows = fit_final(panel, calendar, horizon, result.shipped)
            through = trained_through.date() if trained_through is not None else None
            self.db.add(
                ForecastRun(
                    model_version=model_version, horizon=horizon, metrics=result.metrics, shipped=result.shipped,
                    measured_edge=result.measured_edge, reason=result.reason, test_start=result.test_start,
                    test_end=result.test_end, months=result.months, universe_size=universe_size,
                    trained_through=through, feature_set=FEATURE_SET, splits=result.splits,
                )
            )
            self.db.add(
                ForecastModel(
                    model_version=model_version, horizon=horizon, kind=result.shipped, blob=_dump(model),
                    trained_through=through, feature_set=FEATURE_SET, training_rows=n_rows,
                )
            )
            logger.info(
                "Forecast: %dd walk-forward %s..%s (%d months) shipped=%s edge=%s",
                horizon, result.test_start, result.test_end, result.months, result.shipped, result.measured_edge,
            )
        self.db.commit()
        return model_version


def latest_model_version(db: Session) -> str | None:
    """Newest version that has a model for every horizon."""
    rows = db.execute(
        select(ForecastModel.model_version, func.count(ForecastModel.id), func.max(ForecastModel.created_at))
        .group_by(ForecastModel.model_version)
        .order_by(func.max(ForecastModel.created_at).desc(), ForecastModel.model_version.desc())
    ).all()
    for version, count, _created in rows:
        if count >= len(HORIZONS):
            return version
    return None


class ForecastScorer:
    def __init__(self, db: Session, rate_limit_seconds: float = RATE_LIMIT_SECONDS, check_earnings: bool = True) -> None:
        self.db = db
        self.rate_limit_seconds = rate_limit_seconds
        self.check_earnings = check_earnings

    def run(self, today: date | None = None, limit: int | None = None, refresh: bool = True) -> int:
        today = today or datetime.now(timezone.utc).date()
        version = latest_model_version(self.db)
        if version is None:
            logger.info("Forecast: no trained model yet; scoring skipped")
            return 0
        models = {
            row.horizon: (row.kind, _load(row.blob))
            for row in self.db.scalars(select(ForecastModel).where(ForecastModel.model_version == version))
        }
        symbols, sectors = universe(self.db, limit or settings.FORECAST_UNIVERSE_LIMIT or None)
        if refresh:
            # Stock Signals refreshes the S&P 500 nightly; the benchmark and
            # held names outside it are refreshed here.
            extra = [BENCHMARK, *[s for s in held_symbols(self.db) if s not in sectors]]
            ensure_history(self.db, extra, settings.FORECAST_BACKFILL_YEARS, self.rate_limit_seconds, refresh_range="1mo")

        closes = load_closes(self.db, [BENCHMARK, *symbols])
        spy = closes.pop(BENCHMARK, None)
        if spy is None or spy.empty:
            logger.warning("Forecast: no %s history; scoring skipped", BENCHMARK)
            return 0
        calendar = complete_calendar(spy, today)
        if len(calendar) == 0:
            return 0
        as_of = calendar[-1]
        features = features_as_of(closes, spy, as_of, sectors)
        for symbol in symbols:
            features.setdefault(symbol, None)

        upcoming = {}
        if self.check_earnings:
            for symbol in symbols:
                if features.get(symbol) is not None:
                    upcoming[symbol] = earnings.next_earnings_date(to_yahoo_symbol(symbol), today)

        as_of_date = as_of.date()
        self.db.execute(delete(ForecastScore).where(ForecastScore.as_of == as_of_date))
        scored = [s for s, f in features.items() if f is not None]
        frame = pd.DataFrame([features[s] for s in scored], index=scored) if scored else pd.DataFrame()
        count = 0
        for horizon, (kind, model) in models.items():
            preds = model.predict(frame) if not frame.empty else pd.DataFrame()
            for symbol in symbols:
                if features.get(symbol) is None:
                    history = len(closes.get(symbol, []))
                    reason = (
                        f"Not enough history ({history} closes; needs 253)" if history < 253 else "No close on the as-of date"
                    )
                    self.db.add(ForecastScore(
                        as_of=as_of_date, symbol=symbol, horizon=horizon, model_version=version, model_kind=kind,
                        in_score=False, reason=reason,
                    ))
                    continue
                row = preds.loc[symbol]
                in_score, reason = True, None
                if self.check_earnings:
                    next_date = upcoming.get(symbol)
                    if next_date is None:
                        reason = "Earnings date unknown"
                    elif earnings.earnings_inside_horizon(next_date, as_of_date, horizon):
                        in_score, reason = False, f"Earnings on {next_date.isoformat()} fall inside the {horizon}-day horizon"
                self.db.add(ForecastScore(
                    as_of=as_of_date, symbol=symbol, horizon=horizon,
                    expected_excess=float(row["expected_excess"]), p_up=float(row["p_up"]),
                    p_flat=float(row["p_flat"]), p_down=float(row["p_down"]),
                    interval_low=float(row["interval_low"]), interval_high=float(row["interval_high"]),
                    model_version=version, model_kind=kind, in_score=in_score, reason=reason,
                ))
                count += 1
        self.db.commit()
        logger.info("Forecast: stored %d scores for %s (model %s)", count, as_of_date, version)
        return count
