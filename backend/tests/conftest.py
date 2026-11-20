import os
import uuid
from datetime import date, timedelta

# Must run before any import that touches app.core.config's cached Settings
# singleton: TestClient requests are plain http://testserver, with no TLS and
# no reverse proxy to set X-Forwarded-Proto, so the broker-connect HTTPS
# guard (app.broker.router._require_https) needs the documented local/test
# escape hatch — exactly the non-TLS environment it exists for.
os.environ.setdefault("STOCKNOVA_ALLOW_INSECURE_BROKER", "true")

import numpy as np
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.auth.jwt import decode_token
from app.db.base import Base
from app.db.models.account import Account
from app.db.models.plan import Plan
from app.db.models.price_history import PriceHistory
from app.db.models.signal import Signal
from app.db.models.signal_performance import SignalPerformance
from app.db.session import get_db
from app.main import app
from app.portfolio import crud

TEST_DATABASE_URL = "sqlite:///:memory:"

engine = create_engine(
    TEST_DATABASE_URL, connect_args={"check_same_thread": False}, poolclass=StaticPool
)
TestingSessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)

# Mirrors the seed data inserted by alembic migrations 0010, 0015, and 0019
# for real deployments — the test DB is built from the ORM metadata directly
# (never via alembic), so it needs its own copy of this reference data.
_SEED_PLANS = [
    Plan(
        code="mini", name="Mini", edition="mini", price_cents=4900, currency="usd",
        interval="month", trial_days=14, seat_limit=3, account_limit=3, is_public=True, active=True,
        features={
            "labs": False, "roles": False, "audit": False, "multi_book_rollup": False,
            "ai_notes": True, "weekly_pdf": True, "broker_import": True, "sso": False,
        },
    ),
    Plan(
        code="enterprise", name="Enterprise", edition="enterprise", price_cents=249000, currency="usd",
        interval="month", trial_days=14, seat_limit=25, account_limit=5, is_public=True, active=True,
        features={
            "labs": True, "roles": True, "audit": True, "multi_book_rollup": True,
            "ai_notes": True, "weekly_pdf": True, "broker_import": True, "sso": True,
        },
    ),
    Plan(
        code="internal", name="Internal", edition="enterprise", price_cents=0, currency="usd",
        interval="month", trial_days=0, seat_limit=None, account_limit=None, is_public=False, active=True,
        features={
            "labs": True, "roles": True, "audit": True, "multi_book_rollup": True,
            "ai_notes": True, "weekly_pdf": True, "broker_import": True, "sso": True,
        },
    ),
]


@pytest.fixture(autouse=True)
def setup_database():
    Base.metadata.create_all(bind=engine)
    seed_db = TestingSessionLocal()
    try:
        for plan in _SEED_PLANS:
            seed_db.merge(plan)
        seed_db.commit()
    finally:
        seed_db.close()
    yield
    Base.metadata.drop_all(bind=engine)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db


# Real Mini orgs are capped at 1 account (see Plan.account_limit / migration
# 0015) — but this suite's `client`/`second_client` fixtures are used
# throughout as a general "give me a workspace to test with" primitive, where
# individual tests routinely create several accounts purely for isolation
# testing, unrelated to that real billing cap. Raising the fixture org's
# account_limit_override here is the same lever a platform admin uses in
# production (see app.platform.service.patch_subscription) to grant a
# specific org more capacity — it doesn't weaken the real Mini default,
# which is still exercised directly by test_account_provisioning.py.
_TEST_ACCOUNT_LIMIT = 20


def make_authenticated_client(email: str, password: str = "DefaultPass123") -> TestClient:
    """Registers a fresh user and returns a `TestClient` with that user's access token
    attached as a default header on every subsequent request — so existing tests written
    before auth existed don't need to be rewritten to pass an Authorization header
    explicitly. Also exposes the raw token as `.auth_token` for WebSocket tests, which
    authenticate via a `?token=` query param instead (browsers can't set WS headers)."""
    test_client = TestClient(app)
    response = test_client.post("/auth/register", json={"email": email, "password": password})
    token = response.json()["access_token"]
    test_client.headers.update({"Authorization": f"Bearer {token}"})
    test_client.auth_token = token

    from app.auth.jwt import decode_access_claims
    from app.db.models.organization import Organization

    org_id = uuid.UUID(decode_access_claims(token)["org_id"])
    db = TestingSessionLocal()
    try:
        org = db.get(Organization, org_id)
        org.account_limit_override = _TEST_ACCOUNT_LIMIT
        db.commit()
    finally:
        db.close()

    return test_client


@pytest.fixture
def client():
    return make_authenticated_client("default-test-user@example.com")


@pytest.fixture
def raw_client():
    """An unauthenticated `TestClient`, for testing the auth flow (register/login/refresh)
    and unauthorized-access rejection itself."""
    return TestClient(app)


@pytest.fixture
def second_client():
    """A second, distinct authenticated user — for multi-tenant isolation tests."""
    return make_authenticated_client("second-test-user@example.com")


@pytest.fixture
def db_session():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


PRICE_HISTORY_SYMBOLS = ["AAPL", "MSFT", "GOOGL", "AMZN"]


@pytest.fixture
def seeded_price_history():
    """Ingests ~60 days of realistic (geometric random-walk) real, calendar-dated
    daily closing prices, ending today, for `PRICE_HISTORY_SYMBOLS` — real
    `PriceHistory` rows, not the old mock market-tick-stream fixture this
    replaced (`intelligence.pipeline` no longer reads from that stream at all —
    see its own docstring). A test using this fixture still needs to create a
    position in one of `PRICE_HISTORY_SYMBOLS` for the daily intelligence
    pipeline to generate anything, since signals are now scoped to an
    account's actual holdings, not a fixed global symbol list."""
    db = TestingSessionLocal()
    try:
        rng = np.random.default_rng(123)
        for symbol in PRICE_HISTORY_SYMBOLS:
            instrument = crud.get_or_create_instrument(db, symbol)
            prices = 100 * np.cumprod(1 + rng.normal(0.0003, 0.01, 60))
            for i, price in enumerate(prices):
                price_date = date.today() - timedelta(days=len(prices) - 1 - i)
                db.add(PriceHistory(instrument_id=instrument.id, price_date=price_date, close_price=float(price)))
        db.commit()
    finally:
        db.close()

    yield


def user_id_of(client) -> uuid.UUID:
    """Decodes the (user-scoped) access token a `client`/`second_client` fixture
    carries back into the underlying `User.id` — for tests that need to seed rows
    directly against the DB rather than through the API."""
    return decode_token(client.auth_token, expected_type="access")


def org_id_of(client) -> uuid.UUID:
    """Decodes the caller's workspace id from the same access token — every
    account/trade/position/lab-artifact row is now tenant-scoped by org_id,
    not user_id (see app.portfolio.service.require_account)."""
    from app.auth.jwt import decode_access_claims

    claims = decode_access_claims(client.auth_token)
    return uuid.UUID(claims["org_id"])


_SIGNAL_FIELDS = {
    "ml_prob_up",
    "regime",
    "trend_direction",
    "factor_drift",
    "correlation_spike_prob",
    "volatility_forecast",
}
_PERFORMANCE_FIELDS = {
    "horizon_return_1d",
    "horizon_return_3d",
    "horizon_return_7d",
    "realized_vol",
    "realized_regime",
    "hit_rate",
    "error",
    "alpha_contribution",
}


def seed_performance_row(
    db_session, account_id: int, user_id: uuid.UUID, asset: str, day_offset: int, **overrides
) -> tuple[Signal, SignalPerformance]:
    """Directly creates one evaluated (`Signal`, `SignalPerformance`) pair — the
    shared fixture data builder for the Phase 5 performance/metrics/alpha-engine
    test suites, which need full control over both the "predicted" (`Signal`) and
    "realized" (`SignalPerformance`) sides of a row without running the full
    evaluation pipeline (and its `PriceHistory` dependency) each time."""
    signal_fields = {key: overrides.pop(key) for key in list(overrides) if key in _SIGNAL_FIELDS}
    perf_fields = {key: overrides.pop(key) for key in list(overrides) if key in _PERFORMANCE_FIELDS}
    assert not overrides, f"Unrecognized fields: {overrides}"

    row_date = date(2026, 1, 1) + timedelta(days=day_offset)
    org_id = db_session.get(Account, account_id).org_id

    signal = Signal(
        id=uuid.uuid4(),
        portfolio_id=account_id,
        org_id=org_id,
        user_id=user_id,
        asset=asset,
        date=row_date,
        ml_prob_up=signal_fields.get("ml_prob_up"),
        regime=signal_fields.get("regime"),
        trend_direction=signal_fields.get("trend_direction"),
        factor_drift=signal_fields.get("factor_drift"),
        correlation_spike_prob=signal_fields.get("correlation_spike_prob"),
        volatility_forecast=signal_fields.get("volatility_forecast"),
    )
    db_session.add(signal)
    db_session.commit()
    db_session.refresh(signal)

    perf = SignalPerformance(
        id=uuid.uuid4(),
        signal_id=signal.id,
        user_id=user_id,
        org_id=org_id,
        portfolio_id=account_id,
        asset=asset,
        date=row_date,
        horizon_return_1d=perf_fields.get("horizon_return_1d"),
        horizon_return_3d=perf_fields.get("horizon_return_3d"),
        horizon_return_7d=perf_fields.get("horizon_return_7d"),
        realized_vol=perf_fields.get("realized_vol"),
        realized_regime=perf_fields.get("realized_regime"),
        hit_rate=perf_fields.get("hit_rate"),
        error=perf_fields.get("error"),
        alpha_contribution=perf_fields.get("alpha_contribution"),
    )
    db_session.add(perf)
    db_session.commit()
    db_session.refresh(perf)
    return signal, perf


@pytest.fixture
def market(monkeypatch):
    """Switch the deployment's market (settings.MARKET) for one test."""
    from app.markets import registry

    def use(code):
        monkeypatch.setattr(registry.settings, "MARKET", code)
        registry.get_market.cache_clear()
        return registry.get_market()

    yield use
    registry.get_market.cache_clear()


@pytest.fixture(autouse=True)
def rate_limit_store(monkeypatch):
    """A fresh in-memory Redis for the sign-in rate limiter in every test: no
    counts leak between tests, and nothing waits on a real Redis (CI has none)."""
    import types

    import fakeredis

    from app.auth import rate_limit

    store = fakeredis.FakeRedis(decode_responses=True)
    monkeypatch.setattr(rate_limit, "cache", types.SimpleNamespace(redis_client=store))
    yield store
