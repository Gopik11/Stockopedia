import pytest

from app.broker.client import AlpacaClient
from app.broker.credential_repository import BrokerCredentialRepository
from app.broker.schemas import BrokerCredentials
from app.core.exceptions import ExternalServiceError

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


def test_get_positions_success(monkeypatch):
    monkeypatch.setattr(
        "app.broker.client.httpx.get",
        lambda url, headers, params=None, timeout=None: DummyResponse(200, [{"symbol": "AAPL", "qty": "10"}]),
    )
    client = AlpacaClient(CREDENTIALS)
    positions = client.get_positions()
    assert positions == [{"symbol": "AAPL", "qty": "10"}]


def test_get_positions_rate_limited(monkeypatch):
    monkeypatch.setattr(
        "app.broker.client.httpx.get",
        lambda url, headers, params=None, timeout=None: DummyResponse(429, None, headers={"Retry-After": "30"}),
    )
    client = AlpacaClient(CREDENTIALS)
    with pytest.raises(ExternalServiceError, match="rate limit"):
        client.get_positions()


def test_get_positions_unauthorized(monkeypatch):
    monkeypatch.setattr(
        "app.broker.client.httpx.get",
        lambda url, headers, params=None, timeout=None: DummyResponse(401, None),
    )
    client = AlpacaClient(CREDENTIALS)
    with pytest.raises(ExternalServiceError, match="credentials"):
        client.get_positions()


def test_sync_positions_creates_positions(client, monkeypatch):
    account_response = client.post("/portfolio/accounts", json={"name": "Broker Account"})
    account_id = account_response.json()["id"]

    monkeypatch.setattr(
        "app.broker.client.httpx.get",
        lambda url, headers, params=None, timeout=None: DummyResponse(
            200, [{"symbol": "AAPL", "qty": "10", "avg_entry_price": "150.0"}]
        ),
    )

    response = client.post(
        "/broker/sync_positions",
        json={"account_id": account_id, "credentials": CREDENTIALS.model_dump()},
    )
    assert response.status_code == 200
    result = response.json()
    assert result["synced"] == [{"symbol": "AAPL", "quantity": 10.0, "avg_cost": 150.0}]

    positions = client.get("/portfolio/positions", params={"account_id": account_id}).json()
    assert positions[0]["instrument"]["symbol"] == "AAPL"


def test_sync_trades_creates_trades(client, monkeypatch):
    account_response = client.post("/portfolio/accounts", json={"name": "Broker Trades"})
    account_id = account_response.json()["id"]

    monkeypatch.setattr(
        "app.broker.client.httpx.get",
        lambda url, headers, params=None, timeout=None: DummyResponse(
            200,
            [
                {
                    "id": "order-1",
                    "symbol": "MSFT",
                    "side": "buy",
                    "filled_qty": "5",
                    "filled_avg_price": "300.0",
                    "filled_at": "2026-01-05T00:00:00Z",
                }
            ],
        ),
    )

    response = client.post(
        "/broker/sync_trades",
        json={"account_id": account_id, "credentials": CREDENTIALS.model_dump()},
    )
    assert response.status_code == 200
    result = response.json()
    assert len(result["synced"]) == 1
    assert result["synced"][0]["symbol"] == "MSFT"


def test_sync_positions_without_credentials_or_registration_fails(client):
    account_response = client.post("/portfolio/accounts", json={"name": "No Creds"})
    account_id = account_response.json()["id"]

    response = client.post("/broker/sync_positions", json={"account_id": account_id})
    assert response.status_code == 502


def test_connect_registers_credentials_for_periodic_sync(client, db_session):
    account_response = client.post("/portfolio/accounts", json={"name": "Registered"})
    account_id = account_response.json()["id"]

    response = client.post(
        "/broker/connect",
        json={"account_id": account_id, "credentials": CREDENTIALS.model_dump()},
    )
    assert response.status_code == 200

    stored_account_ids = [c.account_id for c in BrokerCredentialRepository(db_session).list_all()]
    assert account_id in stored_account_ids
