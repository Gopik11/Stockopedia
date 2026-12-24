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
        raise UnauthorizedError("This account has been disabled")
    request.state.user = user
    return user


def get_current_access_claims(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
) -> dict:
    if credentials is None or not credentials.credentials:
        raise UnauthorizedError("Missing Authorization header")
    return jwt_service.decode_access_claims(credentials.credentials)


def get_platform_admin(current_user: User = Depends(get_current_user)) -> User:
    if not current_user.is_platform_admin or current_user.platform_role not in ("superadmin", "billing_ops"):
        raise ForbiddenError("Platform access required")
    return current_user


def require_superadmin(current_user: User = Depends(get_platform_admin)) -> User:
    if current_user.platform_role != "superadmin":
        raise ForbiddenError("Superadmin access required")
    return current_user


def _active_org_membership(db: Session, user_id: uuid.UUID, org_id: uuid.UUID) -> Membership:
    membership = db.scalar(
        select(Membership).where(Membership.org_id == org_id, Membership.user_id == user_id)
    )
    if membership is None:
        raise ForbiddenError("You are no longer a member of this workspace")
    organization = db.get(Organization, org_id)
    if organization is None or organization.status != "active":
        raise ForbiddenError("This workspace is unavailable")
    return membership


def get_current_org_context(
    current_user: User = Depends(get_current_user),
    claims: dict = Depends(get_current_access_claims),
    db: Session = Depends(get_db),
) -> dict:
    org_id = claims.get("org_id")
    if org_id:
        _active_org_membership(db, current_user.id, uuid.UUID(org_id))
    return auth_service.get_me_context(db, current_user, claims)


def get_current_user_ws(token: str | None, db: Session) -> User:
    if not token:
        raise UnauthorizedError("Missing token")
    user_id = jwt_service.decode_token(token, expected_type="access")
    user = db.get(User, user_id)
    if user is None or user.disabled_at is not None:
        raise UnauthorizedError("User is unavailable")
    claims = jwt_service.decode_access_claims(token)
    org_id = claims.get("org_id")
    if org_id:
        try:
            _active_org_membership(db, user.id, uuid.UUID(org_id))
        except ForbiddenError as exc:
            raise UnauthorizedError("Workspace access is unavailable") from exc
    return user


def get_current_org_id(
    claims: dict = Depends(get_current_access_claims),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> uuid.UUID:
    org_id = claims.get("org_id")
    if not org_id:
        raise ForbiddenError("This action requires a workspace — platform tokens have none")
    resolved = uuid.UUID(org_id)
    _active_org_membership(db, current_user.id, resolved)
    return resolved


def require_write_access(
    current_user: User = Depends(get_current_user),
    org_id: uuid.UUID = Depends(get_current_org_id),
    db: Session = Depends(get_db),
) -> uuid.UUID:
    membership = _active_org_membership(db, current_user.id, org_id)
    if membership.role == "viewer":
        raise ForbiddenError("Viewer accounts are read-only")
    return org_id


def require_feature(feature: str):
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


def get_current_org_id_ws(token: str | None, db: Session) -> uuid.UUID:
    if not token:
        raise UnauthorizedError("Missing token")
    claims = jwt_service.decode_access_claims(token)
    org_id = claims.get("org_id")
    if not org_id:
        raise ForbiddenError("This action requires a workspace — platform tokens have none")
    user_id = jwt_service.decode_token(token, expected_type="access")
    user = db.get(User, user_id)
    if user is None or user.disabled_at is not None:
        raise UnauthorizedError("User is unavailable")
    try:
        _active_org_membership(db, user.id, uuid.UUID(org_id))
    except ForbiddenError as exc:
        raise UnauthorizedError("Workspace access is unavailable") from exc
    return uuid.UUID(org_id)
