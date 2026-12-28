from datetime import datetime, timezone


def test_account_with_trade_history_cannot_be_deleted(client):
    account_response = client.post("/portfolio/accounts", json={"name": "History Book"})
    assert account_response.status_code == 201
    account_id = account_response.json()["id"]

    trade_response = client.post(
        "/portfolio/trades",
        json={
            "account_id": account_id,
            "symbol": "AAPL",
            "trade_type": "BUY",
            "quantity": 2,
            "price": 100,
            "fee": 1,
            "trade_date": datetime(2026, 1, 2, tzinfo=timezone.utc).isoformat(),
        },
    )
    assert trade_response.status_code == 201

    deleted = client.delete(f"/portfolio/accounts/{account_id}")

    assert deleted.status_code == 409
    assert client.get(f"/portfolio/accounts/{account_id}").status_code == 200
    trades = client.get(f"/portfolio/trades?account_id={account_id}")
    assert trades.status_code == 200
    assert len(trades.json()) == 1


def test_empty_account_can_be_deleted(client):
    account_response = client.post("/portfolio/accounts", json={"name": "Empty Book"})
    assert account_response.status_code == 201
    account_id = account_response.json()["id"]

    deleted = client.delete(f"/portfolio/accounts/{account_id}")

    assert deleted.status_code == 204
    assert client.get(f"/portfolio/accounts/{account_id}").status_code == 404
