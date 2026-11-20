"""One-time set-password links.

`setup` links activate staff accounts created without a password; `reset`
links replace a forgotten one. Only an admin (or the server-side CLI) can
issue them — there's no self-service "forgot password" until email delivery
is configured. Tokens are 256-bit random, stored as SHA-256, single-use and
short-lived; completing one signs out every existing session of that user.
"""

import hashlib
import secrets
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.auth.security import hash_password
from app.core.config import settings
from app.core.exceptions import ForbiddenError, ValidationAppError
from app.db.models.password_token import PasswordToken
from app.db.models.refresh_token import RefreshToken
from app.db.models.user import User

LIFETIMES = {"setup": timedelta(hours=72), "reset": timedelta(hours=24)}
LINK_PATH = "/set-password"
_INVALID = "This link is invalid or has expired — ask an administrator for a new one"


def _hash(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _aware(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def issue_token(db: Session, user: User, purpose: str, created_by: User | None = None) -> tuple[str, datetime]:
    """A new link token for `user` (returned once, never stored in clear).
    Any older unused token of the same purpose stops working."""
    if purpose not in LIFETIMES:
        raise ValueError(f"unknown purpose {purpose!r}")
    if user.disabled_at is not None:
        raise ForbiddenError("This account is disabled — re-enable it before issuing a link")
    now = datetime.now(timezone.utc)
    db.execute(
        update(PasswordToken)
        .where(PasswordToken.user_id == user.id, PasswordToken.purpose == purpose, PasswordToken.used_at.is_(None))
        .values(used_at=now)
    )
    raw = secrets.token_urlsafe(32)
    expires_at = now + LIFETIMES[purpose]
    db.add(
        PasswordToken(
            id=uuid.uuid4(), user_id=user.id, token_hash=_hash(raw), purpose=purpose,
            expires_at=expires_at, created_by_user_id=created_by.id if created_by else None,
        )
    )
    db.commit()
    return raw, expires_at


def link_for(raw: str, base_url: str | None = None) -> str:
    """The set-password link. The token rides in the URL fragment (#...),
    which browsers never send to a server, so it can't reach access logs."""
    base = (base_url if base_url is not None else settings.PUBLIC_APP_URL).rstrip("/")
    return f"{base}{LINK_PATH}#token={raw}"


def _valid_token(db: Session, raw: str) -> tuple[PasswordToken, User]:
    row = db.scalar(select(PasswordToken).where(PasswordToken.token_hash == _hash(raw)))
    if row is None or row.used_at is not None or _aware(row.expires_at) < datetime.now(timezone.utc):
        raise ValidationAppError(_INVALID)
    user = db.get(User, row.user_id)
    if user is None or user.disabled_at is not None:
        raise ValidationAppError(_INVALID)
    return row, user


def inspect_token(db: Session, raw: str) -> tuple[PasswordToken, User]:
    return _valid_token(db, raw)


def complete_token(db: Session, raw: str, new_password: str) -> User:
    """Set the password, burn the token, and end every existing session."""
    row, user = _valid_token(db, raw)
    now = datetime.now(timezone.utc)
    user.password_hash = hash_password(new_password)
    row.used_at = now
    db.execute(
        update(RefreshToken)
        .where(RefreshToken.user_id == user.id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=now)
    )
    db.commit()
    return user
