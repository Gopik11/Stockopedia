import uuid
from datetime import date as date_type

from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect
from sqlalchemy.orm import Session

from app.markets.gating import market_allows, require_market_feature
from app.auth.dependencies import get_current_org_id, get_current_user, get_current_user_ws, require_write_access
from app.core.exceptions import UnauthorizedError
from app.db.models.user import User
from app.db.session import get_db
from app.performance import alpha_engine, benchmark
from app.performance.evaluation_pipeline import EvaluationPipeline
from app.performance.repository import PerformanceRepository
from app.performance.schemas import (
    AlphaScoreEntry,
    AlphaScoresResponse,
    BenchmarkComparisonResponse,
    HistoryPerformanceResponse,
    MetricsHistoryResponse,
    RunEvaluationResponse,
    SignalMetricsEntry,
    SignalPerformanceRead,
    TodayPerformanceResponse,
)
from app.portfolio.service import require_account
from app.streaming.connection_manager import connection_manager

router = APIRouter(prefix="/performance", tags=["performance"])
# Separate, unprefixed router for the WebSocket route — same reason
# `app/intelligence/router.py` splits `router`/`ws_router`: an `APIRouter`'s
# `prefix` applies to `@router.websocket(...)` too, so mounting this on `router`
# above would put it at /performance/ws/performance instead of /ws/performance.
ws_router = APIRouter(tags=["performance"])


@router.get("/benchmark/{account_id}", response_model=BenchmarkComparisonResponse)
def get_benchmark_comparison(
    account_id: int,
    benchmark_symbol: str = benchmark.DEFAULT_BENCHMARK_SYMBOL,
    db: Session = Depends(get_db),
    org_id: uuid.UUID = Depends(get_current_org_id),
) -> BenchmarkComparisonResponse:
    require_account(db, account_id, org_id)
    result = benchmark.compute_benchmark_comparison(db, account_id, benchmark_symbol)
    return BenchmarkComparisonResponse(**result)


@router.get("/today", response_model=TodayPerformanceResponse, dependencies=[Depends(require_market_feature("research"))])
def get_today(
    portfolio_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    org_id: uuid.UUID = Depends(get_current_org_id),
) -> TodayPerformanceResponse:
    require_account(db, portfolio_id, org_id)
    repository = PerformanceRepository(db)
    rows = repository.get_today(portfolio_id, current_user.id)
    return TodayPerformanceResponse(
        date=rows[0].date if rows else None,
        performance=[SignalPerformanceRead.model_validate(row) for row in rows],
    )


@router.get("/history", response_model=HistoryPerformanceResponse, dependencies=[Depends(require_market_feature("research"))])
def get_history(
    portfolio_id: int,
    asset: str | None = None,
    limit: int = 90,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    org_id: uuid.UUID = Depends(get_current_org_id),
) -> HistoryPerformanceResponse:
    require_account(db, portfolio_id, org_id)
    repository = PerformanceRepository(db)
    rows = repository.get_history(portfolio_id, current_user.id, asset, limit)
    return HistoryPerformanceResponse(performance=[SignalPerformanceRead.model_validate(row) for row in rows])


@router.get("/metrics", response_model=MetricsHistoryResponse, dependencies=[Depends(require_market_feature("research"))])
def get_metrics(
    portfolio_id: int,
    asset: str | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    org_id: uuid.UUID = Depends(get_current_org_id),
) -> MetricsHistoryResponse:
    """Not in the Phase 5 spec's literal endpoint list, but necessary: the frontend
    dashboard's accuracy/regime/ML/volatility panels all read `signal_metrics` rows,
    and nothing else exposes them — the same kind of small, justified addition as
    Phase 4's `/auth/me`."""
    require_account(db, portfolio_id, org_id)
    repository = PerformanceRepository(db)
    rows = repository.get_latest_metrics(portfolio_id, current_user.id, asset)
    return MetricsHistoryResponse(
        metrics=[SignalMetricsEntry(asset=row.asset, date=row.date, metrics=row.metrics_json) for row in rows]
    )


@router.post("/run_now", response_model=RunEvaluationResponse, dependencies=[Depends(require_market_feature("research"))])
async def run_now(
    db: Session = Depends(get_db), org_id: uuid.UUID = Depends(require_write_access)
) -> RunEvaluationResponse:
    pipeline = EvaluationPipeline(db)
    results = pipeline.run(org_id=org_id)
    evaluation_date = results[0].date if results else date_type.today()

    await connection_manager.broadcast(
        "performance",
        {"type": "signal_performance_ready", "date": str(evaluation_date), "evaluated_count": len(results)},
    )

    return RunEvaluationResponse(
        date=evaluation_date,
        evaluated_count=len(results),
        performance=[SignalPerformanceRead.model_validate(row) for row in results],
    )


@router.get("/alpha", response_model=AlphaScoresResponse, dependencies=[Depends(require_market_feature("research"))])
def get_alpha_scores(
    portfolio_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    org_id: uuid.UUID = Depends(get_current_org_id),
) -> AlphaScoresResponse:
    require_account(db, portfolio_id, org_id)
    rankings = alpha_engine.rank_signals(db, current_user.id, portfolio_id)
    return AlphaScoresResponse(portfolio_id=portfolio_id, rankings=[AlphaScoreEntry(**entry) for entry in rankings])


@ws_router.websocket("/ws/performance")
async def ws_performance(websocket: WebSocket, token: str | None = None, db: Session = Depends(get_db)) -> None:
    try:
        get_current_user_ws(token, db)
    except UnauthorizedError:
        await websocket.close(code=1008)
        return
    if not market_allows("research"):
        await websocket.close(code=1008)
        return

    await connection_manager.connect("performance", websocket)
    try:
        await websocket.send_json({"type": "snapshot"})
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        await connection_manager.disconnect("performance", websocket)
