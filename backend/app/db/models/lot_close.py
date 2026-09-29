from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.types import GUID

if TYPE_CHECKING:
    from app.db.models.lot import Lot
    from app.db.models.trade import Trade
    from app.db.models.wash_sale_flag import WashSaleFlag


class LotClose(Base):
    """A FIFO lot (fully or partially) closed by a SELL — the realized
    gain/loss `crud.recompute_position_from_trades` explicitly doesn't track.
    `wash_candidate`/`wash_matched_qty`/`wash_disallowed_estimate`/`ira_trap`
    are denormalized here (rather than requiring a join to `wash_sale_flags`
    for every list/CSV read) by `app.tax.wash_sale.detect_wash_sales_for_close`;
    `wash_sale_flags` still holds the per-replacement-trade detail for audit.
    These are candidate flags for a CPA, not a determination under IRC
    §1091 — see the `tax` package's module docstring and every response's
    disclaimer copy."""

    __tablename__ = "lot_closes"

    id: Mapped[int] = mapped_column(primary_key=True)
    org_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False)
    lot_id: Mapped[int] = mapped_column(ForeignKey("lots.id", ondelete="CASCADE"), nullable=False)
    sell_trade_id: Mapped[int] = mapped_column(ForeignKey("trades.id", ondelete="CASCADE"), nullable=False)
    qty: Mapped[float] = mapped_column(Float, nullable=False)
    proceeds: Mapped[float] = mapped_column(Float, nullable=False)
    cost_basis: Mapped[float] = mapped_column(Float, nullable=False)
    gain_loss: Mapped[float] = mapped_column(Float, nullable=False)
    acquired_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    sold_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    term: Mapped[str] = mapped_column(String(2), nullable=False)  # ST | LT
    wash_candidate: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    wash_matched_qty: Mapped[float | None] = mapped_column(Float, nullable=True)
    wash_disallowed_estimate: Mapped[float | None] = mapped_column(Float, nullable=True)
    ira_trap: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    # Which version of the wash-matching rule (app.tax.wash_sale.ENGINE_VERSION)
    # and when this row was (re)computed — audit fields for exports, populated
    # on every close regardless of wash outcome, not just flagged ones. Nullable
    # because these were added after lot_closes already existed in production;
    # a row from before this column existed stays NULL (honest — we don't
    # actually know what engine version produced it) until the next trade for
    # that account+instrument or a POST /tax/recompute rebuilds it.
    engine_version: Mapped[str | None] = mapped_column(String(40), nullable=True)
    computed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    lot: Mapped["Lot"] = relationship(back_populates="closes")
    sell_trade: Mapped["Trade"] = relationship()
    wash_flags: Mapped[list["WashSaleFlag"]] = relationship(back_populates="lot_close", cascade="all, delete-orphan")
