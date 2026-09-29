import uuid
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models.account import Account
from app.db.models.instrument import Instrument
from app.db.models.lot_close import LotClose
from app.db.models.trade import Trade, TradeType
from app.db.models.wash_sale_flag import WashSaleFlag

WASH_WINDOW = timedelta(days=30)
IRA_REGISTRATION_TYPES = {"ira_traditional", "ira_roth", "401k"}

# Bumped whenever the matching rule itself changes (window length, what counts
# as a replacement, etc.) — stamped on every LotClose (see app.tax.lots) so an
# export or UI can tell which rule version produced a given row.
ENGINE_VERSION = "wash-v1-same-symbol-61d"


def detect_wash_sales_for_close(db: Session, close: LotClose, org_id: uuid.UUID, symbol: str, exclude_trade_id: int) -> None:
    """Flags `close` (a loss — callers only invoke this for gain_loss < 0)
    against every OTHER same-symbol BUY anywhere in the workspace within the
    61-day window (sale date +/- 30 calendar days, both inclusive), per the
    spec. Gains and different symbols are never flagged here — callers
    enforce the former, `Instrument.symbol` equality enforces the latter.
    `exclude_trade_id` is the lot's own acquisition trade, which must never
    count as its own replacement.

    Each LotClose is evaluated independently against the full window, capped
    at that close's own qty — a sell that splits across several lots could
    in principle match the same replacement trade's shares against more than
    one resulting close. This is an accepted imprecision for a candidate/
    estimate tool (see app.tax's module docstring), not exact IRS-grade
    cross-lot deduplication."""
    window_start = close.sold_at - WASH_WINDOW
    window_end = close.sold_at + WASH_WINDOW

    replacement_trades = list(
        db.scalars(
            select(Trade)
            .join(Instrument, Trade.instrument_id == Instrument.id)
            .where(
                Trade.org_id == org_id,
                Instrument.symbol == symbol,
                Trade.trade_type == TradeType.BUY,
                Trade.id != exclude_trade_id,
                Trade.trade_date >= window_start,
                Trade.trade_date <= window_end,
            )
            .order_by(Trade.trade_date)
        )
    )
    if not replacement_trades:
        return

    matched_qty = 0.0
    for trade in replacement_trades:
        if matched_qty >= close.qty:
            break
        take = min(trade.quantity, close.qty - matched_qty)
        matched_qty += take
        db.add(
            WashSaleFlag(
                org_id=org_id,
                lot_close_id=close.id,
                replacement_trade_id=trade.id,
                replacement_account_id=trade.account_id,
            )
        )

    replacement_account_ids = {t.account_id for t in replacement_trades}
    replacement_accounts = list(db.scalars(select(Account).where(Account.id.in_(replacement_account_ids))))
    ira_trap = any(a.registration_type in IRA_REGISTRATION_TYPES for a in replacement_accounts)

    close.wash_candidate = True
    close.wash_matched_qty = matched_qty
    close.wash_disallowed_estimate = abs(close.gain_loss) * matched_qty / close.qty
    close.ira_trap = ira_trap
