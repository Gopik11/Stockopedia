from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user_ws
from app.core.exceptions import UnauthorizedError
from app.db.session import get_db
from app.streaming.ai_monitor import ai_monitor
from app.streaming.connection_manager import connection_manager
from app.streaming.market_stream import market_stream

router = APIRouter(tags=["streaming"])


@router.websocket("/ws/market")
async def ws_market(websocket: WebSocket, token: str | None = None, db: Session = Depends(get_db)) -> None:
    try:
        get_current_user_ws(token, db)
    except UnauthorizedError:
        await websocket.close(code=1008)
        return

    await connection_manager.connect("market", websocket)
    try:
        await websocket.send_json({"type": "snapshot", "prices": market_stream.snapshot()})
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        await connection_manager.disconnect("market", websocket)


@router.websocket("/ws/alerts")
async def ws_alerts(websocket: WebSocket, token: str | None = None, db: Session = Depends(get_db)) -> None:
    try:
        get_current_user_ws(token, db)
    except UnauthorizedError:
        await websocket.close(code=1008)
        return

    await connection_manager.connect("alerts", websocket)
    try:
        await websocket.send_json({"type": "snapshot", "events": market_stream.risk_engine.event_log[-20:]})
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        await connection_manager.disconnect("alerts", websocket)


@router.websocket("/ws/ai")
async def ws_ai(websocket: WebSocket, token: str | None = None, db: Session = Depends(get_db)) -> None:
    try:
        get_current_user_ws(token, db)
    except UnauthorizedError:
        await websocket.close(code=1008)
        return

    await connection_manager.connect("ai", websocket)
    try:
        await websocket.send_json({"type": "snapshot", "latest": ai_monitor.latest()})
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        await connection_manager.disconnect("ai", websocket)
