import uuid
from datetime import date as date_type

from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect
from sqlalchemy.orm import Session

from app.markets.gating import market_allows, require_market_feature
from app.auth.dependencies import get_current_org_id, get_current_user_ws, require_write_access
from app.core.exceptions import UnauthorizedError
from app.db.session import get_db
from app.intelligence.pipeline import DailyIntelligencePipeline
from app.intelligence.repository import SignalRepository
from app.intelligence.schemas import HistorySignalsResponse, RunNowResponse, SignalRead, TodaySignalsResponse
from app.portfolio.service import require_account
from app.streaming.connection_manager import connection_manager

router = APIRouter(prefix="/intelligence", tags=["intelligence"], dependencies=[Depends(require_market_feature("research"))])
# Separate, unprefixed router for the WebSocket route: an APIRouter's `prefix` applies to every
# route registered on it, including `@router.websocket(...)`, so mounting this on `router` above
# would put it at /intelligence/ws/intelligence instead of the intended top-level /ws/intelligence
# (matching the sibling /ws/market, /ws/alerts, /ws/ai routes from the streaming package).
ws_router = APIRouter(tags=["intelligence"])


@router.get("/today", response_model=TodaySignalsResponse)
def get_today(
    portfolio_id: int, db: Session = Depends(get_db), org_id: uuid.UUID = Depends(get_current_org_id)
) -> TodaySignalsResponse:
    require_account(db, portfolio_id, org_id)
    repository = SignalRepository(db)
    signals = repository.get_latest(portfolio_id, org_id)
    return TodaySignalsResponse(
        date=signals[0].date if signals else None,
        signals=[SignalRead.model_validate(signal) for signal in signals],
    )


@router.get("/history", response_model=HistorySignalsResponse)
def get_history(
    portfolio_id: int,
    asset: str | None = None,
    limit: int = 90,
    db: Session = Depends(get_db),
    org_id: uuid.UUID = Depends(get_current_org_id),
) -> HistorySignalsResponse:
    require_account(db, portfolio_id, org_id)
    repository = SignalRepository(db)
    signals = repository.get_history(portfolio_id, org_id, asset, limit)
    return HistorySignalsResponse(signals=[SignalRead.model_validate(signal) for signal in signals])


@router.post("/run_now", response_model=RunNowResponse)
async def run_now(
    db: Session = Depends(get_db), org_id: uuid.UUID = Depends(require_write_access)
) -> RunNowResponse:
    pipeline = DailyIntelligencePipeline(db)
    signals = pipeline.run(org_id=org_id)
    run_date = signals[0].date if signals else date_type.today()

    await connection_manager.broadcast(
        "intelligence",
        {"type": "daily_signals_ready", "date": str(run_date), "signal_count": len(signals)},
    )

    return RunNowResponse(
        date=run_date,
        signals_generated=len(signals),
        signals=[SignalRead.model_validate(signal) for signal in signals],
    )


@ws_router.websocket("/ws/intelligence")
async def ws_intelligence(websocket: WebSocket, token: str | None = None, db: Session = Depends(get_db)) -> None:
    try:
        get_current_user_ws(token, db)
    except UnauthorizedError:
        await websocket.close(code=1008)
        return
    if not market_allows("research"):
        await websocket.close(code=1008)
        return

    await connection_manager.connect("intelligence", websocket)
    try:
        await websocket.send_json({"type": "snapshot"})
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        await connection_manager.disconnect("intelligence", websocket)
