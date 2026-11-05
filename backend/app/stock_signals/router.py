"""Stock Signals Lab API. Reading scores requires the `labs` entitlement in the
backend itself (require_feature), not just the frontend nav, and is open to
viewers. Starting a run and reading the job status are superadmin-only: a run
scores ~500 symbols over 15-25 minutes and bills LLM calls to the whole
deployment, so tenants get the nightly scheduled run, not an on-demand one."""

import random

from fastapi import APIRouter, BackgroundTasks, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from starlette import status

from app.markets.gating import require_market_feature
from app.auth.dependencies import require_feature, require_superadmin
from app.core.config import settings
from app.core.exceptions import ConflictError
from app.db.models.stock_signal import StockSignal
from app.db.models.user import User
from app.db.session import get_db
from app.entitlements import Entitlements
from app.hidden_gems import scheduler as hidden_gems_scheduler
from app.stock_signals.pipeline import run_in_progress
from app.stock_signals.scheduler import run_job
from app.stock_signals.schemas import (
    RankedStock,
    RunStartedResponse,
    RunStatusResponse,
    SelectedStock,
    StockSignalsResponse,
)

router = APIRouter(prefix="/stock-signals", tags=["stock-signals"], dependencies=[Depends(require_market_feature("research"))])

DISCLAIMER = (
    "Analytical signals only — not investment advice and not a recommendation to buy, sell, or hold. "
    "Labels come from a heuristic multi-factor score that has not been validated by a backtest."
)
SENTIMENT_SOURCE = "Headline sentiment is scored by an LLM from Yahoo Finance headlines; every other input is fetched market data."
# Per the requested selection rules: a random pick from the top of the ranking, by tier.
SELECTION_RULES = {"mini": (2, 50), "enterprise": (5, 100)}


def _latest_run_date(db: Session):
    return db.scalar(select(func.max(StockSignal.run_date)))


def _selected(rows: list[StockSignal], run_date, edition: str) -> tuple[list[StockSignal], str]:
    count, pool_size = SELECTION_RULES.get(edition, SELECTION_RULES["enterprise"])
    pool = rows[:pool_size]
    # Seeded by the run date: the same day always shows the same pick, instead
    # of reshuffling on every page load.
    picked = random.Random(run_date.toordinal()).sample(pool, k=min(count, len(pool))) if run_date else []
    picked.sort(key=lambda row: row.rank)
    return picked, f"{count} chosen at random from the top {pool_size} by composite score"


@router.get("/latest", response_model=StockSignalsResponse)
def get_latest(
    limit: int = 100,
    db: Session = Depends(get_db),
    ent: Entitlements = Depends(require_feature("labs")),
) -> StockSignalsResponse:
    run_date = _latest_run_date(db)
    rows: list[StockSignal] = []
    if run_date is not None:
        rows = list(db.scalars(select(StockSignal).where(StockSignal.run_date == run_date).order_by(StockSignal.rank)))

    picked, rule = _selected(rows, run_date, ent.edition)
    first = rows[0] if rows else None
    return StockSignalsResponse(
        analysis_timestamp=first.computed_at.isoformat() if first else None,
        subscription_tier=ent.edition,
        selected_stocks=[
            SelectedStock(
                ticker=row.symbol,
                company_name=row.company_name,
                composite_score=row.composite_week,
                direction_next_day=row.direction_day,
                direction_next_week=row.direction_week,
                direction_next_month=row.direction_month,
                key_reasons=row.key_reasons,
            )
            for row in picked
        ],
        run_date=run_date,
        universe="S&P 500",
        universe_as_of=first.universe_as_of if first else None,
        universe_size=len(rows),
        engine_version=first.engine_version if first else None,
        selection_rule=rule,
        sentiment_source=SENTIMENT_SOURCE,
        disclaimer=DISCLAIMER,
        run_in_progress=run_in_progress(),
        ranked=[
            RankedStock(
                rank=row.rank,
                ticker=row.symbol,
                company_name=row.company_name,
                sector=row.sector,
                composite_day=row.composite_day,
                composite_week=row.composite_week,
                composite_month=row.composite_month,
                direction_next_day=row.direction_day,
                direction_next_week=row.direction_week,
                direction_next_month=row.direction_month,
                financial_score=row.financial_score,
                trend_score_week=row.trend_score_week,
                sector_score=row.sector_score,
                sentiment_score=row.sentiment_score,
                key_reasons=row.key_reasons,
                assumptions=row.assumptions,
            )
            for row in rows[: max(0, limit)]
        ],
    )


@router.post("/run", response_model=RunStartedResponse, status_code=status.HTTP_202_ACCEPTED)
def start_run(
    background_tasks: BackgroundTasks,
    _admin: User = Depends(require_superadmin),
) -> RunStartedResponse:
    if run_in_progress():
        raise ConflictError("A Stock Signals run is already in progress")
    if hidden_gems_scheduler.run_in_progress():
        raise ConflictError("A Hidden Gems scan is in progress; start the run after it finishes")
    # A sync callable in BackgroundTasks runs in Starlette's threadpool, off the
    # event loop — the run takes minutes and must never block other requests.
    background_tasks.add_task(run_job, settings.STOCK_SIGNALS_UNIVERSE_LIMIT)
    return RunStartedResponse(started=True, message="Run started; a full S&P 500 run takes roughly 15-25 minutes.")


@router.get("/status", response_model=RunStatusResponse)
def get_status(db: Session = Depends(get_db), _admin: User = Depends(require_superadmin)) -> RunStatusResponse:
    run_date = _latest_run_date(db)
    count, computed_at = 0, None
    if run_date is not None:
        count, computed_at = db.execute(
            select(func.count(), func.max(StockSignal.computed_at)).where(StockSignal.run_date == run_date)
        ).one()
    return RunStatusResponse(
        run_in_progress=run_in_progress(),
        last_run_date=run_date,
        last_run_symbols=count,
        last_computed_at=computed_at,
    )
