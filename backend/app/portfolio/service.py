import uuid
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import entitlements as entitlements_module
from app.core.exceptions import NotFoundError, PaymentRequiredError, ValidationAppError
from app.db.models.account import Account
from app.db.models.instrument import Instrument
from app.db.models.organization import Organization
from app.markets.listings import listing_symbol
from app.db.models.trade import Trade, TradeType
from app.portfolio import audit, crud
from app.portfolio.schemas import AccountCreate, CSVIngestResult, CSVIngestRowError, TradeUpdate
from app.tax.service import on_trade_recorded
from app.utils.csv_parser import parse_trades_csv


def create_account(db: Session, data: AccountCreate, org_id: uuid.UUID, user_id: uuid.UUID) -> Account:
    """Gated by the org's account_limit (Mini=1, auto-provisioned at
    registration; Enterprise gets whatever account_limit_override the
    platform admin set at provisioning) — the same seat_limit-style check
    `app.orgs.service.invite_member` uses for seats, applied to accounts."""
    org = db.get(Organization, org_id)
    ent = entitlements_module.resolve(db, org, user_id=user_id)
    if ent.account_limit is not None and ent.accounts_used >= ent.account_limit:
        raise PaymentRequiredError(
            "Account limit reached for this plan — contact us to raise it before adding another account",
            extra={"account_limit": ent.account_limit, "accounts_used": ent.accounts_used},
        )
    return crud.create_account(db, data, org_id, user_id)


def require_account(db: Session, account_id: int, org_id: uuid.UUID) -> Account:
    """The single ownership gate every account-scoped resource in this codebase
    goes through (portfolio, ai, intelligence, performance, reports,
    optimization, predictive, broker). `org_id` — not `user_id` — is the
    tenant key, so any member of the account's workspace passes this check,
    matching a firm workspace's members sharing the same books."""
    account = crud.get_account(db, account_id)
    if account is None or account.org_id != org_id:
        # 404, not 403: don't reveal whether an account ID exists for another workspace.
        raise NotFoundError(f"Account {account_id} not found")
    return account


def require_trade(db: Session, trade_id: int, org_id: uuid.UUID) -> Trade:
    trade = crud.get_trade(db, trade_id)
    if trade is None or trade.org_id != org_id:
        raise NotFoundError(f"Trade {trade_id} not found")
    return trade


def record_trade(
    db: Session,
    account_id: int,
    symbol: str,
    trade_type: TradeType,
    quantity: float,
    price: float,
    fee: float,
    trade_date: datetime,
    org_id: uuid.UUID,
    company_name: str | None = None,
    sector: str | None = None,
    exchange: str | None = None,
    broker: str | None = None,
    actor_user_id: uuid.UUID | None = None,
) -> Trade:
    account = require_account(db, account_id, org_id)
    # India stores each exchange listing separately (NSE:/BSE:); the exchange
    # column picks which one a bare symbol means.
    symbol = listing_symbol(symbol, exchange)
    instrument = crud.get_or_create_instrument(db, symbol, name=company_name)
    _fill_instrument_details(db, instrument, company_name, sector, exchange)
    if broker and not account.broker:
        account.broker = broker
        db.commit()

    if trade_type == TradeType.SELL:
        position = crud.get_position(db, account_id, instrument.id)
        current_quantity = position.quantity if position is not None else 0.0
        if quantity > current_quantity:
            raise ValidationAppError(
                f"Cannot sell {quantity} of {instrument.symbol}: only {current_quantity} held"
            )

    trade = crud.create_trade(
        db, account_id, org_id, instrument.id, trade_type, quantity, price, fee, trade_date, broker=broker
    )
    crud.recompute_position_from_trades(db, account_id, org_id, instrument.id)
    on_trade_recorded(db, account_id, org_id, instrument.id)
    audit.log_trade_event(
        db,
        org_id=org_id,
        action="trade.create",
        trade_id=trade.id,
        actor_user_id=actor_user_id,
        meta={
            "account_id": account_id,
            "symbol": instrument.symbol,
            "trade_type": trade_type.value if hasattr(trade_type, "value") else str(trade_type),
            "quantity": quantity,
            "price": price,
        },
    )
    return trade


def update_trade(
    db: Session,
    trade_id: int,
    payload: TradeUpdate,
    org_id: uuid.UUID,
    actor_user_id: uuid.UUID | None = None,
) -> Trade:
    """Correct a recorded trade and rebuild the position from the ledger."""
    trade = require_trade(db, trade_id, org_id)
    account_id = trade.account_id
    instrument_id = trade.instrument_id
    before = {
        "trade_type": trade.trade_type.value if hasattr(trade.trade_type, "value") else str(trade.trade_type),
        "quantity": trade.quantity,
        "price": trade.price,
        "fee": trade.fee,
    }

    trade = crud.update_trade(db, trade, payload)

    # Re-validate sell quantity against the recomputed book would require a
    # temporary replay; for now we recompute and let a negative quantity
    # surface as an inconsistent book the user can further correct.
    crud.recompute_position_from_trades(db, account_id, org_id, instrument_id)
    on_trade_recorded(db, account_id, org_id, instrument_id)
    audit.log_trade_event(
        db,
        org_id=org_id,
        action="trade.update",
        trade_id=trade.id,
        actor_user_id=actor_user_id,
        meta={"account_id": account_id, "before": before, "fields": payload.model_dump(exclude_unset=True)},
    )
    return trade


def delete_trade(
    db: Session, trade_id: int, org_id: uuid.UUID, actor_user_id: uuid.UUID | None = None
) -> None:
    """Remove a trade from the ledger and rebuild the position."""
    trade = require_trade(db, trade_id, org_id)
    account_id = trade.account_id
    instrument_id = trade.instrument_id
    snapshot = {
        "account_id": account_id,
        "instrument_id": instrument_id,
        "trade_type": trade.trade_type.value if hasattr(trade.trade_type, "value") else str(trade.trade_type),
        "quantity": trade.quantity,
        "price": trade.price,
    }
    crud.delete_trade(db, trade)
    crud.recompute_position_from_trades(db, account_id, org_id, instrument_id)
    on_trade_recorded(db, account_id, org_id, instrument_id)
    audit.log_trade_event(
        db,
        org_id=org_id,
        action="trade.delete",
        trade_id=trade_id,
        actor_user_id=actor_user_id,
        meta=snapshot,
    )


def _fill_instrument_details(
    db: Session, instrument: Instrument, company_name: str | None, sector: str | None, exchange: str | None
) -> None:
    """Fill in what the instrument doesn't know yet — never overwrite data
    that's already there (e.g. a sector from fundamentals classification)."""
    changed = False
    if company_name and instrument.name == instrument.symbol:
        instrument.name, changed = company_name.strip(), True
    if sector and not instrument.sector:
        instrument.sector, changed = sector.strip(), True
    if exchange and not instrument.exchange:
        instrument.exchange, changed = exchange.strip().upper(), True
    if changed:
        db.commit()


def _resolve_account_id(
    db: Session, row: dict, org_id: uuid.UUID, user_id: uuid.UUID | None, created: list[str]
) -> int:
    """A row's account: its numeric account_id, or its Account name — matched
    case-insensitively within the workspace, and created (subject to the
    plan's account limit) when it doesn't exist yet."""
    if row["account_id"] is not None:
        return row["account_id"]
    name = row["account_name"].strip()
    account = db.scalar(
        select(Account).where(Account.org_id == org_id, func.lower(Account.name) == name.lower())
    )
    if account is not None:
        return account.id
    if user_id is None:
        raise ValidationAppError(f"Account '{name}' doesn't exist")
    account = create_account(db, AccountCreate(name=name, broker=row.get("broker")), org_id, user_id)
    created.append(account.name)
    return account.id


def ingest_trades_csv(
    db: Session, file_bytes: bytes, org_id: uuid.UUID, user_id: uuid.UUID | None = None
) -> CSVIngestResult:
    try:
        rows, parse_errors = parse_trades_csv(file_bytes)
    except ValueError as exc:
        raise ValidationAppError(str(exc)) from exc

    errors: list[CSVIngestRowError] = list(parse_errors)
    accounts_created: list[str] = []
    successful = 0

    # Oldest first (buys before sells on the same day), whatever order the
    # file lists them in — exports are often newest-first, and a sell can't
    # be recorded before the buy it closes.
    rows.sort(key=lambda r: (r["trade_date"], 0 if r["trade_type"] == TradeType.BUY else 1, r["row_number"]))

    for row in rows:
        try:
            account_id = _resolve_account_id(db, row, org_id, user_id, accounts_created)
            record_trade(
                db,
                account_id=account_id,
                symbol=row["symbol"],
                trade_type=row["trade_type"],
                quantity=row["quantity"],
                price=row["price"],
                fee=row["fee"],
                trade_date=row["trade_date"],
                org_id=org_id,
                company_name=row["company_name"],
                sector=row["sector"],
                exchange=row["exchange"],
                broker=row["broker"],
                actor_user_id=user_id,
            )
            successful += 1
        except Exception as exc:
            db.rollback()
            errors.append(CSVIngestRowError(row_number=row["row_number"], error=str(exc)))

    errors.sort(key=lambda e: e.row_number)
    total_rows = successful + len(errors)
    return CSVIngestResult(
        total_rows=total_rows,
        successful=successful,
        failed=len(errors),
        errors=errors,
        accounts_created=accounts_created,
    )
