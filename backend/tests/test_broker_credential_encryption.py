from sqlalchemy import select

from app.broker.encryption import decrypt_value, encrypt_value
from app.db.models.broker_credential import BrokerCredential


class DummyResponse:
    def __init__(self, status_code: int, payload) -> None:
        self.status_code = status_code
        self._payload = payload
        self.headers: dict[str, str] = {}

    def json(self):
        return self._payload

    def raise_for_status(self):
        return None


class DummyClient:
    def __init__(self, response):
        self.response = response

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def get(self, url, headers, params=None):
        return self.response


def test_encrypt_decrypt_round_trip():
    plaintext = "super-secret-api-key"
    ciphertext = encrypt_value(plaintext)
    assert ciphertext != plaintext
    assert decrypt_value(ciphertext) == plaintext


def test_encrypting_the_same_value_twice_produces_different_ciphertext():
    first = encrypt_value("same-secret")
    second = encrypt_value("same-secret")
    assert first != second
    assert decrypt_value(first) == decrypt_value(second) == "same-secret"


def test_connect_stores_credentials_encrypted_not_plaintext(client, db_session):
    account_id = client.post("/portfolio/accounts", json={"name": "Broker Test"}).json()["id"]
    response = client.post(
        "/broker/connect",
        json={"account_id": account_id, "credentials": {"api_key": "plaintext-key-123", "api_secret": "plaintext-secret-456"}},
    )
    assert response.status_code == 200
    record = db_session.scalar(select(BrokerCredential).where(BrokerCredential.account_id == account_id))
    assert record is not None
    assert record.api_key_encrypted != "plaintext-key-123"
    assert record.api_secret_encrypted != "plaintext-secret-456"
    assert decrypt_value(record.api_key_encrypted) == "plaintext-key-123"
    assert decrypt_value(record.api_secret_encrypted) == "plaintext-secret-456"


def test_connect_twice_updates_rather_than_duplicates(client, db_session):
    account_id = client.post("/portfolio/accounts", json={"name": "Broker Update Test"}).json()["id"]
    client.post("/broker/connect", json={"account_id": account_id, "credentials": {"api_key": "key-v1", "api_secret": "secret-v1"}})
    client.post("/broker/connect", json={"account_id": account_id, "credentials": {"api_key": "key-v2", "api_secret": "secret-v2"}})
    records = list(db_session.scalars(select(BrokerCredential).where(BrokerCredential.account_id == account_id)))
    assert len(records) == 1
    assert decrypt_value(records[0].api_key_encrypted) == "key-v2"


def test_sync_positions_uses_stored_encrypted_credentials(client, monkeypatch):
    account_id = client.post("/portfolio/accounts", json={"name": "Sync Test"}).json()["id"]
    client.post("/broker/connect", json={"account_id": account_id, "credentials": {"api_key": "stored-key", "api_secret": "stored-secret"}})
    captured_headers = {}
    response_data = [{"symbol": "AAPL", "qty": "5", "avg_entry_price": "150.0"}]

    class CapturingClient(DummyClient):
        def get(self, url, headers, params=None):
            captured_headers.update(headers)
            return DummyResponse(200, response_data)

    monkeypatch.setattr("app.broker.client.httpx.Client", lambda timeout, follow_redirects: CapturingClient(None))
    response = client.post("/broker/sync_positions", json={"account_id": account_id})
    assert response.status_code == 200
    assert response.json()["synced"] == [{"symbol": "AAPL", "quantity": 5.0, "avg_cost": 150.0}]
    assert captured_headers["APCA-API-KEY-ID"] == "stored-key"
    assert captured_headers["APCA-API-SECRET-KEY"] == "stored-secret"
