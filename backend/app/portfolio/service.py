import uuid
from datetime import datetime

from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError, ValidationAppError
from app.db.models.account import Account
from app.db.models.trade import Trade, TradeType
from app.portfolio import crud
from app.portfolio.schemas import CSVIngestResult, CSVIngestRowError
from app.utils.csv_parser import parse_trades_csv


def require_account(db: Session, account_id: int, user_id: uuid.UUID) -> Account:
    account = crud.get_account(db, account_id)
    if account is None or account.user_id != user_id:
        # 404, not 403: don't reveal whether an account ID exists for another user.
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
    user_id: uuid.UUID,
) -> Trade:
    require_account(db, account_id, user_id)
    instrument = crud.get_or_create_instrument(db, symbol)

    if trade_type == TradeType.SELL:
        position = crud.get_position(db, account_id, instrument.id)
        current_quantity = position.quantity if position is not None else 0.0
        if quantity > current_quantity:
            raise ValidationAppError(
                f"Cannot sell {quantity} of {instrument.symbol}: only {current_quantity} held"
            )

    trade = crud.create_trade(db, account_id, instrument.id, trade_type, quantity, price, fee, trade_date)
    crud.recompute_position_from_trades(db, account_id, instrument.id)
    return trade


def ingest_trades_csv(db: Session, file_bytes: bytes, user_id: uuid.UUID) -> CSVIngestResult:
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
                user_id=user_id,
            )
            successful += 1
        except Exception as exc:
            db.rollback()
            errors.append(CSVIngestRowError(row_number=row["row_number"], error=str(exc)))

    total_rows = successful + len(errors)
    return CSVIngestResult(total_rows=total_rows, successful=successful, failed=len(errors), errors=errors)
