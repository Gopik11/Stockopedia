import uuid
from datetime import datetime

from sqlalchemy.orm import Session

from app import entitlements as entitlements_module
from app.core.exceptions import NotFoundError, PaymentRequiredError, ValidationAppError
from app.db.models.account import Account
from app.db.models.organization import Organization
from app.db.models.trade import Trade, TradeType
from app.portfolio import crud
from app.portfolio.schemas import AccountCreate, CSVIngestResult, CSVIngestRowError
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
) -> Trade:
    require_account(db, account_id, org_id)
    instrument = crud.get_or_create_instrument(db, symbol)

    if trade_type == TradeType.SELL:
        position = crud.get_position(db, account_id, instrument.id)
        current_quantity = position.quantity if position is not None else 0.0
        if quantity > current_quantity:
            raise ValidationAppError(
                f"Cannot sell {quantity} of {instrument.symbol}: only {current_quantity} held"
            )

    trade = crud.create_trade(db, account_id, org_id, instrument.id, trade_type, quantity, price, fee, trade_date)
    crud.recompute_position_from_trades(db, account_id, org_id, instrument.id)
    on_trade_recorded(db, account_id, org_id, instrument.id)
    return trade


def ingest_trades_csv(db: Session, file_bytes: bytes, org_id: uuid.UUID) -> CSVIngestResult:
    try:
        rows, parse_errors = parse_trades_csv(file_bytes)
    except ValueError as exc:
        raise ValidationAppError(str(exc)) from exc

    errors: list[CSVIngestRowError] = list(parse_errors)
    successful = 0

    for row in rows:
        try:
            record_trade(
                db,
                account_id=row["account_id"],
                symbol=row["symbol"],
                trade_type=row["trade_type"],
                quantity=row["quantity"],
                price=row["price"],
                fee=row["fee"],
                trade_date=row["trade_date"],
                org_id=org_id,
            )
            successful += 1
        except Exception as exc:
            db.rollback()
            errors.append(CSVIngestRowError(row_number=row["row_number"], error=str(exc)))

    total_rows = successful + len(errors)
    return CSVIngestResult(total_rows=total_rows, successful=successful, failed=len(errors), errors=errors)
