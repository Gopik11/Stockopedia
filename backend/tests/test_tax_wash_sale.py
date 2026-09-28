import pytest

from app.db.models.lot import Lot
from app.db.models.lot_close import LotClose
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


def _close_for(db_session, account_id, symbol):
    instrument = crud.get_or_create_instrument(db_session, symbol)
    return db_session.query(LotClose).join(Lot).filter(Lot.account_id == account_id, Lot.instrument_id == instrument.id).one()


def test_gain_is_never_flagged_even_with_immediate_repurchase(client, db_session):
    account_id = client.post("/portfolio/accounts", json={"name": "Gain"}).json()["id"]
    _buy(client, account_id, "AAPL", 10, 100.0, "2026-01-01T00:00:00")
    _sell(client, account_id, "AAPL", 10, 150.0, "2026-01-10T00:00:00")  # gain
    _buy(client, account_id, "AAPL", 10, 140.0, "2026-01-15T00:00:00")  # repurchase within window

    close = _close_for(db_session, account_id, "AAPL")
    assert close.gain_loss > 0
    assert close.wash_candidate is False


def test_loss_with_same_symbol_repurchase_within_window_is_a_candidate(client, db_session):
    account_id = client.post("/portfolio/accounts", json={"name": "Loss"}).json()["id"]
    _buy(client, account_id, "AAPL", 10, 100.0, "2026-01-01T00:00:00")
    _sell(client, account_id, "AAPL", 10, 80.0, "2026-01-10T00:00:00")  # loss of 200
    _buy(client, account_id, "AAPL", 10, 85.0, "2026-01-20T00:00:00")  # day +10 repurchase

    close = _close_for(db_session, account_id, "AAPL")
    assert close.gain_loss == pytest.approx(-200.0)
    assert close.wash_candidate is True
    assert close.wash_matched_qty == pytest.approx(10.0)
    assert close.wash_disallowed_estimate == pytest.approx(200.0)
    assert close.ira_trap is False


def test_loss_outside_the_61_day_window_is_not_flagged(client, db_session):
    account_id = client.post("/portfolio/accounts", json={"name": "OutsideWindow"}).json()["id"]
    _buy(client, account_id, "AAPL", 10, 100.0, "2026-01-01T00:00:00")
    _sell(client, account_id, "AAPL", 10, 80.0, "2026-01-10T00:00:00")
    _buy(client, account_id, "AAPL", 10, 85.0, "2026-03-01T00:00:00")  # well past +30 days

    close = _close_for(db_session, account_id, "AAPL")
    assert close.wash_candidate is False


def test_different_symbol_is_never_flagged(client, db_session):
    """A KO loss followed by a PEP buy must never be flagged — no
    "substantially identical" engine, same instrument/symbol only."""
    account_id = client.post("/portfolio/accounts", json={"name": "DiffSymbol"}).json()["id"]
    _buy(client, account_id, "KO", 10, 60.0, "2026-01-01T00:00:00")
    _sell(client, account_id, "KO", 10, 50.0, "2026-01-10T00:00:00")  # loss
    _buy(client, account_id, "PEP", 10, 170.0, "2026-01-15T00:00:00")

    close = _close_for(db_session, account_id, "KO")
    assert close.wash_candidate is False


def test_partial_replacement_gives_a_proportional_estimate(client, db_session):
    account_id = client.post("/portfolio/accounts", json={"name": "Partial"}).json()["id"]
    _buy(client, account_id, "AAPL", 10, 100.0, "2026-01-01T00:00:00")
    _sell(client, account_id, "AAPL", 10, 80.0, "2026-01-10T00:00:00")  # loss of 200 on 10 shares
    _buy(client, account_id, "AAPL", 4, 85.0, "2026-01-15T00:00:00")  # only 4 of 10 replaced

    close = _close_for(db_session, account_id, "AAPL")
    assert close.wash_candidate is True
    assert close.wash_matched_qty == pytest.approx(4.0)
    assert close.wash_disallowed_estimate == pytest.approx(200.0 * 4 / 10)


def test_taxable_loss_with_ira_repurchase_sets_ira_trap(client, db_session):
    """A loss in a taxable account, replaced by a buy in the *same workspace's*
    IRA account, must set ira_trap — the loss may be permanently disallowed
    since IRA basis typically isn't increased (Pub 550 / Rev. Rul. 2008-5)."""
    taxable_id = client.post("/portfolio/accounts", json={"name": "Taxable"}).json()["id"]
    ira_id = client.post("/portfolio/accounts", json={"name": "IRA"}).json()["id"]
    client.put(f"/portfolio/accounts/{ira_id}", json={"registration_type": "ira_roth"})

    _buy(client, taxable_id, "AAPL", 10, 100.0, "2026-01-01T00:00:00")
    _sell(client, taxable_id, "AAPL", 10, 80.0, "2026-01-10T00:00:00")
    _buy(client, ira_id, "AAPL", 10, 85.0, "2026-01-15T00:00:00")

    close = _close_for(db_session, taxable_id, "AAPL")
    assert close.wash_candidate is True
    assert close.ira_trap is True
