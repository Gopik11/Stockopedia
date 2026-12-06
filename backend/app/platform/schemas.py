import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, EmailStr

from app.auth.schemas import EntitlementsRead


class OrgSummary(BaseModel):
    id: uuid.UUID
    name: str
    slug: str
    status: str
    plan_code: str | None
    subscription_status: str | None
    created_at: datetime


class OrgDetail(OrgSummary):
    edition_override: str | None
    seat_limit_override: int | None
    account_limit_override: int | None
    entitlements_ver: int
    entitlements: EntitlementsRead


class ProvisionOrgRequest(BaseModel):
    name: str
    plan_code: str
    status: str = "active"
    seats: int | None = None
    # How many portfolio Accounts this org may hold — set here at provisioning
    # time per product decision (Enterprise accounts aren't self-serve), and
    # adjustable later via PatchSubscriptionRequest.account_limit_override.
    account_limit: int | None = None
    owner_email: EmailStr | None = None
    kind: str = "firm"


class PatchSubscriptionRequest(BaseModel):
    plan_code: str | None = None
    status: str | None = None
    seats: int | None = None
    cancel_at_period_end: bool | None = None
    edition_override: str | None = None
    seat_limit_override: int | None = None
    account_limit_override: int | None = None


class UserSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    is_platform_admin: bool
    platform_role: str | None
    disabled_at: datetime | None
    last_org_id: uuid.UUID | None
    created_at: datetime


class AuditLogEntry(BaseModel):
    id: uuid.UUID
    actor_user_id: uuid.UUID | None
    org_id: uuid.UUID | None
    action: str
    target: str | None
    meta: dict[str, Any]
    created_at: datetime


class OpsReport(BaseModel):
    """A simple, real-time snapshot for the superadmin console — no time-series
    charting, just the counts an operator actually checks day to day."""

    total_orgs: int
    total_users: int
    platform_admin_count: int
    orgs_by_plan: dict[str, int]
    orgs_by_subscription_status: dict[str, int]
    new_orgs_last_7_days: int
    new_orgs_last_30_days: int
    total_seats_used: int
    estimated_mrr_cents: int
    disabled_user_count: int


# Staff roles that can use the Platform console (see auth.dependencies.get_platform_admin).
StaffRole = Literal["superadmin", "billing_ops"]


class AddStaffRequest(BaseModel):
    email: EmailStr
    platform_role: StaffRole


class SetPlatformRoleRequest(BaseModel):
    platform_role: StaffRole | None  # None revokes console access


class PasswordLinkResponse(BaseModel):
    """A one-time set-password token, shown to the admin once. The console
    turns it into a link: <site>/set-password#token=<token>."""

    token: str
    purpose: Literal["setup", "reset"]
    expires_at: datetime


class AddStaffResponse(BaseModel):
    user: UserSummary
    # Set when the account has no password yet (new, or never activated).
    setup_link: PasswordLinkResponse | None = None

class TemporaryPasswordResponse(BaseModel):
    """Shown once. Not stored. Superadmin copies it and shares it out of band.
    The tenant should change it after signing in."""
    email: str
    temporary_password: str
    must_change: bool = True
