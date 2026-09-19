from datetime import date as date_type

from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user, get_current_user_ws
from app.core.exceptions import UnauthorizedError
from app.db.models.user import User
from app.db.session import get_db
from app.intelligence.pipeline import DailyIntelligencePipeline
from app.intelligence.repository import SignalRepository
from app.intelligence.schemas import HistorySignalsResponse, RunNowResponse, SignalRead, TodaySignalsResponse
from app.portfolio.service import require_account
from app.streaming.connection_manager import connection_manager

router = APIRouter(prefix="/intelligence", tags=["intelligence"])
# Separate, unprefixed router for the WebSocket route: an APIRouter's `prefix` applies to every
# route registered on it, including `@router.websocket(...)`, so mounting this on `router` above
# would put it at /intelligence/ws/intelligence instead of the intended top-level /ws/intelligence
# (matching the sibling /ws/market, /ws/alerts, /ws/ai routes from the streaming package).
ws_router = APIRouter(tags=["intelligence"])


@router.get("/today", response_model=TodaySignalsResponse)
def get_today(
    portfolio_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)
) -> TodaySignalsResponse:
    require_account(db, portfolio_id, current_user.id)
    repository = SignalRepository(db)
    signals = repository.get_latest(portfolio_id, current_user.id)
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
    current_user: User = Depends(get_current_user),
) -> HistorySignalsResponse:
    require_account(db, portfolio_id, current_user.id)
    repository = SignalRepository(db)
    signals = repository.get_history(portfolio_id, current_user.id, asset, limit)
    return HistorySignalsResponse(signals=[SignalRead.model_validate(signal) for signal in signals])


@router.post("/run_now", response_model=RunNowResponse)
async def run_now(
    db: Session = Depends(get_db), current_user: User = Depends(get_current_user)
) -> RunNowResponse:
    pipeline = DailyIntelligencePipeline(db)
    signals = pipeline.run(user_id=current_user.id)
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

    await connection_manager.connect("intelligence", websocket)
    try:
        await websocket.send_json({"type": "snapshot"})
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        await connection_manager.disconnect("intelligence", websocket)
