from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.markets.registry import get_market
from app.db.types import GUID

if TYPE_CHECKING:
    from app.db.models.organization import Organization
    from app.db.models.position import Position
    from app.db.models.trade import Trade
    from app.db.models.user import User


class Account(Base):
    """A book of trades/positions. `org_id` is the tenant key and the only
    column ownership checks use (see `app.portfolio.service.require_account`)
    — this is what lets a firm workspace's members share the same accounts.
    `user_id` is kept only as creator/audit metadata post-migration; it is
    never used for access control."""

    __tablename__ = "accounts"
    __table_args__ = (UniqueConstraint("org_id", "name", name="uq_account_org_name"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    org_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False)
    user_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    broker: Mapped[str | None] = mapped_column(String(100), nullable=True)
    base_currency: Mapped[str] = mapped_column(String(10), nullable=False, default=lambda: get_market().currency)
    # taxable | ira_traditional | ira_roth | 401k | other (India also: joint |
    # huf | nri_nre | nri_nro; see portfolio.schemas) — drives wash-sale IRA-trap
    # detection (app.tax.wash_sale) and the realized-gains CSV export. Defaults to
    # "taxable" so every pre-existing account behaves exactly as before.
    registration_type: Mapped[str] = mapped_column(String(20), nullable=False, default="taxable")
    # fifo | spec_id — stored for a future lot-selection UI; the FIFO engine
    # (app.tax.lots) is the only one implemented in this pass regardless of value.
    lot_method: Mapped[str] = mapped_column(String(20), nullable=False, default="fifo")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    organization: Mapped["Organization"] = relationship()
    user: Mapped["User"] = relationship(back_populates="accounts")
    positions: Mapped[list["Position"]] = relationship(back_populates="account", cascade="all, delete-orphan")
    trades: Mapped[list["Trade"]] = relationship(back_populates="account", cascade="all, delete-orphan")
