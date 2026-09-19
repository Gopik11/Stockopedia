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
    from app.db.models.user import User


class BrokerCredential(Base):
    """Encrypted-at-rest broker API credentials, scoped to a user's account.

    The spec's column list was {id, user_id, broker, api_key_encrypted,
    api_secret_encrypted, created_at}; `account_id` and `base_url` are added
    beyond that because the sync flow needs to know *which* portfolio the
    synced positions/trades land in, and Alpaca needs a base URL (paper vs
    live) — both are genuine functional requirements, not scope creep.
    """

    __tablename__ = "broker_credentials"
    __table_args__ = (
        UniqueConstraint("user_id", "account_id", "broker", name="uq_broker_credential_user_account_broker"),
    )

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id", ondelete="CASCADE"), nullable=False)
    broker: Mapped[str] = mapped_column(String(50), nullable=False, default="alpaca")
    api_key_encrypted: Mapped[str] = mapped_column(String, nullable=False)
    api_secret_encrypted: Mapped[str] = mapped_column(String, nullable=False)
    base_url: Mapped[str] = mapped_column(String(255), nullable=False, default="https://paper-api.alpaca.markets")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    user: Mapped["User"] = relationship()
    account: Mapped["Account"] = relationship()
