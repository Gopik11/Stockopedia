import uuid

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.markets.gating import require_market_feature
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
from app.core.config import settings
from app.core.exceptions import ForbiddenError
from app.db.models.user import User
from app.db.session import get_db

router = APIRouter(prefix="/broker", tags=["broker"], dependencies=[Depends(require_market_feature("broker_import"))])


def _require_https(request: Request) -> None:
    """Real broker API credentials are about to be encrypted and stored
    (app.broker.encryption) — refuse to accept them over a connection this
    process can't tell is TLS-protected, rather than trusting the caller.
    `X-Forwarded-Proto` covers the normal case of a TLS-terminating reverse
    proxy in front of plain-HTTP uvicorn (see the README's TLS section);
    STOCKNOVA_ALLOW_INSECURE_BROKER is the explicit, documented local-dev
    escape hatch, never meant for production."""
    if settings.STOCKNOVA_ALLOW_INSECURE_BROKER:
        return
    forwarded_proto = request.headers.get("x-forwarded-proto", "").lower()
    if request.url.scheme == "https" or forwarded_proto == "https":
        return
    raise ForbiddenError(
        "Broker connect requires HTTPS (or a proxy setting X-Forwarded-Proto: https) — "
        "refusing to accept broker credentials over an unencrypted connection"
    )


@router.post("/connect", response_model=BrokerConnectResponse)
def connect(
    payload: BrokerConnectRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    org_id: uuid.UUID = Depends(require_write_access),
) -> BrokerConnectResponse:
    _require_https(request)
    service.connect_broker(db, org_id, current_user.id, payload.account_id, payload.credentials)
    return BrokerConnectResponse(
        account_id=payload.account_id, connected=True, base_url=payload.credentials.base_url
    )


@router.post("/sync_positions", response_model=SyncPositionsResult)
def sync_positions(
    payload: SyncPositionsRequest,
    request: Request,
    db: Session = Depends(get_db),
    org_id: uuid.UUID = Depends(require_write_access),
) -> SyncPositionsResult:
    if payload.credentials is not None:
        _require_https(request)
    return service.sync_positions(db, org_id, payload.account_id, payload.credentials)


@router.post("/sync_trades", response_model=SyncTradesResult)
def sync_trades(
    payload: SyncTradesRequest,
    request: Request,
    db: Session = Depends(get_db),
    org_id: uuid.UUID = Depends(require_write_access),
) -> SyncTradesResult:
    if payload.credentials is not None:
        _require_https(request)
    return service.sync_trades(db, org_id, payload.account_id, payload.credentials)
