from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.types import GUID

if TYPE_CHECKING:
    from app.db.models.account import Account
    from app.db.models.lot_close import LotClose
    from app.db.models.trade import Trade


class WashSaleFlag(Base):
    """One replacement BUY that (partially) matched a loss `LotClose` within
    the 61-day window — a `LotClose` can have more than one of these if
    several smaller replacement trades together cover the sold quantity.
    Per-trade audit detail behind `LotClose`'s own denormalized
    wash_candidate/wash_matched_qty/wash_disallowed_estimate/ira_trap
    fields."""

    __tablename__ = "wash_sale_flags"

    id: Mapped[int] = mapped_column(primary_key=True)
    org_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False)
    lot_close_id: Mapped[int] = mapped_column(ForeignKey("lot_closes.id", ondelete="CASCADE"), nullable=False)
    replacement_trade_id: Mapped[int] = mapped_column(ForeignKey("trades.id", ondelete="CASCADE"), nullable=False)
    replacement_account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id", ondelete="CASCADE"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    lot_close: Mapped["LotClose"] = relationship(back_populates="wash_flags")
    replacement_trade: Mapped["Trade"] = relationship()
    replacement_account: Mapped["Account"] = relationship()
