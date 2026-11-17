import uuid

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import entitlements as entitlements_module
from app.auth import jwt as jwt_service
from app.auth import service as auth_service
from app.core.exceptions import ForbiddenError, UnauthorizedError
from app.db.models.membership import Membership
from app.db.models.organization import Organization
from app.db.models.user import User
from app.db.session import get_db
from app.entitlements import Entitlements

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
    if user.disabled_at is not None:
        # Disabling takes effect on the next request, not when the token expires.
        raise UnauthorizedError("This account has been disabled")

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


def require_superadmin(current_user: User = Depends(get_platform_admin)) -> User:
    """Narrower than `get_platform_admin`: superadmin only, not billing_ops.
    For platform-wide operational jobs (e.g. starting a Stock Signals run)
    whose cost is borne by the whole deployment, not one tenant."""
    if current_user.platform_role != "superadmin":
        raise ForbiddenError("Superadmin access required")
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


def get_current_org_id(
    claims: dict = Depends(get_current_access_claims),
    # Resolving the user (one primary-key lookup, shared with any other
    # dependency on it in the same request) is what makes disabling a user,
    # or deleting one, take effect on their very next request.
    _current_user: User = Depends(get_current_user),
) -> uuid.UUID:
    """The tenant key for every book query (accounts/trades/positions/lab
    artifacts) — read directly from the access token's `org_id` claim rather
    than re-resolved from the database on every call. This is a deliberate
    exception to this codebase's usual "claims are advisory, re-verify from
    DB" rule (see `app.auth.jwt.create_access_token`): re-deriving org
    membership on every single portfolio read would be wasteful, and unlike
    `is_platform_admin`, org_id isn't a privilege-escalation vector — at
    worst a stale token scopes queries to an org the caller has since left,
    which the next `/auth/me` or refresh corrects. A platform token (no org)
    has `org_id: null` in its claims, so this correctly locks `/portfolio/*`
    and friends out for platform admins with no workspace of their own."""
    org_id = claims.get("org_id")
    if not org_id:
        raise ForbiddenError("This action requires a workspace — platform tokens have none")
    return uuid.UUID(org_id)


def require_write_access(
    current_user: User = Depends(get_current_user),
    org_id: uuid.UUID = Depends(get_current_org_id),
    db: Session = Depends(get_db),
) -> uuid.UUID:
    """Drop-in replacement for `get_current_org_id` on any route that writes
    to the workspace's book (trades, accounts, CSV ingest, broker connect/sync)
    — blocks the `viewer` role, returning the same `org_id` so call sites need
    no other change. Deliberately re-checks `Membership.role` against the
    database rather than trusting the access token's cached `role` claim: a
    role downgrade (owner demotes a member to viewer) must block writes
    immediately, unlike `org_id`'s documented staleness tolerance above. A
    missing membership row (org left, or removed) fails closed the same way."""
    membership = db.scalar(select(Membership).where(Membership.org_id == org_id, Membership.user_id == current_user.id))
    if membership is None or membership.role == "viewer":
        raise ForbiddenError("Viewer accounts are read-only")
    return org_id


def require_feature(feature: str):
    """Backend enforcement of an entitlement flag (e.g. "labs"). The nav's
    guardRoute only hides a page; this makes the API itself refuse. Resolves
    entitlements fresh from the database, like require_write_access, so a
    plan downgrade takes effect immediately rather than when the token
    expires. Returns the resolved Entitlements for callers that need the
    edition."""

    def dependency(
        current_user: User = Depends(get_current_user),
        org_id: uuid.UUID = Depends(get_current_org_id),
        db: Session = Depends(get_db),
    ) -> Entitlements:
        org = db.get(Organization, org_id)
        if org is None:
            raise ForbiddenError("No organization for this token")
        ent = entitlements_module.resolve(db, org, user_id=current_user.id)
        if not ent.access or not ent.features.get(feature):
            raise ForbiddenError(f"This feature requires the '{feature}' entitlement (Enterprise Lab)")
        return ent

    return dependency


def get_current_org_id_ws(token: str | None) -> uuid.UUID:
    """WebSocket equivalent of `get_current_org_id` — see `get_current_user_ws`
    for why the token travels as a query param here instead of a header."""
    if not token:
        raise UnauthorizedError("Missing token")
    claims = jwt_service.decode_access_claims(token)
    org_id = claims.get("org_id")
    if not org_id:
        raise ForbiddenError("This action requires a workspace — platform tokens have none")
    return uuid.UUID(org_id)
