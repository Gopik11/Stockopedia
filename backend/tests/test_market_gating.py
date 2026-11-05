"""Market AND plan gating: research and broker sync are whole-deployment flags.
On India they're off for every org, Enterprise included, and their background
jobs never start; on the US nothing changes."""

import pytest
from starlette.websockets import WebSocketDisconnect

from app.db.models.organization import Organization
from app.entitlements import resolve
from app.main import background_jobs
from app.reports.ai_weekly_analyst import generate_weekly_analysis
from tests.conftest import org_id_of
from tests.test_stock_signals_router import _grant_labs

RESEARCH_ENDPOINTS = [
    ("get", "/stock-signals/latest", None),
    ("get", "/hidden-gems/latest", None),
    ("get", "/intelligence/today?portfolio_id={account}", None),
    ("post", "/ai/daily_briefing", {}),
    ("get", "/ai/alpha_analyst?portfolio_id={account}", None),
    ("get", "/ai/allocation_analyst?portfolio_id={account}", None),
    ("get", "/ai/company_synopsis/AAPL", None),
    ("get", "/performance/alpha?portfolio_id={account}", None),
    ("get", "/performance/today?portfolio_id={account}", None),
    ("post", "/predict/signals", {}),
]

ALL_JOBS = {
    "broker_sync", "intelligence", "signal_evaluation", "weekly_report", "alert_notifications",
    "stock_signals", "hidden_gems", "forecast_training", "forecast_scoring",
}


@pytest.fixture(autouse=True)
def fake_redis(monkeypatch):
    # The US calls reach the real research handlers, which check run locks in
    # Redis; CI has no Redis server (same pattern as test_hidden_gems_router).
    import fakeredis

    from app.market_data import cache

    monkeypatch.setattr(cache, "redis_client", fakeredis.FakeRedis(decode_responses=True))


@pytest.fixture
def enterprise_client(client, db_session):
    _grant_labs(db_session, org_id_of(client))
    client.account_id = client.post("/portfolio/accounts", json={"name": "Gating"}).json()["id"]
    return client


def _call(client, method, path, body):
    path = path.format(account=client.account_id)
    return client.get(path) if method == "get" else client.post(path, json=body)


@pytest.mark.parametrize("method,path,body", RESEARCH_ENDPOINTS)
def test_research_refuses_even_enterprise_on_india(enterprise_client, market, method, path, body):
    market("IN")
    response = _call(enterprise_client, method, path, body)
    assert response.status_code == 403, response.text
    assert "StockNova India" in response.text


@pytest.mark.parametrize("method,path,body", RESEARCH_ENDPOINTS)
def test_research_is_not_market_blocked_on_us(enterprise_client, market, method, path, body):
    market("US")
    response = _call(enterprise_client, method, path, body)
    # Whatever the endpoint itself answers (data, empty, validation), the
    # market gate never refuses on US.
    assert "not available on" not in response.text


def test_broker_sync_is_market_blocked_on_india_only(enterprise_client, market):
    market("IN")
    response = enterprise_client.post("/broker/sync_positions", json={"account_id": enterprise_client.account_id})
    assert response.status_code == 403 and "StockNova India" in response.text

    market("US")
    response = enterprise_client.post("/broker/sync_positions", json={"account_id": enterprise_client.account_id})
    assert "not available on" not in response.text


def test_tracking_still_works_on_india_without_research_scores(enterprise_client, market):
    market("IN")
    assert enterprise_client.get("/portfolio/accounts").status_code == 200
    response = enterprise_client.get(f"/predict/portfolio_data/{enterprise_client.account_id}")
    assert response.status_code == 200
    body = response.json()
    assert body["forecasts_by_symbol"] == {} and body["forecast"] is None and body["weak_share_by_horizon"] == {}


def test_research_websockets_close_on_india(enterprise_client, market):
    market("IN")
    for path in ("/ws/intelligence", "/ws/performance"):
        with pytest.raises(WebSocketDisconnect):
            with enterprise_client.websocket_connect(f"{path}?token={enterprise_client.auth_token}") as websocket:
                websocket.receive_json()

    market("US")
    with enterprise_client.websocket_connect(f"/ws/intelligence?token={enterprise_client.auth_token}") as websocket:
        assert websocket.receive_json()["type"] == "snapshot"


def test_market_flags_cap_plan_features(enterprise_client, db_session, market):
    org = db_session.get(Organization, org_id_of(enterprise_client))
    org.feature_overrides = {"labs": True, "broker_import": True}
    db_session.commit()

    market("US")
    assert resolve(db_session, org).features["broker_import"] is True

    market("IN")
    features = resolve(db_session, org).features
    assert features["broker_import"] is False  # the market wins over the override
    assert features["labs"] is True  # flags the market doesn't define are untouched


def test_market_disabled_jobs_never_start(market):
    market("US")
    assert {name for name, _ in background_jobs()} == ALL_JOBS

    market("IN")
    assert {name for name, _ in background_jobs()} == {"weekly_report", "alert_notifications"}


def test_weekly_review_drops_suggested_actions_on_india(market):
    report = {
        "summary": {"total_return": -0.03},
        "contributors": {"top": [], "bottom": [{"asset": "AAA", "contribution": -0.02}]},
    }
    market("US")
    assert generate_weekly_analysis(report)["recommended_actions"]

    market("IN")
    analysis = generate_weekly_analysis(report)
    assert analysis["recommended_actions"] == []
    assert analysis["narrative_summary"]  # the descriptive review stays


def test_weekly_review_endpoint_stays_open_on_india(enterprise_client, market):
    market("IN")
    response = enterprise_client.get(f"/ai/weekly_report?portfolio_id={enterprise_client.account_id}")
    assert response.status_code == 200
    assert response.json()["recommended_actions"] == []
