from datetime import date, timedelta

import pytest

from app.db.models.price_history import PriceHistory
from app.portfolio import crud
from app.portfolio.holdings import build_portfolio_market_summary


def _seed_prices(db_session, symbol: str, closes: list[float]) -> None:
    instrument = crud.get_or_create_instrument(db_session, symbol)
    start = date.today() - timedelta(days=len(closes))
    for i, close in enumerate(closes):
        db_session.add(PriceHistory(instrument_id=instrument.id, price_date=start + timedelta(days=i), close_price=close))
    db_session.commit()


def _buy(client, account_id: int, symbol: str, quantity: float, price: float) -> None:
    response = client.post(
        "/portfolio/trades",
        json={
            "account_id": account_id, "symbol": symbol, "trade_type": "BUY",
            "quantity": quantity, "price": price, "fee": 0.0, "trade_date": "2026-01-01T00:00:00",
        },
    )
    assert response.status_code == 201


def test_empty_positions_produce_zeroed_summary(db_session):
    summary = build_portfolio_market_summary(db_session, [])
    assert summary.invested_value == 0
    assert summary.current_value == 0
    assert summary.unrealized_pnl == 0
    assert summary.day_pnl == 0
    assert summary.positions == []


def test_position_without_price_history_falls_back_to_invested_value(client, db_session):
    account_id = client.post("/portfolio/accounts", json={"name": "No Price Data"}).json()["id"]
    _buy(client, account_id, "ZZZZ", quantity=10, price=50.0)

    positions = crud.list_positions(db_session, account_id)
    summary = build_portfolio_market_summary(db_session, positions)

    assert len(summary.positions) == 1
    row = summary.positions[0]
    assert row.has_price_data is False
    assert row.invested_value == 500.0
    assert row.current_value == 500.0
    assert row.unrealized_pnl is None
    assert row.day_change_pct is None
    assert summary.invested_value == 500.0
    assert summary.current_value == 500.0
    assert summary.unrealized_pnl == 0


def test_position_with_real_price_history_computes_exact_pnl(client, db_session):
    account_id = client.post("/portfolio/accounts", json={"name": "Priced"}).json()["id"]
    _buy(client, account_id, "AAPL", quantity=10, price=100.0)
    # Two most recent closes: 90.0 (previous), 110.0 (latest) -> +10% day change.
    _seed_prices(db_session, "AAPL", [80.0, 90.0, 110.0])

    positions = crud.list_positions(db_session, account_id)
    summary = build_portfolio_market_summary(db_session, positions)

    row = summary.positions[0]
    assert row.has_price_data is True
    assert row.invested_value == 1000.0
    assert row.last_price == 110.0
    assert row.previous_close == 90.0
    assert row.current_value == 1100.0
    assert row.unrealized_pnl == 100.0
    assert row.unrealized_pnl_pct == pytest.approx(0.10)
    assert row.day_change_pct == pytest.approx((110.0 - 90.0) / 90.0)
    assert row.day_pnl == pytest.approx(10 * (110.0 - 90.0))

    assert summary.invested_value == 1000.0
    assert summary.current_value == 1100.0
    assert summary.unrealized_pnl == 100.0
    assert summary.unrealized_pnl_pct == pytest.approx(0.10)
    assert summary.day_pnl == pytest.approx(200.0)


def test_mixed_positions_with_and_without_price_history_aggregate_correctly(client, db_session):
    account_id = client.post("/portfolio/accounts", json={"name": "Mixed"}).json()["id"]
    _buy(client, account_id, "AAPL", quantity=10, price=100.0)
    _seed_prices(db_session, "AAPL", [100.0, 100.0])  # flat -> no day change, no gain
    _buy(client, account_id, "ZZZZ", quantity=5, price=20.0)  # no price history

    positions = crud.list_positions(db_session, account_id)
    summary = build_portfolio_market_summary(db_session, positions)

    assert summary.invested_value == 1000.0 + 100.0
    assert summary.current_value == 1000.0 + 100.0
    assert summary.day_pnl == 0.0


def test_router_positions_summary_endpoint(client, second_client):
    account_id = client.post("/portfolio/accounts", json={"name": "Router Test"}).json()["id"]

    empty_response = client.get("/portfolio/positions/summary", params={"account_id": account_id})
    assert empty_response.status_code == 200
    assert empty_response.json()["positions"] == []

    other_account_id = second_client.post("/portfolio/accounts", json={"name": "Other"}).json()["id"]
    forbidden = client.get("/portfolio/positions/summary", params={"account_id": other_account_id})
    assert forbidden.status_code == 404


def test_router_positions_summary_requires_auth(raw_client):
    response = raw_client.get("/portfolio/positions/summary")
    assert response.status_code == 401
