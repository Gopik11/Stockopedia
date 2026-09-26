import uuid
from datetime import datetime, timedelta, timezone

import pytest

from app.db.models.membership import Membership
from app.db.models.organization import Organization
from app.db.models.plan import Plan
from app.db.models.subscription import Subscription
from app.db.models.user import User
from app.entitlements import resolve


def _make_org(db_session, **overrides) -> Organization:
    org = Organization(name=overrides.pop("name", "Acme"), slug=overrides.pop("slug", f"acme-{uuid.uuid4().hex[:8]}"), **overrides)
    db_session.add(org)
    db_session.commit()
    db_session.refresh(org)
    return org


def _make_subscription(db_session, org: Organization, plan_code: str, status: str, **overrides) -> Subscription:
    sub = Subscription(org_id=org.id, plan_code=plan_code, status=status, **overrides)
    db_session.add(sub)
    db_session.commit()
    db_session.refresh(sub)
    return sub


def test_resolve_active_mini_grants_mini_edition_without_labs(db_session):
    org = _make_org(db_session)
    _make_subscription(db_session, org, "mini", "active")

    ent = resolve(db_session, org)

    assert ent.access is True
    assert ent.edition == "mini"
    assert ent.grace is False
    assert ent.features["labs"] is False


def test_resolve_active_enterprise_grants_labs(db_session):
    org = _make_org(db_session)
    _make_subscription(db_session, org, "enterprise", "active")

    ent = resolve(db_session, org)

    assert ent.access is True
    assert ent.edition == "enterprise"
    assert ent.features["labs"] is True


def test_resolve_past_due_still_grants_access_with_grace(db_session):
    org = _make_org(db_session)
    _make_subscription(db_session, org, "enterprise", "past_due")

    ent = resolve(db_session, org)

    assert ent.access is True
    assert ent.grace is True


def test_resolve_canceled_subscription_denies_access_and_downgrades_to_mini(db_session):
    org = _make_org(db_session)
    _make_subscription(db_session, org, "enterprise", "canceled")

    ent = resolve(db_session, org)

    assert ent.access is False
    assert ent.edition == "mini"
    assert all(value is False for value in ent.features.values())


def test_resolve_no_subscription_denies_access(db_session):
    org = _make_org(db_session)

    ent = resolve(db_session, org)

    assert ent.access is False
    assert ent.edition == "mini"


def test_resolve_suspended_org_denies_access_even_with_active_subscription(db_session):
    org = _make_org(db_session, status="suspended")
    _make_subscription(db_session, org, "enterprise", "active")

    ent = resolve(db_session, org)

    assert ent.access is False


def test_resolve_edition_override_wins_over_plan_edition(db_session):
    org = _make_org(db_session, edition_override="mini")
    _make_subscription(db_session, org, "enterprise", "active")

    ent = resolve(db_session, org)

    assert ent.access is True
    assert ent.edition == "mini"


def test_resolve_feature_overrides_merge_on_top_of_plan_features(db_session):
    org = _make_org(db_session, feature_overrides={"labs": True})
    _make_subscription(db_session, org, "mini", "active")

    ent = resolve(db_session, org)

    assert ent.features["labs"] is True
    assert ent.features["roles"] is False


def test_resolve_reports_role_for_given_user(db_session):
    org = _make_org(db_session)
    _make_subscription(db_session, org, "mini", "active")
    user = User(email="member@example.com", password_hash="x")
    db_session.add(user)
    db_session.commit()
    db_session.add(Membership(org_id=org.id, user_id=user.id, role="admin"))
    db_session.commit()

    ent = resolve(db_session, org, user_id=user.id)

    assert ent.role == "admin"
