import uuid

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app import entitlements as entitlements_module
from app.auth.service import slugify_org_name
from app.core.exceptions import NotFoundError, ValidationAppError
from app.db.models.audit_log import AuditLog
from app.db.models.membership import Membership
from app.db.models.organization import Organization
from app.db.models.plan import Plan
from app.db.models.subscription import Subscription
from app.db.models.user import User
from app.platform.schemas import PatchSubscriptionRequest, ProvisionOrgRequest


def write_audit(db: Session, actor: User, org_id: uuid.UUID | None, action: str, target: str | None = None, meta: dict | None = None) -> None:
    db.add(AuditLog(actor_user_id=actor.id, org_id=org_id, action=action, target=target, meta=meta or {}))
    db.commit()


def search_orgs(db: Session, query: str | None) -> list[Organization]:
    stmt = select(Organization).order_by(Organization.created_at.desc())
    if query:
        like = f"%{query}%"
        stmt = stmt.where(or_(Organization.name.ilike(like), Organization.slug.ilike(like)))
    return list(db.scalars(stmt.limit(200)))


def get_org_or_404(db: Session, org_id: uuid.UUID) -> Organization:
    org = db.get(Organization, org_id)
    if org is None:
        raise NotFoundError("No such organization")
    return org


def provision_org(db: Session, actor: User, payload: ProvisionOrgRequest) -> Organization:
    plan = db.get(Plan, payload.plan_code)
    if plan is None:
        raise ValidationAppError(f"Unknown plan '{payload.plan_code}'")

    org = Organization(name=payload.name, slug=slugify_org_name(payload.name), kind=payload.kind, display_name=payload.name)
    db.add(org)
    db.flush()

    subscription = Subscription(
        org_id=org.id,
        plan_code=plan.code,
        status=payload.status,
        source="internal",
        seats=payload.seats or plan.seat_limit or 1,
    )
    db.add(subscription)

    if payload.owner_email:
        owner = db.scalar(select(User).where(User.email == payload.owner_email))
        if owner is None:
            raise NotFoundError(f"No StockNova account exists for {payload.owner_email}")
        db.add(Membership(org_id=org.id, user_id=owner.id, role="owner"))
        owner.last_org_id = org.id

    db.commit()
    db.refresh(org)
    write_audit(db, actor, org.id, "org.provisioned", target=org.slug, meta={"plan_code": plan.code, "status": payload.status})
    return org


def patch_subscription(db: Session, actor: User, org_id: uuid.UUID, payload: PatchSubscriptionRequest) -> Organization:
    org = get_org_or_404(db, org_id)
    subscription = entitlements_module.get_open_subscription(db, org.id)
    if subscription is None:
        raise NotFoundError("This organization has no open subscription to modify")

    changes: dict = {}
    if payload.plan_code is not None:
        if db.get(Plan, payload.plan_code) is None:
            raise ValidationAppError(f"Unknown plan '{payload.plan_code}'")
        subscription.plan_code = payload.plan_code
        changes["plan_code"] = payload.plan_code
    if payload.status is not None:
        subscription.status = payload.status
        changes["status"] = payload.status
    if payload.seats is not None:
        subscription.seats = payload.seats
        changes["seats"] = payload.seats
    if payload.cancel_at_period_end is not None:
        subscription.cancel_at_period_end = payload.cancel_at_period_end
        changes["cancel_at_period_end"] = payload.cancel_at_period_end
    if payload.edition_override is not None:
        org.edition_override = payload.edition_override or None
        changes["edition_override"] = org.edition_override
    if payload.seat_limit_override is not None:
        org.seat_limit_override = payload.seat_limit_override
        changes["seat_limit_override"] = payload.seat_limit_override

    # Any change here can flip what a cached client-side token is allowed to
    # do, so every patch bumps the version — `/auth/me` compares it against
    # the token's own `ent_ver` claim and returns 409 `entitlements_stale`
    # when they diverge, forcing a refresh rather than acting on stale access.
    org.entitlements_ver += 1
    db.commit()
    db.refresh(org)
    write_audit(db, actor, org.id, "org.subscription_patched", target=org.slug, meta=changes)
    return org


def search_users(db: Session, query: str | None) -> list[User]:
    stmt = select(User).order_by(User.created_at.desc())
    if query:
        stmt = stmt.where(User.email.ilike(f"%{query}%"))
    return list(db.scalars(stmt.limit(200)))


def disable_user(db: Session, actor: User, user_id: uuid.UUID) -> User:
    from datetime import datetime, timezone

    user = db.get(User, user_id)
    if user is None:
        raise NotFoundError("No such user")
    user.disabled_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(user)
    write_audit(db, actor, None, "user.disabled", target=user.email)
    return user


def list_audit_log(db: Session, org_id: uuid.UUID | None) -> list[AuditLog]:
    stmt = select(AuditLog).order_by(AuditLog.created_at.desc())
    if org_id is not None:
        stmt = stmt.where(AuditLog.org_id == org_id)
    return list(db.scalars(stmt.limit(500)))
