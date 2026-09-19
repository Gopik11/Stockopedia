import pytest

from app.portfolio import crud


def _buy(client, account_id, symbol, quantity, price, trade_date):
    response = client.post(
        "/portfolio/trades",
        json={
            "account_id": account_id, "symbol": symbol, "trade_type": "BUY",
            "quantity": quantity, "price": price, "fee": 0.0, "trade_date": trade_date,
        },
    )
    assert response.status_code == 201


def _sell(client, account_id, symbol, quantity, price, trade_date):
    response = client.post(
        "/portfolio/trades",
        json={
            "account_id": account_id, "symbol": symbol, "trade_type": "SELL",
            "quantity": quantity, "price": price, "fee": 0.0, "trade_date": trade_date,
        },
    )
    assert response.status_code == 201


def test_avg_cost_is_weighted_average_of_buys(client, db_session):
    account_id = client.post("/portfolio/accounts", json={"name": "Weighted"}).json()["id"]
    _buy(client, account_id, "AAPL", 10, 100.0, "2026-01-01T00:00:00")
    _buy(client, account_id, "AAPL", 10, 200.0, "2026-01-02T00:00:00")

    instrument = crud.get_or_create_instrument(db_session, "AAPL")
    position = crud.get_position(db_session, account_id, instrument.id)
    assert position.quantity == 20
    assert position.avg_cost == pytest.approx(150.0)


def test_sell_reduces_quantity_without_changing_avg_cost(client, db_session):
    account_id = client.post("/portfolio/accounts", json={"name": "SellKeepsCost"}).json()["id"]
    _buy(client, account_id, "AAPL", 10, 100.0, "2026-01-01T00:00:00")
    _sell(client, account_id, "AAPL", 4, 500.0, "2026-01-05T00:00:00")

    instrument = crud.get_or_create_instrument(db_session, "AAPL")
    position = crud.get_position(db_session, account_id, instrument.id)
    assert position.quantity == 6
    assert position.avg_cost == pytest.approx(100.0)


def test_rebuy_after_full_sell_resets_avg_cost_to_new_price(client, db_session):
    account_id = client.post("/portfolio/accounts", json={"name": "Reset"}).json()["id"]
    _buy(client, account_id, "AAPL", 10, 100.0, "2026-01-01T00:00:00")
    _sell(client, account_id, "AAPL", 10, 500.0, "2026-01-05T00:00:00")
    _buy(client, account_id, "AAPL", 5, 300.0, "2026-01-10T00:00:00")

    instrument = crud.get_or_create_instrument(db_session, "AAPL")
    position = crud.get_position(db_session, account_id, instrument.id)
    assert position.quantity == 5
    assert position.avg_cost == pytest.approx(300.0)


def test_position_reflects_real_economic_order_not_insertion_order(client, db_session):
    """Entering trades out of chronological order must still produce the same
    result as entering them in order — the entire point of recomputing from
    the ledger (sorted by `trade_date`) instead of incrementally mutating a
    running total in insertion order. A BUY-SELL-BUY sequence is used because,
    unlike two same-direction buys, its avg_cost genuinely differs depending
    on which order the SELL is applied relative to the two BUYs."""
    account_id = client.post("/portfolio/accounts", json={"name": "BackdatedEntry"}).json()["id"]
    # Entered out of chronological order: the Jan-10 buy is recorded first,
    # then the Jan-01 buy, then the Jan-05 sell — insertion order is
    # BUY(300)/BUY(100)/SELL(5), but real economic order is
    # BUY(100)/SELL(5)/BUY(300).
    _buy(client, account_id, "AAPL", 10, 300.0, "2026-01-10T00:00:00")
    _buy(client, account_id, "AAPL", 10, 100.0, "2026-01-01T00:00:00")
    _sell(client, account_id, "AAPL", 5, 500.0, "2026-01-05T00:00:00")

    instrument = crud.get_or_create_instrument(db_session, "AAPL")
    position = crud.get_position(db_session, account_id, instrument.id)

    # Chronological replay: BUY 10@100 (qty=10, avg=100) -> SELL 5 (qty=5,
    # avg=100 unchanged) -> BUY 10@300 (qty=15, avg=(100*5+300*10)/15).
    assert position.quantity == 15
    assert position.avg_cost == pytest.approx((100.0 * 5 + 300.0 * 10) / 15)
    # If trades were replayed in insertion order instead, avg_cost would come
    # out to 200.0 (BUY 300 -> BUY 100 gives avg 200, then SELL leaves it
    # unchanged) — pinning the chronological value above also pins that this
    # is *not* that wrong answer.
    assert position.avg_cost != pytest.approx(200.0)
