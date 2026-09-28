from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, Float, ForeignKey, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.types import GUID

if TYPE_CHECKING:
    from app.db.models.account import Account
    from app.db.models.instrument import Instrument
    from app.db.models.lot_close import LotClose
    from app.db.models.trade import Trade


class Lot(Base):
    """One BUY's worth of shares, tracked for FIFO cost-basis/realized-gain
    purposes only — entirely separate from `Position.avg_cost`, which keeps
    powering the existing dashboard/holdings math unchanged. `qty_open` is
    reduced (and eventually zeroed, `status="closed"`) as `LotClose` rows
    consume it FIFO. Rebuilt from scratch by
    `app.tax.lots.rebuild_lots_for_account_instrument` on every trade for
    that (account, instrument) pair rather than mutated incrementally —
    matching `portfolio.crud.recompute_position_from_trades`'s "replay the
    whole ledger" convention. Amounts are `Float`, matching `Trade` — this is
    a candidate/estimate engine, not tax software; see the `tax` package's
    module docstring."""

    __tablename__ = "lots"

    id: Mapped[int] = mapped_column(primary_key=True)
    org_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False)
    account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id", ondelete="CASCADE"), nullable=False)
    instrument_id: Mapped[int] = mapped_column(ForeignKey("instruments.id", ondelete="CASCADE"), nullable=False)
    qty_open: Mapped[float] = mapped_column(Float, nullable=False)
    qty_original: Mapped[float] = mapped_column(Float, nullable=False)
    cost_per_share: Mapped[float] = mapped_column(Float, nullable=False)
    acquired_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    source_trade_id: Mapped[int] = mapped_column(ForeignKey("trades.id", ondelete="CASCADE"), nullable=False)
    status: Mapped[str] = mapped_column(String(10), nullable=False, default="open")  # open | closed
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    account: Mapped["Account"] = relationship()
    instrument: Mapped["Instrument"] = relationship()
    source_trade: Mapped["Trade"] = relationship()
    closes: Mapped[list["LotClose"]] = relationship(back_populates="lot", cascade="all, delete-orphan")
