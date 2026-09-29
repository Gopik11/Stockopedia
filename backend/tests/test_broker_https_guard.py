"""POST /broker/connect must refuse to accept real broker API credentials
over a connection it can't tell is TLS-protected — see
app.broker.router._require_https. The test suite runs with
STOCKNOVA_ALLOW_INSECURE_BROKER=true (see conftest.py) so every other broker
test can keep calling this endpoint over TestClient's plain http://testserver
without needing this header on every call; these tests flip that off to
actually exercise the guard itself."""

from app.core.config import settings


def _connect_payload(account_id: int) -> dict:
    return {
        "account_id": account_id,
        "credentials": {"api_key": "k", "api_secret": "s", "base_url": "https://paper-api.alpaca.markets"},
    }


def test_broker_connect_is_blocked_over_plain_http_without_the_escape_hatch(client, monkeypatch):
    monkeypatch.setattr(settings, "STOCKNOVA_ALLOW_INSECURE_BROKER", False)
    account_id = client.post("/portfolio/accounts", json={"name": "Guarded"}).json()["id"]

    response = client.post("/broker/connect", json=_connect_payload(account_id))

    assert response.status_code == 403
    assert "https" in response.json()["detail"].lower()


def test_broker_connect_allowed_with_x_forwarded_proto_https(client, monkeypatch):
    monkeypatch.setattr(settings, "STOCKNOVA_ALLOW_INSECURE_BROKER", False)
    account_id = client.post("/portfolio/accounts", json={"name": "ProxiedTLS"}).json()["id"]

    response = client.post(
        "/broker/connect", json=_connect_payload(account_id), headers={"X-Forwarded-Proto": "https"}
    )

    assert response.status_code == 200


def test_broker_connect_allowed_with_the_insecure_escape_hatch(client, monkeypatch):
    monkeypatch.setattr(settings, "STOCKNOVA_ALLOW_INSECURE_BROKER", True)
    account_id = client.post("/portfolio/accounts", json={"name": "LocalDev"}).json()["id"]

    response = client.post("/broker/connect", json=_connect_payload(account_id))

    assert response.status_code == 200
