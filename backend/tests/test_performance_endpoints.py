import uuid
from datetime import date

import pytest
from starlette.websockets import WebSocketDisconnect

from app.db.models.account import Account
from app.db.models.signal import Signal
from tests.conftest import org_id_of, user_id_of

PAST_PRICES = {
    "2020-01-01": 100.0,
    "2020-01-02": 102.0,
    "2020-01-03": 103.0,
    "2020-01-04": 104.0,
    "2020-01-05": 101.0,
    "2020-01-06": 105.0,
    "2020-01-07": 106.0,
    "2020-01-08": 110.0,
}


def _ingest_price_history(client, symbol: str, prices: dict[str, float]) -> None:
    rows = "\n".join(f"{symbol},{day},{price}" for day, price in prices.items())
    csv_content = "symbol,date,close\n" + rows + "\n"
    response = client.post("/market_data/price_history/ingest", files={"file": ("prices.csv", csv_content, "text/csv")})
    assert response.status_code == 200


def _create_signal(db_session, account_id, user_id, asset, signal_date, **fields) -> Signal:
    org_id = db_session.get(Account, account_id).org_id
    signal = Signal(
        id=uuid.uuid4(), portfolio_id=account_id, org_id=org_id, user_id=user_id, asset=asset, date=signal_date, **fields
    )
    db_session.add(signal)
    db_session.commit()
    db_session.refresh(signal)
    return signal


def test_run_now_with_no_pending_signals_returns_zero_evaluated(client):
    client.post("/portfolio/accounts", json={"name": "No Signals"})

    response = client.post("/performance/run_now")

    assert response.status_code == 200
    assert response.json()["evaluated_count"] == 0
    assert response.json()["performance"] == []


def test_run_now_evaluates_pending_signal_and_populates_today_and_history(client, db_session):
    account_id = client.post("/portfolio/accounts", json={"name": "Run Now Test"}).json()["id"]
    user_id = user_id_of(client)
    _ingest_price_history(client, "AAPL", PAST_PRICES)
    _create_signal(
        db_session, account_id, user_id, "AAPL", date(2020, 1, 1), ml_prob_up=0.8, volatility_forecast=0.2
    )

    run_response = client.post("/performance/run_now")
    assert run_response.status_code == 200
    assert run_response.json()["evaluated_count"] == 1

    today_response = client.get("/performance/today", params={"portfolio_id": account_id})
    assert today_response.status_code == 200
    assert len(today_response.json()["performance"]) == 1
    assert today_response.json()["performance"][0]["asset"] == "AAPL"

    history_response = client.get("/performance/history", params={"portfolio_id": account_id})
    assert len(history_response.json()["performance"]) == 1

    scoped = client.get("/performance/history", params={"portfolio_id": account_id, "asset": "AAPL"})
    assert len(scoped.json()["performance"]) == 1
    scoped_miss = client.get("/performance/history", params={"portfolio_id": account_id, "asset": "MSFT"})
    assert len(scoped_miss.json()["performance"]) == 0


def test_today_with_no_performance_returns_empty(client):
    account_id = client.post("/portfolio/accounts", json={"name": "Empty Today"}).json()["id"]

    response = client.get("/performance/today", params={"portfolio_id": account_id})

    assert response.status_code == 200
    assert response.json() == {"date": None, "performance": []}


def test_metrics_endpoint_returns_rows_after_run_now(client, db_session):
    account_id = client.post("/portfolio/accounts", json={"name": "Metrics Endpoint Test"}).json()["id"]
    user_id = user_id_of(client)
    _ingest_price_history(client, "AAPL", PAST_PRICES)
    _create_signal(
        db_session, account_id, user_id, "AAPL", date(2020, 1, 1), ml_prob_up=0.8, volatility_forecast=0.2
    )
    client.post("/performance/run_now")

    response = client.get("/performance/metrics", params={"portfolio_id": account_id})

    assert response.status_code == 200
    body = response.json()["metrics"]
    assert len(body) == 1
    assert body[0]["asset"] == "AAPL"
    assert "alpha_score" in body[0]["metrics"]


def test_alpha_endpoint_returns_ranked_scores_after_run_now(client, db_session):
    account_id = client.post("/portfolio/accounts", json={"name": "Alpha Endpoint Test"}).json()["id"]
    user_id = user_id_of(client)
    _ingest_price_history(client, "AAPL", PAST_PRICES)
    _create_signal(
        db_session, account_id, user_id, "AAPL", date(2020, 1, 1), ml_prob_up=0.8, volatility_forecast=0.2
    )
    client.post("/performance/run_now")

    response = client.get("/performance/alpha", params={"portfolio_id": account_id})

    assert response.status_code == 200
    body = response.json()
    assert body["portfolio_id"] == account_id
    assert len(body["rankings"]) == 1
    assert body["rankings"][0]["asset"] == "AAPL"
    assert body["rankings"][0]["tier"] in ("Tier 1 (High Alpha)", "Tier 2 (Medium Alpha)", "Tier 3 (Low Alpha)")


def test_alpha_analyst_endpoint_after_run_now(client, db_session):
    account_id = client.post("/portfolio/accounts", json={"name": "Analyst Endpoint Test"}).json()["id"]
    user_id = user_id_of(client)
    _ingest_price_history(client, "AAPL", PAST_PRICES)
    _create_signal(
        db_session, account_id, user_id, "AAPL", date(2020, 1, 1), ml_prob_up=0.8, volatility_forecast=0.2
    )
    client.post("/performance/run_now")

    response = client.get("/ai/alpha_analyst", params={"portfolio_id": account_id})

    assert response.status_code == 200
    body = response.json()
    assert body["date"] is not None
    assert body["narrative"]


def test_alpha_analyst_endpoint_with_no_data(client):
    account_id = client.post("/portfolio/accounts", json={"name": "Analyst No Data"}).json()["id"]

    response = client.get("/ai/alpha_analyst", params={"portfolio_id": account_id})

    assert response.status_code == 200
    assert response.json()["date"] is None


def test_ws_performance_sends_snapshot(client):
    with client.websocket_connect(f"/ws/performance?token={client.auth_token}") as websocket:
        message = websocket.receive_json()
        assert message["type"] == "snapshot"


def test_ws_performance_rejects_missing_token(client):
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect("/ws/performance"):
            pass


def test_performance_endpoints_reject_cross_user_portfolio_id(client, second_client):
    account_id = client.post("/portfolio/accounts", json={"name": "Private Performance"}).json()["id"]

    assert second_client.get("/performance/today", params={"portfolio_id": account_id}).status_code == 404
    assert second_client.get("/performance/history", params={"portfolio_id": account_id}).status_code == 404
    assert second_client.get("/performance/metrics", params={"portfolio_id": account_id}).status_code == 404
    assert second_client.get("/performance/alpha", params={"portfolio_id": account_id}).status_code == 404
    assert second_client.get("/ai/alpha_analyst", params={"portfolio_id": account_id}).status_code == 404


def test_run_now_only_evaluates_the_calling_users_own_signals(client, second_client, db_session):
    account_id = client.post("/portfolio/accounts", json={"name": "Isolation Test"}).json()["id"]
    user_id = user_id_of(client)
    _ingest_price_history(client, "AAPL", PAST_PRICES)
    _create_signal(
        db_session, account_id, user_id, "AAPL", date(2020, 1, 1), ml_prob_up=0.8, volatility_forecast=0.2
    )

    response = second_client.post("/performance/run_now")

    assert response.status_code == 200
    assert response.json()["evaluated_count"] == 0


def test_unauthenticated_request_is_rejected(raw_client):
    response = raw_client.get("/performance/today", params={"portfolio_id": 1})

    assert response.status_code == 401
