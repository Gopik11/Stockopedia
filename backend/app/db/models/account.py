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
    """A book of trades/positions.

    Architectural direction (2026-12): every user workspace is expected to
    have exactly one Account. Mini already enforces account_limit=1.
    Enterprise may still allow more via plan, but the product UI and future
    work treat a single primary book as the normal case. Multi-account
    remains supported in the schema for legacy data and optional higher
    plans; new individual-investor flows should not create additional books.

    `org_id` is the tenant key and the only column ownership checks use
    (see `app.portfolio.service.require_account`) — this is what lets a firm
    workspace's members share the same accounts. `user_id` is kept only as
    creator/audit metadata post-migration; it is never used for access control.
    """

    __tablename__ = "accounts"
    __table_args__ = (UniqueConstraint("org_id", "name", name="uq_account_org_name"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    org_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False)
    user_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    broker: Mapped[str | None] = mapped_column(String(100), nullable=True)
    base_currency: Mapped[str] = mapped_column(String(10), nullable=False, default=lambda: get_market().currency)
    registration_type: Mapped[str] = mapped_column(String(20), nullable=False, default="taxable")
    lot_method: Mapped[str] = mapped_column(String(20), nullable=False, default="fifo")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    organization: Mapped["Organization"] = relationship()
    user: Mapped["User"] = relationship(back_populates="accounts")
    positions: Mapped[list["Position"]] = relationship(back_populates="account", cascade="all, delete-orphan")
    trades: Mapped[list["Trade"]] = relationship(back_populates="account", cascade="all, delete-orphan")
