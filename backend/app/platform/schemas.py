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
    entitlements_ver: int
    entitlements: EntitlementsRead


class ProvisionOrgRequest(BaseModel):
    name: str
    plan_code: str
    status: str = "active"
    seats: int | None = None
    owner_email: EmailStr | None = None
    kind: str = "firm"


class PatchSubscriptionRequest(BaseModel):
    plan_code: str | None = None
    status: str | None = None
    seats: int | None = None
    cancel_at_period_end: bool | None = None
    edition_override: str | None = None
    seat_limit_override: int | None = None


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
