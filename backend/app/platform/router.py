import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import entitlements as entitlements_module
from app.auth.dependencies import get_platform_admin, require_superadmin
from app.auth.schemas import EntitlementsRead
from app.billing.schemas import PlanRead
from app.db.models.plan import Plan
from app.db.models.user import User
from app.db.session import get_db
from app.entitlements import Entitlements
from app.platform import service
from app.platform.schemas import (
    AddStaffRequest,
    AddStaffResponse,
    AuditLogEntry,
    OpsReport,
    PasswordLinkResponse,
    TemporaryPasswordResponse,
    SetPlatformRoleRequest,
    OrgDetail,
    OrgSummary,
    PatchSubscriptionRequest,
    ProvisionOrgRequest,
    UserSummary,
)

router = APIRouter(prefix="/platform", tags=["platform"], dependencies=[Depends(get_platform_admin)])


def _entitlements_read(ent: Entitlements) -> EntitlementsRead:
    return EntitlementsRead(
        edition=ent.edition,
        access=ent.access,
        grace=ent.grace,
        features=ent.features,
        plan_code=ent.plan_code,
        status=ent.status,
        role=ent.role,
        seats_used=ent.seats_used,
        seat_limit=ent.seat_limit,
        accounts_used=ent.accounts_used,
        account_limit=ent.account_limit,
        entitlements_ver=ent.entitlements_ver,
    )


def _org_summary(db: Session, org) -> OrgSummary:
    subscription = entitlements_module.get_open_subscription(db, org.id)
    return OrgSummary(
        id=org.id,
        name=org.name,
        slug=org.slug,
        status=org.status,
        plan_code=subscription.plan_code if subscription else None,
        subscription_status=subscription.status if subscription else None,
        created_at=org.created_at,
    )


@router.get("/plans", response_model=list[PlanRead])
def list_all_plans(db: Session = Depends(get_db)) -> list[PlanRead]:
    plans = db.scalars(select(Plan).order_by(Plan.price_cents)).all()
    return [PlanRead.model_validate(plan) for plan in plans]


@router.get("/orgs", response_model=list[OrgSummary])
def list_orgs(q: str | None = Query(default=None), db: Session = Depends(get_db)) -> list[OrgSummary]:
    orgs = service.search_orgs(db, q)
    return [_org_summary(db, org) for org in orgs]


@router.get("/orgs/{org_id}", response_model=OrgDetail)
def get_org(org_id: uuid.UUID, db: Session = Depends(get_db)) -> OrgDetail:
    org = service.get_org_or_404(db, org_id)
    ent = entitlements_module.resolve(db, org)
    summary = _org_summary(db, org)
    return OrgDetail(
        **summary.model_dump(),
        edition_override=org.edition_override,
        seat_limit_override=org.seat_limit_override,
        account_limit_override=org.account_limit_override,
        entitlements_ver=org.entitlements_ver,
        entitlements=_entitlements_read(ent),
    )


@router.post("/orgs", response_model=OrgDetail, status_code=201)
def provision_org(
    payload: ProvisionOrgRequest, actor: User = Depends(get_platform_admin), db: Session = Depends(get_db)
) -> OrgDetail:
    org = service.provision_org(db, actor, payload)
    return get_org(org.id, db)


@router.patch("/orgs/{org_id}/subscription", response_model=OrgDetail)
def patch_subscription(
    org_id: uuid.UUID,
    payload: PatchSubscriptionRequest,
    actor: User = Depends(get_platform_admin),
    db: Session = Depends(get_db),
) -> OrgDetail:
    org = service.patch_subscription(db, actor, org_id, payload)
    return get_org(org.id, db)


@router.get("/users", response_model=list[UserSummary])
def list_users(q: str | None = Query(default=None), db: Session = Depends(get_db)) -> list[UserSummary]:
    users = service.search_users(db, q)
    return [UserSummary.model_validate(user) for user in users]


@router.post("/users/{user_id}/disable", response_model=UserSummary)
def disable_user(user_id: uuid.UUID, actor: User = Depends(get_platform_admin), db: Session = Depends(get_db)) -> UserSummary:
    user = service.disable_user(db, actor, user_id)
    return UserSummary.model_validate(user)


@router.get("/audit", response_model=list[AuditLogEntry])
def get_audit_log(org_id: uuid.UUID | None = Query(default=None), db: Session = Depends(get_db)) -> list[AuditLogEntry]:
    entries = service.list_audit_log(db, org_id)
    return [AuditLogEntry.model_validate(entry, from_attributes=True) for entry in entries]


@router.get("/reports/overview", response_model=OpsReport)
def get_ops_report(db: Session = Depends(get_db)) -> OpsReport:
    return OpsReport(**service.get_ops_report(db))


# --- Staff and password links (superadmin only)


@router.post("/staff", response_model=AddStaffResponse, status_code=201)
def add_staff(
    payload: AddStaffRequest, actor: User = Depends(require_superadmin), db: Session = Depends(get_db)
) -> AddStaffResponse:
    """Grant a console role. A new email gets an account with no password and
    a one-time setup link; there is no way to become staff by signing up."""
    user, link = service.add_staff(db, actor, payload.email, payload.platform_role)
    return AddStaffResponse(
        user=UserSummary.model_validate(user),
        setup_link=PasswordLinkResponse(token=link[0], purpose="setup", expires_at=link[1]) if link else None,
    )


@router.patch("/users/{user_id}/platform-role", response_model=UserSummary)
def set_platform_role(
    user_id: uuid.UUID,
    payload: SetPlatformRoleRequest,
    actor: User = Depends(require_superadmin),
    db: Session = Depends(get_db),
) -> UserSummary:
    return UserSummary.model_validate(service.set_platform_role(db, actor, user_id, payload.platform_role))


@router.post("/users/{user_id}/password-link", response_model=PasswordLinkResponse)
def issue_password_link(
    user_id: uuid.UUID, actor: User = Depends(require_superadmin), db: Session = Depends(get_db)
) -> PasswordLinkResponse:
    """A one-time set-password link for a user who can't sign in (shown once)."""
    token, purpose, expires_at = service.issue_password_reset_link(db, actor, user_id)
    return PasswordLinkResponse(token=token, purpose=purpose, expires_at=expires_at)


@router.post("/users/{user_id}/enable", response_model=UserSummary)
def enable_user(
    user_id: uuid.UUID, actor: User = Depends(require_superadmin), db: Session = Depends(get_db)
) -> UserSummary:
    return UserSummary.model_validate(service.enable_user(db, actor, user_id))


@router.post("/users/{user_id}/temporary-password", response_model=TemporaryPasswordResponse)
def issue_temporary_password(
    user_id: uuid.UUID, actor: User = Depends(require_superadmin), db: Session = Depends(get_db)
) -> TemporaryPasswordResponse:
    """A temporary password shown once. The tenant changes it after signing in."""
    user, password = service.issue_temporary_password(db, actor, user_id)
    return TemporaryPasswordResponse(email=user.email, temporary_password=password)
