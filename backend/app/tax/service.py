import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models.account import Account
from app.db.models.trade import Trade
from app.tax.lots import rebuild_lots_for_account_instrument


def on_trade_recorded(db: Session, account_id: int, org_id: uuid.UUID, instrument_id: int) -> None:
    """Called from `portfolio.service.record_trade` right after its existing
    `recompute_position_from_trades` call. Wash-sale detection is scoped to
    the whole workspace (a replacement buy in one account can retroactively
    flag — or clear — a loss closed in a *different* account), so a new
    trade for this instrument must rebuild every account in the org that has
    ever traded it, not just the account the trade was recorded against."""
    account_ids = set(
        db.scalars(
            select(Trade.account_id).where(Trade.org_id == org_id, Trade.instrument_id == instrument_id).distinct()
        )
    )
    account_ids.add(account_id)
    for affected_account_id in account_ids:
        rebuild_lots_for_account_instrument(db, affected_account_id, org_id, instrument_id)


def recompute_org(db: Session, org_id: uuid.UUID) -> int:
    """Rebuilds lots/closes/wash-flags for every (account, instrument) pair
    ever traded in the org, from the complete Trade history — used by
    `POST /tax/recompute` and doubling as the backfill mechanism for trades
    that predate this feature (there is no separate backfill migration).
    Returns the number of pairs rebuilt."""
    account_ids = list(db.scalars(select(Account.id).where(Account.org_id == org_id)))
    if not account_ids:
        return 0

    pairs = set(
        db.execute(
            select(Trade.account_id, Trade.instrument_id).where(Trade.account_id.in_(account_ids)).distinct()
        ).all()
    )
    for account_id, instrument_id in pairs:
        rebuild_lots_for_account_instrument(db, account_id, org_id, instrument_id)
    return len(pairs)
