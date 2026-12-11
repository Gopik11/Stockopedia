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
        .where(
            Trade.account_id == account_id,
            Trade.instrument_id == instrument_id,
            Trade.deleted_at.is_(None),
        )
        .order_by(Trade.trade_date, Trade.id)
    )
    return list(db.scalars(stmt))


def rebuild_lots_for_account_instrument(db: Session, account_id: int, org_id: uuid.UUID, instrument_id: int) -> None:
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
    regime = get_regime()

    open_lots: list[Lot] = []
    for trade in _trades_for_pair(db, account_id, instrument_id):
        if trade.trade_type == TradeType.BUY:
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
