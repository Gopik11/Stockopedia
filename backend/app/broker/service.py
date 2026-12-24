import uuid
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.broker.client import AlpacaClient
from app.broker.credential_repository import BrokerCredentialRepository
from app.broker.schemas import (
    BrokerCredentials,
    SyncedPosition,
    SyncedTrade,
    SyncPositionsResult,
    SyncTradesResult,
)
from app.core.exceptions import ExternalServiceError
from app.db.models.position import Position
from app.db.models.trade import Trade, TradeType
from app.portfolio import crud
from app.portfolio.service import require_account


def connect_broker(db: Session, org_id: uuid.UUID, user_id: uuid.UUID, account_id: int, credentials: BrokerCredentials) -> None:
    require_account(db, account_id, org_id)
    BrokerCredentialRepository(db).upsert(org_id, user_id, account_id, credentials)


def _resolve_credentials(
    db: Session, org_id: uuid.UUID, account_id: int, credentials: BrokerCredentials | None
) -> BrokerCredentials:
    resolved = credentials or BrokerCredentialRepository(db).get(org_id, account_id)
    if resolved is None:
        raise ExternalServiceError(
            f"No broker credentials stored for account {account_id}; call /broker/connect first "
            "or include credentials in the request"
        )
    return resolved


def sync_positions(
    db: Session, org_id: uuid.UUID, account_id: int, credentials: BrokerCredentials | None = None
) -> SyncPositionsResult:
    require_account(db, account_id, org_id)
    resolved_credentials = _resolve_credentials(db, org_id, account_id, credentials)
    client = AlpacaClient(resolved_credentials)

    synced: list[SyncedPosition] = []
    errors: list[str] = []

    try:
        raw_positions = client.get_positions()
    except ExternalServiceError as exc:
        return SyncPositionsResult(account_id=account_id, synced=[], errors=[str(exc)])

    for raw in raw_positions:
        try:
            symbol = raw["symbol"].upper()
            quantity = float(raw["qty"])
            avg_cost = float(raw["avg_entry_price"])
            instrument = crud.get_or_create_instrument(db, symbol)
            position = crud.get_position(db, account_id, instrument.id)
            if position is None:
                position = Position(account_id=account_id, org_id=org_id, instrument_id=instrument.id, quantity=0.0, avg_cost=0.0)
                db.add(position)
            position.quantity = quantity
            position.avg_cost = avg_cost
            db.commit()
            synced.append(SyncedPosition(symbol=symbol, quantity=quantity, avg_cost=avg_cost))
        except (KeyError, ValueError, TypeError) as exc:
            db.rollback()
            errors.append(f"Failed to sync position {raw.get('symbol', '?')}: {exc}")

    return SyncPositionsResult(account_id=account_id, synced=synced, errors=errors)


def sync_trades(
    db: Session, org_id: uuid.UUID, account_id: int, credentials: BrokerCredentials | None = None
) -> SyncTradesResult:
    require_account(db, account_id, org_id)
    resolved_credentials = _resolve_credentials(db, org_id, account_id, credentials)
    client = AlpacaClient(resolved_credentials)

    synced: list[SyncedTrade] = []
    errors: list[str] = []

    try:
        raw_orders = client.get_orders(status="closed")
    except ExternalServiceError as exc:
        return SyncTradesResult(account_id=account_id, synced=[], errors=[str(exc)])

    for raw in raw_orders:
        try:
            if raw.get("filled_qty") in (None, "0", "0.0"):
                continue
            order_id = str(raw["id"])
            if not order_id:
                raise ValueError("Broker order is missing its id")
            existing = db.scalar(
                select(Trade).where(
                    Trade.account_id == account_id,
                    Trade.broker == "alpaca",
                    Trade.external_order_id == order_id,
                )
            )
            if existing is not None:
                continue

            symbol = raw["symbol"].upper()
            if raw["side"] not in ("buy", "sell"):
                raise ValueError(f"Unsupported broker order side: {raw['side']}")
            trade_type = TradeType.BUY if raw["side"] == "buy" else TradeType.SELL
            quantity = float(raw["filled_qty"])
            price = float(raw["filled_avg_price"])
            if quantity <= 0 or price <= 0:
                raise ValueError("Filled quantity and average price must be positive")
            trade_date = datetime.fromisoformat(raw["filled_at"].replace("Z", "+00:00"))

            instrument = crud.get_or_create_instrument(db, symbol)
            trade = Trade(
                account_id=account_id,
                org_id=org_id,
                instrument_id=instrument.id,
                trade_type=trade_type,
                quantity=quantity,
                price=price,
                fee=0.0,
                trade_date=trade_date,
                broker="alpaca",
                external_order_id=order_id,
            )
            db.add(trade)
            try:
                db.commit()
            except IntegrityError:
                # Another concurrent sync won the unique-key race. The broker
                # order is already represented; rollback and treat as duplicate.
                db.rollback()
                continue
            crud.recompute_position_from_trades(db, account_id, org_id, instrument.id)
            synced.append(
                SyncedTrade(
                    symbol=symbol,
                    trade_type=trade_type.value,
                    quantity=quantity,
                    price=price,
                    trade_date=trade_date,
                )
            )
        except (KeyError, ValueError, TypeError) as exc:
            db.rollback()
            errors.append(f"Failed to sync order {raw.get('id', '?')}: {exc}")

    return SyncTradesResult(account_id=account_id, synced=synced, errors=errors)
