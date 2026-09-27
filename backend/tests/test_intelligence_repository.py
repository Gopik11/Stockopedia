from datetime import date

from app.auth.jwt import decode_token
from app.intelligence.repository import SignalRepository
from tests.conftest import org_id_of


def _user_id_of(client):
    return decode_token(client.auth_token, expected_type="access")


def test_upsert_creates_and_then_updates(client, db_session):
    account_response = client.post("/portfolio/accounts", json={"name": "Repo Test"})
    account_id = account_response.json()["id"]
    user_id = _user_id_of(client)
    org_id = org_id_of(client)

    repository = SignalRepository(db_session)
    created = repository.upsert(
        portfolio_id=account_id, org_id=org_id, asset="AAPL", date=date(2026, 1, 1), user_id=user_id, regime="risk-on"
    )
    assert created.regime == "risk-on"

    updated = repository.upsert(
        portfolio_id=account_id, org_id=org_id, asset="AAPL", date=date(2026, 1, 1), user_id=user_id, regime="risk-off"
    )
    assert updated.id == created.id
    assert updated.regime == "risk-off"

    all_rows = repository.get_history(account_id, org_id)
    assert len(all_rows) == 1


def test_get_latest_returns_most_recent_date_only(client, db_session):
    account_response = client.post("/portfolio/accounts", json={"name": "Latest Test"})
    account_id = account_response.json()["id"]
    user_id = _user_id_of(client)
    org_id = org_id_of(client)

    repository = SignalRepository(db_session)
    repository.upsert(portfolio_id=account_id, org_id=org_id, asset="AAPL", date=date(2026, 1, 1), user_id=user_id, regime="risk-on")
    repository.upsert(
        portfolio_id=account_id, org_id=org_id, asset="AAPL", date=date(2026, 1, 2), user_id=user_id, regime="risk-off"
    )
    repository.upsert(
        portfolio_id=account_id, org_id=org_id, asset="MSFT", date=date(2026, 1, 2), user_id=user_id, regime="momentum"
    )

    latest = repository.get_latest(account_id, org_id)
    assert {s.date for s in latest} == {date(2026, 1, 2)}
    assert {s.asset for s in latest} == {"AAPL", "MSFT"}


def test_get_latest_with_no_signals_returns_empty(client, db_session):
    account_response = client.post("/portfolio/accounts", json={"name": "Empty Test"})
    account_id = account_response.json()["id"]
    org_id = org_id_of(client)

    repository = SignalRepository(db_session)
    assert repository.get_latest(account_id, org_id) == []


def test_get_history_respects_asset_filter_and_limit(client, db_session):
    account_response = client.post("/portfolio/accounts", json={"name": "History Test"})
    account_id = account_response.json()["id"]
    user_id = _user_id_of(client)
    org_id = org_id_of(client)

    repository = SignalRepository(db_session)
    for i in range(5):
        repository.upsert(
            portfolio_id=account_id, org_id=org_id, asset="AAPL", date=date(2026, 1, i + 1), user_id=user_id, regime="risk-on"
        )
    repository.upsert(
        portfolio_id=account_id, org_id=org_id, asset="MSFT", date=date(2026, 1, 1), user_id=user_id, regime="momentum"
    )

    aapl_history = repository.get_history(account_id, org_id, asset="AAPL", limit=3)
    assert len(aapl_history) == 3
    assert all(s.asset == "AAPL" for s in aapl_history)

    all_history = repository.get_history(account_id, org_id, limit=100)
    assert len(all_history) == 6
