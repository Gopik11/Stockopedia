from datetime import date as date_type

from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect
from sqlalchemy.orm import Session
from starlette.responses import Response

from app.auth.dependencies import get_current_user, get_current_user_ws
from app.core.exceptions import NotFoundError, UnauthorizedError
from app.db.models.user import User
from app.db.session import get_db
from app.portfolio import crud
from app.portfolio.service import require_account
from app.reports.pdf_builder import generate_weekly_report_pdf
from app.reports.report_builder import WeeklyReportBuilder
from app.reports.repository import WeeklyReportRepository, to_read
from app.reports.schemas import HistoryReportResponse, LatestReportResponse, RunNowResponse
from app.streaming.connection_manager import connection_manager

router = APIRouter(prefix="/reports", tags=["reports"])
# Separate, unprefixed router for the WebSocket route — same reason
# `app/intelligence/router.py` and `app/performance/router.py` split
# `router`/`ws_router`: an `APIRouter`'s `prefix` applies to
# `@router.websocket(...)` too, so mounting this on `router` above would put it at
# /reports/ws/reports instead of /ws/reports.
ws_router = APIRouter(tags=["reports"])


@router.get("/latest", response_model=LatestReportResponse)
def get_latest(
    portfolio_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)
) -> LatestReportResponse:
    require_account(db, portfolio_id, current_user.id)
    repository = WeeklyReportRepository(db)
    record = repository.get_latest(portfolio_id, current_user.id)
    return LatestReportResponse(report=to_read(record) if record else None)


@router.get("/history", response_model=HistoryReportResponse)
def get_history(
    portfolio_id: int,
    limit: int = 52,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> HistoryReportResponse:
    require_account(db, portfolio_id, current_user.id)
    repository = WeeklyReportRepository(db)
    records = repository.get_history(portfolio_id, current_user.id, limit)
    return HistoryReportResponse(reports=[to_read(record) for record in records])


@router.post("/run_now", response_model=RunNowResponse)
async def run_now(
    db: Session = Depends(get_db), current_user: User = Depends(get_current_user)
) -> RunNowResponse:
    builder = WeeklyReportBuilder(db)
    repository = WeeklyReportRepository(db)
    accounts = crud.list_accounts(db, current_user.id)

    created = []
    for account in accounts:
        report = builder.build(account)
        pdf_bytes = generate_weekly_report_pdf(report)
        record = repository.upsert(
            user_id=account.user_id,
            portfolio_id=account.id,
            week_start=date_type.fromisoformat(report["week_start"]),
            week_end=date_type.fromisoformat(report["week_end"]),
            report_json=report,
            pdf_blob=pdf_bytes,
        )
        created.append(record)

    await connection_manager.broadcast("reports", {"type": "weekly_report_ready", "generated_count": len(created)})

    return RunNowResponse(generated_count=len(created), reports=[to_read(record) for record in created])


@router.get("/latest/pdf")
def get_latest_pdf(
    portfolio_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)
) -> Response:
    require_account(db, portfolio_id, current_user.id)
    repository = WeeklyReportRepository(db)
    record = repository.get_latest(portfolio_id, current_user.id)
    if record is None or record.pdf_blob is None:
        raise NotFoundError("No weekly report PDF available yet for this portfolio")

    filename = f"weekly-report-{record.week_start.isoformat()}-to-{record.week_end.isoformat()}.pdf"
    return Response(
        content=bytes(record.pdf_blob),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@ws_router.websocket("/ws/reports")
async def ws_reports(websocket: WebSocket, token: str | None = None, db: Session = Depends(get_db)) -> None:
    try:
        get_current_user_ws(token, db)
    except UnauthorizedError:
        await websocket.close(code=1008)
        return

    await connection_manager.connect("reports", websocket)
    try:
        await websocket.send_json({"type": "snapshot"})
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        await connection_manager.disconnect("reports", websocket)
