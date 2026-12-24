import pytest

from app.broker.client import AlpacaClient
from app.broker.credential_repository import BrokerCredentialRepository
from app.broker.schemas import BrokerCredentials
from app.core.exceptions import ExternalServiceError
from app.db.models.trade import Trade

CREDENTIALS = BrokerCredentials(api_key="key", api_secret="secret", base_url="https://paper-api.alpaca.markets")


class DummyResponse:
    def __init__(self, status_code: int, payload, headers: dict | None = None) -> None:
        self.status_code = status_code
        self._payload = payload
        self.headers = headers or {}

    def json(self):
        return self._payload

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")


class DummyClient:
    def __init__(self, response):
        self.response = response

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def get(self, url, headers, params=None):
        return self.response


def mock_response(monkeypatch, response):
    monkeypatch.setattr(
        "app.broker.client.httpx.Client",
        lambda timeout, follow_redirects: DummyClient(response),
    )


def test_get_positions_success(monkeypatch):
    mock_response(monkeypatch, DummyResponse(200, [{"symbol": "AAPL", "qty": "10"}]))
    assert AlpacaClient(CREDENTIALS).get_positions() == [{"symbol": "AAPL", "qty": "10"}]


def test_get_positions_rate_limited(monkeypatch):
    mock_response(monkeypatch, DummyResponse(429, None, headers={"Retry-After": "30"}))
    with pytest.raises(ExternalServiceError, match="rate limit"):
        AlpacaClient(CREDENTIALS).get_positions()


def test_get_positions_unauthorized(monkeypatch):
    mock_response(monkeypatch, DummyResponse(401, None))
    with pytest.raises(ExternalServiceError, match="credentials"):
        AlpacaClient(CREDENTIALS).get_positions()


def test_sync_positions_creates_positions(client, monkeypatch):
    account_id = client.post("/portfolio/accounts", json={"name": "Broker Account"}).json()["id"]
    mock_response(monkeypatch, DummyResponse(200, [{"symbol": "AAPL", "qty": "10", "avg_entry_price": "150.0"}]))
    response = client.post(
        "/broker/sync_positions",
        json={"account_id": account_id, "credentials": CREDENTIALS.model_dump()},
    )
    assert response.status_code == 200
    assert response.json()["synced"] == [{"symbol": "AAPL", "quantity": 10.0, "avg_cost": 150.0}]
    positions = client.get("/portfolio/positions", params={"account_id": account_id}).json()
    assert positions[0]["instrument"]["symbol"] == "AAPL"


def test_sync_trades_is_idempotent_for_repeated_closed_order(client, db_session, monkeypatch):
    account_id = client.post("/portfolio/accounts", json={"name": "Broker Trades"}).json()["id"]
    order = {
        "id": "order-1",
        "symbol": "MSFT",
        "side": "buy",
        "filled_qty": "5",
        "filled_avg_price": "300.0",
        "filled_at": "2026-01-05T00:00:00Z",
    }
    mock_response(monkeypatch, DummyResponse(200, [order]))
    payload = {"account_id": account_id, "credentials": CREDENTIALS.model_dump()}

    first = client.post("/broker/sync_trades", json=payload)
    second = client.post("/broker/sync_trades", json=payload)

    assert first.status_code == second.status_code == 200
    assert len(first.json()["synced"]) == 1
    assert second.json()["synced"] == []
    assert db_session.query(Trade).filter_by(account_id=account_id, external_order_id="order-1").count() == 1


def test_sync_positions_without_credentials_or_registration_fails(client):
    account_id = client.post("/portfolio/accounts", json={"name": "No Creds"}).json()["id"]
    response = client.post("/broker/sync_positions", json={"account_id": account_id})
    assert response.status_code == 502


def test_connect_registers_credentials_for_periodic_sync(client, db_session):
    account_id = client.post("/portfolio/accounts", json={"name": "Registered"}).json()["id"]
    response = client.post(
        "/broker/connect",
        json={"account_id": account_id, "credentials": CREDENTIALS.model_dump()},
    )
    assert response.status_code == 200
    stored_account_ids = [c.account_id for c in BrokerCredentialRepository(db_session).list_all()]
    assert account_id in stored_account_ids
