"""Single source of truth for what an organization's subscription actually
grants. Nothing else in this codebase should re-derive this logic — the JWT's
own `edition`/`role` claims are a *cache* of what this function returned at
token-issue time, re-verified for real on every `/auth/me` call (see
`app.auth.service`) so a downgrade takes effect without waiting for the token
to expire.
"""

from dataclasses import dataclass
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models.account import Account
from app.db.models.membership import Membership
from app.db.models.organization import Organization
from app.db.models.plan import Plan
from app.db.models.subscription import OPEN_STATUSES, Subscription
from app.markets.registry import get_market

# A subscription in any of these statuses grants real access to the app.
# "past_due" still grants access (see `grace` below) — a failed card shouldn't
# instantly lock a paying customer out; it should nudge them to fix billing.
ACCESS_STATUSES = ("trialing", "active", "past_due")

DEFAULT_FEATURES: dict[str, bool] = {
    "labs": False,
    "roles": False,
    "audit": False,
    "multi_book_rollup": False,
    "ai_notes": False,
    "weekly_pdf": False,
    "broker_import": False,
    "sso": False,
}


@dataclass
class Entitlements:
    org_id: UUID
    org_name: str
    org_slug: str
    edition: str
    access: bool
    grace: bool
    features: dict[str, bool]
    plan_code: str | None
    status: str | None
    role: str | None
    seats_used: int
    seat_limit: int | None
    accounts_used: int
    account_limit: int | None
    entitlements_ver: int

    def as_dict(self) -> dict[str, Any]:
        return {
            "org": {"id": str(self.org_id), "name": self.org_name, "slug": self.org_slug},
            "edition": self.edition,
            "access": self.access,
            "grace": self.grace,
            "features": self.features,
            "plan_code": self.plan_code,
            "status": self.status,
            "role": self.role,
            "seats_used": self.seats_used,
            "seat_limit": self.seat_limit,
            "accounts_used": self.accounts_used,
            "account_limit": self.account_limit,
            "entitlements_ver": self.entitlements_ver,
        }


def get_open_subscription(db: Session, org_id: UUID) -> Subscription | None:
    return db.scalar(
        select(Subscription)
        .where(Subscription.org_id == org_id, Subscription.status.in_(OPEN_STATUSES))
        .order_by(Subscription.created_at.desc())
    )


def resolve(db: Session, org: Organization, user_id: UUID | None = None) -> Entitlements:
    subscription = get_open_subscription(db, org.id)
    plan = db.get(Plan, subscription.plan_code) if subscription else None

    if org.status == "suspended":
        access = False
    elif subscription is None:
        access = False
    else:
        access = subscription.status in ACCESS_STATUSES

    edition = org.edition_override or (plan.edition if plan else "mini")
    plan_features = dict(plan.features) if plan and plan.features else {}
    # DEFAULT_FEATURES first so a plan row missing a newer flag still resolves it
    # to a safe False rather than the caller having to guard every lookup.
    features = {**DEFAULT_FEATURES, **plan_features, **(org.feature_overrides or {})}

    grace = subscription is not None and subscription.status == "past_due"

    if not access:
        edition = "mini"
        features = dict(DEFAULT_FEATURES)

    # Market AND plan: a flag the deployment's market has off (e.g.
    # broker_import on India) stays off whatever the plan or override says.
    for name, market_allowed in get_market().features.items():
        if name in features and not market_allowed:
            features[name] = False

    seats_used = db.scalar(select(func.count()).select_from(Membership).where(Membership.org_id == org.id)) or 0
    seat_limit = (
        org.seat_limit_override if org.seat_limit_override is not None else (plan.seat_limit if plan else None)
    )

    accounts_used = db.scalar(select(func.count()).select_from(Account).where(Account.org_id == org.id)) or 0
    account_limit = (
        org.account_limit_override
        if org.account_limit_override is not None
        else (plan.account_limit if plan else None)
    )

    role = None
    if user_id is not None:
        membership = db.scalar(select(Membership).where(Membership.org_id == org.id, Membership.user_id == user_id))
        role = membership.role if membership else None

    return Entitlements(
        org_id=org.id,
        org_name=org.name,
        org_slug=org.slug,
        edition=edition,
        access=access,
        grace=grace,
        features=features,
        plan_code=subscription.plan_code if subscription else None,
        status=subscription.status if subscription else None,
        role=role,
        seats_used=seats_used,
        seat_limit=seat_limit,
        accounts_used=accounts_used,
        account_limit=account_limit,
        entitlements_ver=org.entitlements_ver,
    )
