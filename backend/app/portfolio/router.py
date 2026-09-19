from fastapi import APIRouter, Depends, File, UploadFile

from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user
from app.db.models.user import User
from app.db.session import get_db
from app.portfolio import crud, service
from app.portfolio.holdings import build_portfolio_market_summary
from app.portfolio.schemas import (
    AccountCreate,
    AccountRead,
    AccountUpdate,
    CSVIngestResult,
    PortfolioMarketSummary,
    PositionRead,
    TradeCreate,
    TradeRead,
)

router = APIRouter(prefix="/portfolio", tags=["portfolio"])


@router.post("/accounts", response_model=AccountRead, status_code=201)
def create_account(
    payload: AccountCreate, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)
) -> AccountRead:
    account = crud.create_account(db, payload, current_user.id)
    return AccountRead.model_validate(account)


@router.get("/accounts", response_model=list[AccountRead])
def list_accounts(
    db: Session = Depends(get_db), current_user: User = Depends(get_current_user)
) -> list[AccountRead]:
    return [AccountRead.model_validate(a) for a in crud.list_accounts(db, current_user.id)]


@router.get("/accounts/{account_id}", response_model=AccountRead)
def get_account(
    account_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)
) -> AccountRead:
    account = service.require_account(db, account_id, current_user.id)
    return AccountRead.model_validate(account)


@router.put("/accounts/{account_id}", response_model=AccountRead)
def update_account(
    account_id: int,
    payload: AccountUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AccountRead:
    account = service.require_account(db, account_id, current_user.id)
    account = crud.update_account(db, account, payload)
    return AccountRead.model_validate(account)


@router.delete("/accounts/{account_id}", status_code=204)
def delete_account(
    account_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)
) -> None:
    account = service.require_account(db, account_id, current_user.id)
    crud.delete_account(db, account)


@router.get("/positions", response_model=list[PositionRead])
def list_positions(
    account_id: int | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[PositionRead]:
    if account_id is not None:
        service.require_account(db, account_id, current_user.id)
    return [PositionRead.model_validate(p) for p in crud.list_positions(db, account_id, current_user.id)]


@router.get("/positions/summary", response_model=PortfolioMarketSummary)
def get_positions_summary(
    account_id: int | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> PortfolioMarketSummary:
    if account_id is not None:
        service.require_account(db, account_id, current_user.id)
    positions = crud.list_positions(db, account_id, current_user.id)
    return build_portfolio_market_summary(db, positions)


@router.post("/trades", response_model=TradeRead, status_code=201)
def create_trade(
    payload: TradeCreate, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)
) -> TradeRead:
    trade = service.record_trade(
        db,
        account_id=payload.account_id,
        symbol=payload.symbol,
        trade_type=payload.trade_type,
        quantity=payload.quantity,
        price=payload.price,
        fee=payload.fee,
        trade_date=payload.trade_date,
        user_id=current_user.id,
    )
    return TradeRead.model_validate(trade)


@router.get("/trades", response_model=list[TradeRead])
def list_trades(
    account_id: int | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[TradeRead]:
    if account_id is not None:
        service.require_account(db, account_id, current_user.id)
    return [TradeRead.model_validate(t) for t in crud.list_trades(db, account_id, current_user.id)]


@router.post("/ingest/csv", response_model=CSVIngestResult)
async def ingest_csv(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> CSVIngestResult:
    file_bytes = await file.read()
    return service.ingest_trades_csv(db, file_bytes, current_user.id)
