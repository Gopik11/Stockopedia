from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.types import GUID

if TYPE_CHECKING:
    from app.db.models.account import Account
    from app.db.models.organization import Organization
    from app.db.models.user import User


class BrokerCredential(Base):
    """Encrypted-at-rest broker API credentials, scoped to a workspace's
    account — not to whichever individual connected it, so any member with
    access to a shared firm account can trigger its sync (see
    `app.broker.credential_repository`). `user_id` is creator/audit metadata
    only, matching every other book-adjacent table's post-migration shape.
    """

    __tablename__ = "broker_credentials"
    __table_args__ = (
        UniqueConstraint("org_id", "account_id", "broker", name="uq_broker_credential_org_account_broker"),
    )

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    org_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False)
    account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id", ondelete="CASCADE"), nullable=False)
    broker: Mapped[str] = mapped_column(String(50), nullable=False, default="alpaca")
    api_key_encrypted: Mapped[str] = mapped_column(String, nullable=False)
    api_secret_encrypted: Mapped[str] = mapped_column(String, nullable=False)
    base_url: Mapped[str] = mapped_column(String(255), nullable=False, default="https://paper-api.alpaca.markets")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    user: Mapped["User"] = relationship()
    account: Mapped["Account"] = relationship()
