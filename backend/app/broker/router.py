from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user
from app.broker import service
from app.broker.schemas import (
    BrokerConnectRequest,
    BrokerConnectResponse,
    SyncPositionsRequest,
    SyncPositionsResult,
    SyncTradesRequest,
    SyncTradesResult,
)
from app.db.models.user import User
from app.db.session import get_db

router = APIRouter(prefix="/broker", tags=["broker"])


@router.post("/connect", response_model=BrokerConnectResponse)
def connect(
    payload: BrokerConnectRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> BrokerConnectResponse:
    service.connect_broker(db, current_user.id, payload.account_id, payload.credentials)
    return BrokerConnectResponse(
        account_id=payload.account_id, connected=True, base_url=payload.credentials.base_url
    )


@router.post("/sync_positions", response_model=SyncPositionsResult)
def sync_positions(
    payload: SyncPositionsRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> SyncPositionsResult:
    return service.sync_positions(db, current_user.id, payload.account_id, payload.credentials)


@router.post("/sync_trades", response_model=SyncTradesResult)
def sync_trades(
    payload: SyncTradesRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> SyncTradesResult:
    return service.sync_trades(db, current_user.id, payload.account_id, payload.credentials)
