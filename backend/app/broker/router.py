import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user, require_write_access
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
    org_id: uuid.UUID = Depends(require_write_access),
) -> BrokerConnectResponse:
    service.connect_broker(db, org_id, current_user.id, payload.account_id, payload.credentials)
    return BrokerConnectResponse(
        account_id=payload.account_id, connected=True, base_url=payload.credentials.base_url
    )


@router.post("/sync_positions", response_model=SyncPositionsResult)
def sync_positions(
    payload: SyncPositionsRequest,
    db: Session = Depends(get_db),
    org_id: uuid.UUID = Depends(require_write_access),
) -> SyncPositionsResult:
    return service.sync_positions(db, org_id, payload.account_id, payload.credentials)


@router.post("/sync_trades", response_model=SyncTradesResult)
def sync_trades(
    payload: SyncTradesRequest,
    db: Session = Depends(get_db),
    org_id: uuid.UUID = Depends(require_write_access),
) -> SyncTradesResult:
    return service.sync_trades(db, org_id, payload.account_id, payload.credentials)
