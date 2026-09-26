import uuid
from datetime import datetime, timedelta, timezone
from typing import Literal

import jwt as pyjwt

from app.core.config import settings
from app.core.exceptions import UnauthorizedError


def _create_token(user_id: uuid.UUID, token_type: Literal["access", "refresh"], expires_delta: timedelta) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "type": token_type,
        "iat": now,
        "exp": now + expires_delta,
    }
    return pyjwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def _create_token_with_claims(
    user_id: uuid.UUID, token_type: Literal["access", "refresh"], expires_delta: timedelta, claims: dict
) -> str:
    """Sibling of `_create_token` rather than an extra parameter on it: a test
    monkeypatches `_create_token` with a 3-argument stand-in to force an
    expired token, so changing that function's signature would break it. This
    duplicates a few lines instead of risking that."""
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "type": token_type,
        "iat": now,
        "exp": now + expires_delta,
        **claims,
    }
    return pyjwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def create_access_token(user_id: uuid.UUID, claims: dict | None = None) -> str:
    """`claims` carries the org/edition/role/platform/ent_ver context resolved
    at issue time (see `app.entitlements.resolve`). It is advisory only — every
    authorization check that matters re-verifies against the database rather
    than trusting these fields, so a stale or absent claim never grants access
    it shouldn't; it only affects client-side routing/display until the next
    `/auth/me` or refresh."""
    if claims:
        return _create_token_with_claims(
            user_id, "access", timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES), claims
        )
    return _create_token(user_id, "access", timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES))


def create_refresh_token(user_id: uuid.UUID) -> str:
    return _create_token(user_id, "refresh", timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS))


def decode_token(token: str, expected_type: Literal["access", "refresh"]) -> uuid.UUID:
    payload = _decode_payload(token, expected_type)
    try:
        return uuid.UUID(payload["sub"])
    except (KeyError, ValueError, TypeError) as exc:
        raise UnauthorizedError("Token payload is malformed") from exc


def decode_access_claims(token: str) -> dict:
    """Full access-token payload, for callers that need more than the user id
    `decode_token` returns — e.g. `/auth/me`'s stale-entitlements check against
    `ent_ver`, or reading the `org_id`/`platform` claims for client routing."""
    return _decode_payload(token, "access")


def _decode_payload(token: str, expected_type: Literal["access", "refresh"]) -> dict:
    try:
        payload = pyjwt.decode(token, settings.JWT_SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
    except pyjwt.ExpiredSignatureError as exc:
        raise UnauthorizedError("Token has expired") from exc
    except pyjwt.InvalidTokenError as exc:
        raise UnauthorizedError("Invalid token") from exc

    if payload.get("type") != expected_type:
        raise UnauthorizedError(f"Expected a {expected_type} token")
    return payload
