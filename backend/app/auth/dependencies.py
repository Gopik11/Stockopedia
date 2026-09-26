from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.auth import jwt as jwt_service
from app.auth import service as auth_service
from app.core.exceptions import ForbiddenError, UnauthorizedError
from app.db.models.user import User
from app.db.session import get_db

_bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if credentials is None or not credentials.credentials:
        raise UnauthorizedError("Missing Authorization header")

    user_id = jwt_service.decode_token(credentials.credentials, expected_type="access")

    user = db.get(User, user_id)
    if user is None:
        raise UnauthorizedError("User for this token no longer exists")

    request.state.user = user
    return user


def get_current_access_claims(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
) -> dict:
    """The raw access-token payload (org_id/edition/role/platform/ent_ver),
    for handlers that need more than the `User` row — e.g. `/auth/me`'s
    stale-entitlements check. Decodes the token independently of
    `get_current_user`; both are cheap, and keeping them separate means
    neither has to change to support the other."""
    if credentials is None or not credentials.credentials:
        raise UnauthorizedError("Missing Authorization header")
    return jwt_service.decode_access_claims(credentials.credentials)


def get_platform_admin(current_user: User = Depends(get_current_user)) -> User:
    """Gate for every `/platform/*` route. Deliberately re-checks the `User`
    row's own `is_platform_admin`/`platform_role` columns rather than trusting
    the token's `platform` claim — a tenant JWT can never carry
    `is_platform_admin=True` (it isn't a settable registration field, see
    `app.auth.schemas.RegisterRequest`), so this can't be spoofed by a crafted
    token, only by an actual database row."""
    if not current_user.is_platform_admin or current_user.platform_role not in ("superadmin", "billing_ops"):
        raise ForbiddenError("Platform access required")
    if current_user.disabled_at is not None:
        raise ForbiddenError("This account has been disabled")
    return current_user


def get_current_org_context(
    current_user: User = Depends(get_current_user),
    claims: dict = Depends(get_current_access_claims),
    db: Session = Depends(get_db),
) -> dict:
    """Shared by `/auth/me` and every `/org/*` route: resolves which
    organization the caller's current token is scoped to, its entitlements,
    and the caller's role — raising the same 409 `entitlements_stale` that
    `/auth/me` does if the org's entitlements changed since this token was
    issued. See `app.auth.service.get_me_context`."""
    return auth_service.get_me_context(db, current_user, claims)


def get_current_user_ws(token: str | None, db: Session) -> User:
    """WebSocket equivalent of `get_current_user`. Browsers can't set custom headers on
    a WebSocket handshake, so the token travels as a `?token=` query param instead of an
    Authorization header — this is what the frontend's WebSocket hooks send."""
    if not token:
        raise UnauthorizedError("Missing token")

    user_id = jwt_service.decode_token(token, expected_type="access")

    user = db.get(User, user_id)
    if user is None:
        raise UnauthorizedError("User for this token no longer exists")

    return user
