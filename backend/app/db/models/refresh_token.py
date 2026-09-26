from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.types import GUID

if TYPE_CHECKING:
    from app.db.models.user import User


class RefreshToken(Base):
    """One row per issued refresh token, keyed by a SHA-256 hash of the raw
    token (never the token itself — a DB read/leak shouldn't hand out a live
    session). The token is a signed, self-verifying JWT (see app.auth.jwt),
    but only this table can say whether it's still *live*: every successful
    `/auth/refresh` rotates it — revoking this row and creating a new one via
    `replaced_by_id` — so a session slides forward indefinitely under normal
    use while a stolen-and-replayed old token is detectable (see
    `app.auth.service.refresh_access_token`'s reuse check) and revokes every
    other outstanding token for the user."""

    __tablename__ = "refresh_tokens"

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    replaced_by_id: Mapped[uuid.UUID | None] = mapped_column(GUID(), nullable=True)

    user: Mapped["User"] = relationship()
