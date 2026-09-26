import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import entitlements as entitlements_module
from app.auth import jwt as jwt_service
from app.auth.schemas import LoginRequest, RegisterRequest
from app.auth.security import hash_password, verify_password
from app.core.exceptions import ConflictError, ForbiddenError, PaymentRequiredError, UnauthorizedError, ValidationAppError
from app.db.models.membership import Membership
from app.db.models.organization import Organization
from app.db.models.plan import Plan
from app.db.models.subscription import Subscription
from app.db.models.user import User
from app.entitlements import Entitlements


def slugify_org_name(name: str) -> str:
    base = "".join(ch if ch.isalnum() else "-" for ch in name.lower()).strip("-") or "org"
    base = "-".join(part for part in base.split("-") if part)
    return f"{base[:60]}-{uuid.uuid4().hex[:8]}"


def _build_claims(user: User, org: Organization | None, ent: Entitlements | None) -> dict | None:
    """Claims baked into an access token — advisory only (see
    `app.auth.jwt.create_access_token`); every real authorization decision
    re-verifies against the database."""
    if org is None:
        if user.is_platform_admin:
            return {"org_id": None, "platform": True, "role": user.platform_role}
        return None
    return {
        "org_id": str(org.id),
        "edition": ent.edition if ent else None,
        "role": ent.role if ent else None,
        "platform": False,
        "ent_ver": ent.entitlements_ver if ent else org.entitlements_ver,
    }


def register_user(db: Session, payload: RegisterRequest) -> tuple[User, Organization | None, Entitlements | None]:
    existing = db.scalar(select(User).where(User.email == payload.email))
    if existing is not None:
        raise ValidationAppError(f"An account with email {payload.email} already exists")

    plan = db.get(Plan, payload.plan_code)
    if plan is None or not plan.is_public or not plan.active:
        raise ValidationAppError(f"Unknown plan '{payload.plan_code}'")

    user = User(email=payload.email, password_hash=hash_password(payload.password))
    db.add(user)
    db.flush()

    org_name = payload.org_name or f"{payload.email} workspace"
    org = Organization(name=org_name, slug=slugify_org_name(org_name))
    db.add(org)
    db.flush()

    trial_end = datetime.now(timezone.utc) + timedelta(days=plan.trial_days) if plan.trial_days else None
    subscription = Subscription(
        org_id=org.id,
        plan_code=plan.code,
        status="trialing" if plan.trial_days else "active",
        source="manual",
        trial_end=trial_end,
        seats=plan.seat_limit or 1,
    )
    db.add(subscription)
    db.add(Membership(org_id=org.id, user_id=user.id, role="owner"))

    user.last_org_id = org.id
    db.commit()
    db.refresh(user)
    db.refresh(org)

    ent = entitlements_module.resolve(db, org, user_id=user.id)
    return user, org, ent


def authenticate_user(db: Session, payload: LoginRequest) -> User:
    user = db.scalar(select(User).where(User.email == payload.email))
    if user is None or not verify_password(payload.password, user.password_hash):
        raise UnauthorizedError("Invalid email or password")
    if user.disabled_at is not None:
        raise UnauthorizedError("This account has been disabled")
    return user


def _pick_login_org(db: Session, user: User, requested_org_id: uuid.UUID | None) -> Organization | None:
    if requested_org_id is not None:
        membership = db.scalar(
            select(Membership).where(Membership.user_id == user.id, Membership.org_id == requested_org_id)
        )
        if membership is None:
            raise ForbiddenError("You are not a member of that organization")
        return db.get(Organization, requested_org_id)

    if user.last_org_id is not None:
        membership = db.scalar(
            select(Membership).where(Membership.user_id == user.id, Membership.org_id == user.last_org_id)
        )
        if membership is not None:
            return db.get(Organization, user.last_org_id)

    memberships = db.scalars(select(Membership).where(Membership.user_id == user.id)).all()
    if len(memberships) == 1:
        return db.get(Organization, memberships[0].org_id)
    if len(memberships) == 0:
        return None

    orgs = [db.get(Organization, m.org_id) for m in memberships]
    raise ConflictError(
        "Multiple organizations available; specify org_id",
        extra={"organizations": [{"id": str(o.id), "name": o.name, "slug": o.slug} for o in orgs if o]},
    )


def login_user(db: Session, payload: LoginRequest) -> dict:
    user = authenticate_user(db, payload)
    org = _pick_login_org(db, user, payload.org_id)

    if org is None:
        if user.is_platform_admin:
            return issue_token_pair(user)
        raise UnauthorizedError("No organization found for this account")

    ent = entitlements_module.resolve(db, org, user_id=user.id)
    if not ent.access:
        raise PaymentRequiredError("This organization's subscription does not grant access", extra={"entitlements": ent.as_dict()})

    user.last_org_id = org.id
    db.commit()
    return issue_token_pair(user, org, ent)


def issue_token_pair(user: User, org: Organization | None = None, ent: Entitlements | None = None) -> dict:
    claims = _build_claims(user, org, ent)
    return {
        "access_token": jwt_service.create_access_token(user.id, claims=claims),
        "refresh_token": jwt_service.create_refresh_token(user.id),
        "token_type": "bearer",
        "org": org,
        "entitlements": ent,
    }


def refresh_access_token(db: Session, refresh_token: str) -> dict:
    user_id = jwt_service.decode_token(refresh_token, expected_type="refresh")
    user = db.get(User, user_id)
    if user is None:
        raise UnauthorizedError("User for this token no longer exists")

    org = db.get(Organization, user.last_org_id) if user.last_org_id else None
    ent = entitlements_module.resolve(db, org, user_id=user.id) if org is not None else None
    claims = _build_claims(user, org, ent)
    return {
        "access_token": jwt_service.create_access_token(user.id, claims=claims),
        "token_type": "bearer",
        "org": org,
        "entitlements": ent,
    }


def switch_org(db: Session, user: User, org_id: uuid.UUID) -> dict:
    membership = db.scalar(select(Membership).where(Membership.user_id == user.id, Membership.org_id == org_id))
    if membership is None:
        raise ForbiddenError("You are not a member of that organization")

    org = db.get(Organization, org_id)
    ent = entitlements_module.resolve(db, org, user_id=user.id)
    user.last_org_id = org.id
    db.commit()
    return issue_token_pair(user, org, ent)


def get_me_context(db: Session, user: User, claims: dict) -> dict:
    org_id_claim = claims.get("org_id")
    org: Organization | None = None
    if org_id_claim:
        org = db.get(Organization, uuid.UUID(org_id_claim))
    elif user.last_org_id:
        org = db.get(Organization, user.last_org_id)

    ent = None
    if org is not None:
        ent = entitlements_module.resolve(db, org, user_id=user.id)
        token_ent_ver = claims.get("ent_ver")
        if token_ent_ver is not None and token_ent_ver != org.entitlements_ver:
            raise ConflictError(
                "Your organization's entitlements changed; refresh your session",
                extra={"code": "entitlements_stale"},
            )

    return {
        "user": user,
        "org": org,
        "entitlements": ent,
        "is_platform_admin": user.is_platform_admin,
        "platform_role": user.platform_role,
    }
