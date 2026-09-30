import time
import uuid
from datetime import date, datetime, timezone

import fakeredis
import pytest

from app.auth.jwt import create_access_token, decode_access_claims
from app.db.models.organization import Organization
from app.db.models.stock_signal import StockSignal
from app.db.models.user import User
from app.stock_signals import pipeline, router as stock_signals_router
from tests.test_write_role_enforcement import _invite_as_viewer_and_get_scoped_token

RUN_DATE = date(2026, 9, 29)


@pytest.fixture(autouse=True)
def fake_redis(monkeypatch):
    from app.market_data import cache

    client = fakeredis.FakeRedis(decode_responses=True)
    monkeypatch.setattr(cache, "redis_client", client)
    yield client


def _org_id_from_token(token: str) -> uuid.UUID:
    return uuid.UUID(decode_access_claims(token)["org_id"])


def _grant_labs(db_session, org_id: uuid.UUID, edition: str | None = "enterprise") -> None:
    org = db_session.get(Organization, org_id)
    org.feature_overrides = {"labs": True}
    org.edition_override = edition
    db_session.commit()


def _seed(db_session, count: int = 120, run_date: date = RUN_DATE) -> None:
    computed_at = datetime(2026, 9, 29, 22, 30, tzinfo=timezone.utc)
    for rank in range(1, count + 1):
        composite = 90 - rank * 0.5
        db_session.add(
            StockSignal(
                run_date=run_date, symbol=f"S{rank:03d}", company_name=f"Company {rank}", sector="Energy",
                rank=rank, financial_score=6.0, trend_score_day=6.0, trend_score_week=6.0, trend_score_month=6.0,
                sector_score=5.0, sentiment_score=5.0, composite_day=composite, composite_week=composite,
                composite_month=composite, direction_day="Likely Up", direction_week="Likely Up",
                direction_month="Neutral / Uncertain", key_reasons=["20-day return +4.0%"], assumptions=[],
                inputs={}, universe_as_of="2026-09-29", engine_version="stock-signals-v1", computed_at=computed_at,
            )
        )
    db_session.commit()


def test_mini_workspace_without_labs_is_refused(client):
    assert client.get("/stock-signals/latest").status_code == 403
    assert client.post("/stock-signals/run").status_code == 403


def test_enterprise_lab_gets_the_requested_json_shape(client, db_session):
    _grant_labs(db_session, _org_id_from_token(client.auth_token))
    _seed(db_session)

    body = client.get("/stock-signals/latest").json()

    for key in ("analysis_timestamp", "subscription_tier", "selected_stocks"):
        assert key in body
    assert body["subscription_tier"] == "enterprise"
    assert body["universe"] == "S&P 500"
    assert body["universe_size"] == 120
    assert len(body["ranked"]) == 100  # default limit
    assert len(body["selected_stocks"]) == 5
    first = body["selected_stocks"][0]
    assert set(first) == {
        "ticker", "company_name", "composite_score", "direction_next_day",
        "direction_next_week", "direction_next_month", "key_reasons",
    }
    assert "not investment advice" in body["disclaimer"]
    assert "LLM" in body["sentiment_source"]


def test_selection_is_stable_for_a_day_and_drawn_from_the_top_100(client, db_session):
    _grant_labs(db_session, _org_id_from_token(client.auth_token))
    _seed(db_session, count=150)

    first = client.get("/stock-signals/latest").json()["selected_stocks"]
    second = client.get("/stock-signals/latest").json()["selected_stocks"]

    assert first == second
    ranks = {f"S{rank:03d}": rank for rank in range(1, 151)}
    assert all(ranks[stock["ticker"]] <= 100 for stock in first)


def test_mini_edition_with_a_labs_override_gets_two_from_the_top_50(client, db_session):
    _grant_labs(db_session, _org_id_from_token(client.auth_token), edition=None)
    _seed(db_session)

    body = client.get("/stock-signals/latest").json()

    assert body["subscription_tier"] == "mini"
    assert len(body["selected_stocks"]) == 2
    assert all(int(stock["ticker"][1:]) <= 50 for stock in body["selected_stocks"])


def test_empty_state_before_the_first_run(client, db_session):
    _grant_labs(db_session, _org_id_from_token(client.auth_token))

    body = client.get("/stock-signals/latest").json()

    assert body["ranked"] == [] and body["selected_stocks"] == []
    assert body["run_date"] is None


def test_viewer_can_read_but_cannot_start_a_run(raw_client, db_session):
    owner_token, viewer_token = _invite_as_viewer_and_get_scoped_token(
        raw_client, "signals-owner@example.com", "signals-viewer@example.com"
    )
    _grant_labs(db_session, _org_id_from_token(owner_token))
    _seed(db_session, count=10)
    headers = {"Authorization": f"Bearer {viewer_token}"}

    assert raw_client.get("/stock-signals/latest", headers=headers).status_code == 200
    assert raw_client.post("/stock-signals/run", headers=headers).status_code == 403


def _platform_admin_headers(db_session, email: str, role: str = "superadmin") -> dict:
    admin = User(email=email, password_hash="x", is_platform_admin=True, platform_role=role)
    db_session.add(admin)
    db_session.commit()
    token = create_access_token(admin.id, claims={"org_id": None, "platform": True, "role": role})
    return {"Authorization": f"Bearer {token}"}


def test_enterprise_owner_cannot_start_a_run(client, db_session, monkeypatch):
    _grant_labs(db_session, _org_id_from_token(client.auth_token))
    started: list[int] = []
    monkeypatch.setattr(stock_signals_router, "run_job", lambda limit: started.append(limit))

    assert client.post("/stock-signals/run").status_code == 403
    assert client.get("/stock-signals/status").status_code == 403
    assert started == []


def test_billing_ops_platform_admin_cannot_start_a_run(raw_client, db_session, monkeypatch):
    headers = _platform_admin_headers(db_session, "signals-billing-ops@example.com", role="billing_ops")
    started: list[int] = []
    monkeypatch.setattr(stock_signals_router, "run_job", lambda limit: started.append(limit))

    assert raw_client.post("/stock-signals/run", headers=headers).status_code == 403
    assert started == []


def test_superadmin_starts_a_run_in_the_background_and_a_concurrent_run_is_refused(
    raw_client, client, db_session, monkeypatch
):
    headers = _platform_admin_headers(db_session, "signals-superadmin@example.com")
    started: list[int] = []
    monkeypatch.setattr(stock_signals_router, "run_job", lambda limit: started.append(limit))

    response = raw_client.post("/stock-signals/run", headers=headers)
    assert response.status_code == 202
    assert started == [0]

    pipeline.acquire_run_lock()
    assert raw_client.post("/stock-signals/run", headers=headers).status_code == 409
    _grant_labs(db_session, _org_id_from_token(client.auth_token))
    assert client.get("/stock-signals/latest").json()["run_in_progress"] is True


def test_superadmin_status_reports_the_last_run(raw_client, db_session):
    headers = _platform_admin_headers(db_session, "signals-status-admin@example.com")

    empty = raw_client.get("/stock-signals/status", headers=headers).json()
    assert empty == {"run_in_progress": False, "last_run_date": None, "last_run_symbols": 0, "last_computed_at": None}

    _seed(db_session, count=10)
    pipeline.acquire_run_lock()
    body = raw_client.get("/stock-signals/status", headers=headers).json()
    assert body["run_in_progress"] is True
    assert body["last_run_date"] == "2026-09-29"
    assert body["last_run_symbols"] == 10
    assert body["last_computed_at"].startswith("2026-09-29T22:30")


def test_a_stale_lock_from_a_dead_process_does_not_block_a_manual_run(
    raw_client, db_session, monkeypatch, fake_redis
):
    headers = _platform_admin_headers(db_session, "signals-stale-lock-admin@example.com")
    monkeypatch.setattr(stock_signals_router, "run_job", lambda limit: None)
    pipeline.acquire_run_lock()
    fake_redis.pexpire(pipeline.RUN_LOCK_KEY, 20)  # the owner died and stopped heartbeating
    time.sleep(0.05)

    assert raw_client.get("/stock-signals/status", headers=headers).json()["run_in_progress"] is False
    assert raw_client.post("/stock-signals/run", headers=headers).status_code == 202
