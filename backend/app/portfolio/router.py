import uuid

from fastapi import APIRouter, Depends, File, UploadFile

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
    PortfolioMarketSummary,
    PositionRead,
    TradeCreate,
    TradeRead,
    TradeUpdate,
)

router = APIRouter(prefix="/portfolio", tags=["portfolio"])


@router.post("/accounts", response_model=AccountRead, status_code=201)
def create_account(
    payload: AccountCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    org_id: uuid.UUID = Depends(require_write_access),
) -> AccountRead:
    account = service.create_account(db, payload, org_id, current_user.id)
    return AccountRead.model_validate(account)


@router.get("/accounts", response_model=list[AccountRead])
def list_accounts(db: Session = Depends(get_db), org_id: uuid.UUID = Depends(get_current_org_id)) -> list[AccountRead]:
    return [AccountRead.model_validate(a) for a in crud.list_accounts(db, org_id)]


@router.get("/accounts/{account_id}", response_model=AccountRead)
def get_account(
    account_id: int, db: Session = Depends(get_db), org_id: uuid.UUID = Depends(get_current_org_id)
) -> AccountRead:
    account = service.require_account(db, account_id, org_id)
    return AccountRead.model_validate(account)


@router.put("/accounts/{account_id}", response_model=AccountRead)
def update_account(
    account_id: int,
    payload: AccountUpdate,
    db: Session = Depends(get_db),
    org_id: uuid.UUID = Depends(require_write_access),
) -> AccountRead:
    account = service.require_account(db, account_id, org_id)
    account = crud.update_account(db, account, payload)
    return AccountRead.model_validate(account)


@router.delete("/accounts/{account_id}", status_code=204)
def delete_account(
    account_id: int, db: Session = Depends(get_db), org_id: uuid.UUID = Depends(require_write_access)
) -> None:
    account = service.require_account(db, account_id, org_id)
    crud.delete_account(db, account)


@router.get("/positions", response_model=list[PositionRead])
def list_positions(
    account_id: int | None = None,
    db: Session = Depends(get_db),
    org_id: uuid.UUID = Depends(get_current_org_id),
) -> list[PositionRead]:
    if account_id is not None:
        service.require_account(db, account_id, org_id)
    return [PositionRead.model_validate(p) for p in crud.list_positions(db, account_id, org_id)]


@router.get("/positions/summary", response_model=PortfolioMarketSummary)
def get_positions_summary(
    account_id: int | None = None,
    db: Session = Depends(get_db),
    org_id: uuid.UUID = Depends(get_current_org_id),
) -> PortfolioMarketSummary:
    if account_id is not None:
        service.require_account(db, account_id, org_id)
    positions = crud.list_positions(db, account_id, org_id)
    return build_portfolio_market_summary(db, positions)


@router.get("/signals", response_model=PortfolioSignalsResponse)
def get_portfolio_signals(
    account_id: int | None = None,
    db: Session = Depends(get_db),
    org_id: uuid.UUID = Depends(get_current_org_id),
) -> PortfolioSignalsResponse:
    """Explainable signals per holding (momentum, volatility band, trend,
    valuation context, ATR price range), the market regime and an attention
    list; Buy/Hold/Sell only where the deployment enables recommendations.
    See app.portfolio.signals for every rule and threshold."""
    if account_id is not None:
        service.require_account(db, account_id, org_id)
    positions = crud.list_positions(db, account_id, org_id)
    summary = build_portfolio_market_summary(db, positions)
    return PortfolioSignalsResponse(**portfolio_signals(db, summary))


@router.post("/trades", response_model=TradeRead, status_code=201)
def create_trade(
    payload: TradeCreate, db: Session = Depends(get_db), org_id: uuid.UUID = Depends(require_write_access)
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
        org_id=org_id,
        company_name=payload.company_name,
        sector=payload.sector,
        exchange=payload.exchange,
        broker=payload.broker,
    )
    return TradeRead.model_validate(trade)


@router.get("/trades", response_model=list[TradeRead])
def list_trades(
    account_id: int | None = None,
    db: Session = Depends(get_db),
    org_id: uuid.UUID = Depends(get_current_org_id),
) -> list[TradeRead]:
    if account_id is not None:
        service.require_account(db, account_id, org_id)
    return [TradeRead.model_validate(t) for t in crud.list_trades(db, account_id, org_id)]


@router.patch("/trades/{trade_id}", response_model=TradeRead)
def update_trade(
    trade_id: int,
    payload: TradeUpdate,
    db: Session = Depends(get_db),
    org_id: uuid.UUID = Depends(require_write_access),
) -> TradeRead:
    """Correct quantity, price, fee, date or type on an existing trade.
    The position is rebuilt from the full trade ledger after the change."""
    trade = service.update_trade(db, trade_id, payload, org_id)
    return TradeRead.model_validate(trade)


@router.delete("/trades/{trade_id}", status_code=204)
def delete_trade(
    trade_id: int,
    db: Session = Depends(get_db),
    org_id: uuid.UUID = Depends(require_write_access),
) -> None:
    """Remove a trade from the ledger and rebuild the affected position."""
    service.delete_trade(db, trade_id, org_id)


@router.post("/ingest/csv", response_model=CSVIngestResult)
async def ingest_csv(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    org_id: uuid.UUID = Depends(require_write_access),
) -> CSVIngestResult:
    """Trades from a CSV: StockNova's template or a broker-style export
    (Transaction_Date, Transaction_Type, Stock_Symbol, Company_Name, Sector,
    Quantity, Price_INR, Exchange, Broker, Account) — see
    app.utils.csv_parser. Accounts named in the file are created if missing."""
    file_bytes = await file.read()
    return service.ingest_trades_csv(db, file_bytes, org_id, user_id=current_user.id)
