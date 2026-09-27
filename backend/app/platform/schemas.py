import uuid
from datetime import datetime
from typing import Any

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
