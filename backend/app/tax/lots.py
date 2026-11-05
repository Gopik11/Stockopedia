import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models.instrument import Instrument
from app.db.models.lot import Lot
from app.db.models.lot_close import LotClose
from app.db.models.trade import Trade, TradeType
from app.tax.regimes import get_regime
from app.tax.wash_sale import detect_wash_sales_for_close


def _trades_for_pair(db: Session, account_id: int, instrument_id: int) -> list[Trade]:
    stmt = (
        select(Trade)
        .where(Trade.account_id == account_id, Trade.instrument_id == instrument_id)
        .order_by(Trade.trade_date, Trade.id)
    )
    return list(db.scalars(stmt))


def rebuild_lots_for_account_instrument(db: Session, account_id: int, org_id: uuid.UUID, instrument_id: int) -> None:
    """Deletes and rebuilds every Lot/LotClose/WashSaleFlag for this (account,
    instrument) pair from the complete, chronologically-ordered Trade
    history — the same "replay from scratch, don't mutate incrementally"
    convention `portfolio.crud.recompute_position_from_trades` already uses
    for Position.avg_cost. Safe (and cheap) to call after every trade write;
    `app.tax.service.recompute_org` calls this per pair for every account in
    an org, which doubles as the backfill mechanism for trades that predate
    this feature — there is no separate backfill migration or incrementally-
    updated state to get wrong."""
    existing_lot_ids = list(
        db.scalars(select(Lot.id).where(Lot.account_id == account_id, Lot.instrument_id == instrument_id))
    )
    if existing_lot_ids:
        for lot in db.scalars(select(Lot).where(Lot.id.in_(existing_lot_ids))):
            db.delete(lot)
        db.flush()

    instrument = db.get(Instrument, instrument_id)
    symbol = instrument.symbol if instrument is not None else ""
    computed_at = datetime.now(timezone.utc)
    regime = get_regime()  # holding-period, wash-sale and versioning rules for this market

    open_lots: list[Lot] = []
    for trade in _trades_for_pair(db, account_id, instrument_id):
        if trade.trade_type == TradeType.BUY:
            # A buy's fee is part of what it actually cost to acquire the
            # shares — folded into cost_per_share (rather than tracked
            # separately) so it scales correctly if this lot is later closed
            # across several partial sells.
            cost_per_share = (trade.price * trade.quantity + trade.fee) / trade.quantity
            lot = Lot(
                org_id=org_id,
                account_id=account_id,
                instrument_id=instrument_id,
                qty_open=trade.quantity,
                qty_original=trade.quantity,
                cost_per_share=cost_per_share,
                acquired_at=trade.trade_date,
                source_trade_id=trade.id,
                status="open",
            )
            db.add(lot)
            db.flush()
            open_lots.append(lot)
            continue

        remaining = trade.quantity
        for lot in open_lots:
            if remaining <= 0:
                break
            if lot.qty_open <= 0:
                continue

            matched_qty = min(lot.qty_open, remaining)
            # A sell's fee reduces proceeds, prorated by how much of the
            # sell's total quantity this particular lot absorbed — one sell
            # can close several lots, and each one's proceeds should only
            # bear its own share of the fee.
            fee_portion = trade.fee * matched_qty / trade.quantity
            proceeds = matched_qty * trade.price - fee_portion
            cost_basis = matched_qty * lot.cost_per_share
            gain_loss = proceeds - cost_basis
            term = regime.classify_term(lot.acquired_at, trade.trade_date)

            close = LotClose(
                org_id=org_id,
                lot_id=lot.id,
                sell_trade_id=trade.id,
                qty=matched_qty,
                proceeds=proceeds,
                cost_basis=cost_basis,
                gain_loss=gain_loss,
                acquired_at=lot.acquired_at,
                sold_at=trade.trade_date,
                term=term,
                engine_version=regime.engine_version,
                computed_at=computed_at,
            )
            db.add(close)
            lot.qty_open -= matched_qty
            if lot.qty_open <= 1e-9:
                lot.status = "closed"
            remaining -= matched_qty
            db.flush()

            if gain_loss < 0 and regime.has_wash_sales:
                detect_wash_sales_for_close(db, close, org_id, symbol, exclude_trade_id=lot.source_trade_id)

    db.commit()
