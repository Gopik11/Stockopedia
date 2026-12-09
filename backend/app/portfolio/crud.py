import uuid
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models.account import Account
from app.db.models.instrument import Instrument
from app.db.models.position import Position
from app.db.models.trade import Trade, TradeType
from app.markets.listings import split_listing
from app.markets.registry import get_market
from app.portfolio.schemas import AccountCreate, AccountUpdate, TradeUpdate


def create_account(db: Session, data: AccountCreate, org_id: uuid.UUID, user_id: uuid.UUID) -> Account:
    """`org_id` is the tenant key (stamped from the caller's JWT, never
    client-supplied); `user_id` is retained only as creator/audit metadata."""
    account = Account(
        name=data.name,
        broker=data.broker,
        base_currency=data.base_currency or get_market().currency,
        registration_type=data.registration_type,
        lot_method=data.lot_method,
        org_id=org_id,
        user_id=user_id,
    )
    db.add(account)
    db.commit()
    db.refresh(account)
    return account


def get_account(db: Session, account_id: int) -> Account | None:
    return db.get(Account, account_id)


def get_account_by_name(db: Session, name: str, org_id: uuid.UUID) -> Account | None:
    return db.scalar(select(Account).where(Account.name == name, Account.org_id == org_id))


def list_accounts(db: Session, org_id: uuid.UUID) -> list[Account]:
    return list(db.scalars(select(Account).where(Account.org_id == org_id).order_by(Account.id)))


def list_all_accounts(db: Session) -> list[Account]:
    """Unscoped — used only by the background daily-intelligence pipeline, which
    runs for every user's accounts, not a single authenticated request."""
    return list(db.scalars(select(Account).order_by(Account.id)))


def update_account(db: Session, account: Account, data: AccountUpdate) -> Account:
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(account, field, value)
    db.commit()
    db.refresh(account)
    return account


def delete_account(db: Session, account: Account) -> None:
    db.delete(account)
    db.commit()


def get_or_create_instrument(db: Session, symbol: str, name: str | None = None) -> Instrument:
    symbol = symbol.upper().strip()
    instrument = db.scalar(select(Instrument).where(Instrument.symbol == symbol))
    if instrument is not None:
        return instrument
    exchange, _code = split_listing(symbol)  # NSE:/BSE: listings record their exchange
    instrument = Instrument(symbol=symbol, name=name or symbol, currency=get_market().currency, exchange=exchange)
    db.add(instrument)
    db.commit()
    db.refresh(instrument)
    return instrument


def get_position(db: Session, account_id: int, instrument_id: int) -> Position | None:
    return db.scalar(
        select(Position).where(Position.account_id == account_id, Position.instrument_id == instrument_id)
    )


def list_positions(db: Session, account_id: int | None = None, org_id: uuid.UUID | None = None) -> list[Position]:
    stmt = select(Position).order_by(Position.id)
    if account_id is not None:
        stmt = stmt.where(Position.account_id == account_id)
    elif org_id is not None:
        stmt = stmt.where(Position.org_id == org_id)
    return list(db.scalars(stmt))


def list_distinct_held_symbols(db: Session, org_id: uuid.UUID) -> list[str]:
    """Every symbol this org actually, currently holds (quantity != 0) across
    all of its accounts — the real, per-tenant answer to "what do I need
    price history for", as opposed to any fixed/curated ticker list."""
    stmt = (
        select(Instrument.symbol)
        .join(Position, Position.instrument_id == Instrument.id)
        .where(Position.org_id == org_id, Position.quantity != 0)
        .distinct()
    )
    return sorted(db.scalars(stmt))


def _replay_trades_into_position(trades: list[Trade]) -> tuple[float, float]:
    """Replays a chronologically-ordered trade list into `(quantity, avg_cost)`
    — the standard weighted-average-cost convention: a BUY updates the average
    cost using the incoming lot's price and quantity; a SELL reduces quantity
    without touching `avg_cost` (the realized gain/loss on that lot isn't
    tracked here — see the Holdings design notes in the backend README for
    why). Pure function, no DB access, so it's trivially unit-testable against
    a hand-built trade list."""
    quantity = 0.0
    avg_cost = 0.0
    for trade in trades:
        if trade.trade_type == TradeType.BUY:
            new_quantity = quantity + trade.quantity
            if new_quantity > 0:
                avg_cost = ((avg_cost * quantity) + (trade.price * trade.quantity)) / new_quantity
            quantity = new_quantity
        else:
            quantity = quantity - trade.quantity
    return quantity, avg_cost


def recompute_position_from_trades(db: Session, account_id: int, org_id: uuid.UUID, instrument_id: int) -> Position:
    """Recomputes `quantity`/`avg_cost` from the full, chronologically-ordered
    `Trade` ledger for this (account, instrument) pair, rather than
    incrementally mutating a running total on each new trade. `Trade` rows are
    never edited or deleted today, so this produces the same result an
    incremental update would — but replaying from the ledger is what makes the
    position provably correct rather than *assumed* correct, and it's what
    lets a future "edit/delete a trade" feature stay correct for free by
    simply calling this again, instead of needing its own reversal logic an
    incrementally-mutated position would otherwise require."""
    trades = list(
        db.scalars(
            select(Trade)
            .where(Trade.account_id == account_id, Trade.instrument_id == instrument_id)
            .order_by(Trade.trade_date, Trade.id)
        )
    )
    quantity, avg_cost = _replay_trades_into_position(trades)

    position = get_position(db, account_id, instrument_id)
    if position is None:
        position = Position(account_id=account_id, org_id=org_id, instrument_id=instrument_id, quantity=0.0, avg_cost=0.0)
        db.add(position)

    position.quantity = quantity
    position.avg_cost = avg_cost
    db.commit()
    db.refresh(position)
    return position


def create_trade(
    db: Session,
    account_id: int,
    org_id: uuid.UUID,
    instrument_id: int,
    trade_type: TradeType,
    quantity: float,
    price: float,
    fee: float,
    trade_date: datetime,
    broker: str | None = None,
) -> Trade:
    trade = Trade(
        account_id=account_id,
        org_id=org_id,
        instrument_id=instrument_id,
        trade_type=trade_type,
        quantity=quantity,
        price=price,
        fee=fee,
        trade_date=trade_date,
        broker=broker,
    )
    db.add(trade)
    db.commit()
    db.refresh(trade)
    return trade


def get_trade(db: Session, trade_id: int) -> Trade | None:
    return db.get(Trade, trade_id)


def update_trade(db: Session, trade: Trade, data: TradeUpdate) -> Trade:
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(trade, field, value)
    db.commit()
    db.refresh(trade)
    return trade


def delete_trade(db: Session, trade: Trade) -> None:
    db.delete(trade)
    db.commit()


def list_trades(db: Session, account_id: int | None = None, org_id: uuid.UUID | None = None) -> list[Trade]:
    stmt = select(Trade).order_by(Trade.id)
    if account_id is not None:
        stmt = stmt.where(Trade.account_id == account_id)
    elif org_id is not None:
        stmt = stmt.where(Trade.org_id == org_id)
    return list(db.scalars(stmt))
