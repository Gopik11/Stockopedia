import uuid

from fastapi import APIRouter, Depends, File, Query, UploadFile

from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_org_id, get_current_user, require_write_access
from app.db.models.user import User
from app.db.session import get_db
from app.portfolio import crud, service
from app.portfolio.holdings import build_portfolio_market_summary
from app.portfolio.signals import portfolio_signals
from app.portfolio.schemas import (
    PortfolioSignalsResponse,
    AccountCreate,
    AccountRead,
    AccountUpdate,
    CSVIngestResult,
    InstrumentRead,
    PortfolioMarketSummary,
    PositionRead,
    TradeCreate,
    TradeRead,
    TradeUpdate,
)

router = APIRouter(prefix="/portfolio", tags=["portfolio"])


@router.get("/instruments/search", response_model=list[InstrumentRead])
def search_instruments(
    q: str = Query("", max_length=40),
    limit: int = Query(15, ge=1, le=25),
    db: Session = Depends(get_db),
    _org_id: uuid.UUID = Depends(get_current_org_id),
) -> list[InstrumentRead]:
    """Autocomplete for the trade form — matches instruments already in the master."""
    return crud.search_instruments(db, q, limit=limit)


@router.post("/accounts", response_model=AccountRead, status_code=201)
def create_account(
    payload: AccountCreate,
    db: Session = Depends(get_db),
    org_id: uuid.UUID = Depends(get_current_org_id),
    user: User = Depends(require_write_access),
) -> AccountRead:
    return service.create_account(db, payload, org_id, user.id)


@router.get("/accounts", response_model=list[AccountRead])
def list_accounts(db: Session = Depends(get_db), org_id: uuid.UUID = Depends(get_current_org_id)) -> list[AccountRead]:
    return crud.list_accounts(db, org_id)


@router.get("/accounts/{account_id}", response_model=AccountRead)
def get_account(
    account_id: int,
    db: Session = Depends(get_db),
    org_id: uuid.UUID = Depends(get_current_org_id),
) -> AccountRead:
    return service.get_account(db, account_id, org_id)


@router.put("/accounts/{account_id}", response_model=AccountRead)
def update_account(
    account_id: int,
    payload: AccountUpdate,
    db: Session = Depends(get_db),
    org_id: uuid.UUID = Depends(get_current_org_id),
    _user: User = Depends(require_write_access),
) -> AccountRead:
    return service.update_account(db, account_id, org_id, payload)


@router.delete("/accounts/{account_id}", status_code=204)
def delete_account(
    account_id: int,
    db: Session = Depends(get_db),
    org_id: uuid.UUID = Depends(get_current_org_id),
    _user: User = Depends(require_write_access),
) -> None:
    service.delete_account(db, account_id, org_id)


@router.get("/positions", response_model=list[PositionRead])
def list_positions(
    account_id: int | None = None,
    db: Session = Depends(get_db),
    org_id: uuid.UUID = Depends(get_current_org_id),
) -> list[PositionRead]:
    return service.list_positions(db, account_id, org_id)


@router.get("/positions/summary", response_model=PortfolioMarketSummary)
def get_positions_summary(
    account_id: int | None = None,
    db: Session = Depends(get_db),
    org_id: uuid.UUID = Depends(get_current_org_id),
) -> PortfolioMarketSummary:
    return build_portfolio_market_summary(db, org_id, account_id)


@router.get("/signals", response_model=PortfolioSignalsResponse)
def get_portfolio_signals(
    account_id: int | None = None,
    db: Session = Depends(get_db),
    org_id: uuid.UUID = Depends(get_current_org_id),
) -> PortfolioSignalsResponse:
    return portfolio_signals(db, org_id, account_id)


@router.post("/trades", response_model=TradeRead, status_code=201)
def create_trade(
    payload: TradeCreate,
    db: Session = Depends(get_db),
    org_id: uuid.UUID = Depends(get_current_org_id),
    _user: User = Depends(require_write_access),
) -> TradeRead:
    return service.record_trade(db, payload, org_id)


@router.get("/trades", response_model=list[TradeRead])
def list_trades(
    account_id: int | None = None,
    db: Session = Depends(get_db),
    org_id: uuid.UUID = Depends(get_current_org_id),
) -> list[TradeRead]:
    return service.list_trades(db, account_id, org_id)


@router.patch("/trades/{trade_id}", response_model=TradeRead)
def update_trade(
    trade_id: int,
    payload: TradeUpdate,
    db: Session = Depends(get_db),
    org_id: uuid.UUID = Depends(get_current_org_id),
    _user: User = Depends(require_write_access),
) -> TradeRead:
    return service.update_trade(db, trade_id, org_id, payload)


@router.delete("/trades/{trade_id}", status_code=204)
def delete_trade(
    trade_id: int,
    db: Session = Depends(get_db),
    org_id: uuid.UUID = Depends(get_current_org_id),
    _user: User = Depends(require_write_access),
) -> None:
    service.delete_trade(db, trade_id, org_id)


@router.post("/ingest/csv", response_model=CSVIngestResult)
async def ingest_csv(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    org_id: uuid.UUID = Depends(get_current_org_id),
    user: User = Depends(require_write_access),
) -> CSVIngestResult:
    return await service.ingest_csv(db, file, org_id, user.id)
