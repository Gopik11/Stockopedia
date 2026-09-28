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


def test_fifo_closes_oldest_lot_first(client, db_session):
    """Two buys, one sell larger than the first lot: the sell must close the
    oldest lot completely before touching the newer one, at each lot's own
    cost — the entire point of FIFO as distinct from Position's weighted
    average."""
    account_id = client.post("/portfolio/accounts", json={"name": "FIFO"}).json()["id"]
    _buy(client, account_id, "AAPL", 10, 100.0, "2026-01-01T00:00:00")
    _buy(client, account_id, "AAPL", 10, 200.0, "2026-02-01T00:00:00")
    _sell(client, account_id, "AAPL", 15, 150.0, "2026-03-01T00:00:00")

    instrument = crud.get_or_create_instrument(db_session, "AAPL")
    lots = list(
        db_session.query(Lot)
        .filter(Lot.account_id == account_id, Lot.instrument_id == instrument.id)
        .order_by(Lot.acquired_at)
    )
    assert len(lots) == 2
    assert lots[0].qty_open == 0
    assert lots[0].status == "closed"
    assert lots[1].qty_open == 5
    assert lots[1].status == "open"

    closes = list(db_session.query(LotClose).filter(LotClose.lot_id.in_([lots[0].id, lots[1].id])).order_by(LotClose.id))
    assert len(closes) == 2
    assert closes[0].qty == 10
    assert closes[0].cost_basis == pytest.approx(10 * 100.0)
    assert closes[1].qty == 5
    assert closes[1].cost_basis == pytest.approx(5 * 200.0)


def test_short_term_vs_long_term_classification(client, db_session):
    account_id = client.post("/portfolio/accounts", json={"name": "Term"}).json()["id"]
    _buy(client, account_id, "MSFT", 10, 100.0, "2024-01-01T00:00:00")
    _sell(client, account_id, "MSFT", 10, 150.0, "2026-06-01T00:00:00")  # > 1 year later

    _buy(client, account_id, "GOOGL", 10, 100.0, "2026-01-01T00:00:00")
    _sell(client, account_id, "GOOGL", 10, 150.0, "2026-03-01T00:00:00")  # < 1 year later

    instrument_msft = crud.get_or_create_instrument(db_session, "MSFT")
    instrument_googl = crud.get_or_create_instrument(db_session, "GOOGL")
    msft_close = db_session.query(LotClose).join(Lot).filter(Lot.instrument_id == instrument_msft.id).one()
    googl_close = db_session.query(LotClose).join(Lot).filter(Lot.instrument_id == instrument_googl.id).one()

    assert msft_close.term == "LT"
    assert googl_close.term == "ST"


def test_rebuild_replaces_prior_lots_not_appends(client, db_session):
    """Recording a second trade for the same (account, instrument) pair must
    rebuild that pair's lots from scratch, not accumulate duplicates —
    verifies rebuild_lots_for_account_instrument's delete-then-replay step."""
    account_id = client.post("/portfolio/accounts", json={"name": "Rebuild"}).json()["id"]
    _buy(client, account_id, "AAPL", 10, 100.0, "2026-01-01T00:00:00")
    _buy(client, account_id, "AAPL", 5, 100.0, "2026-01-02T00:00:00")

    instrument = crud.get_or_create_instrument(db_session, "AAPL")
    lots = list(db_session.query(Lot).filter(Lot.account_id == account_id, Lot.instrument_id == instrument.id))
    assert len(lots) == 2
