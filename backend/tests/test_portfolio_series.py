from app.market_data.portfolio_series import build_portfolio_return_series
from app.portfolio import crud
from tests.conftest import PRICE_HISTORY_SYMBOLS


def _buy(client, account_id: int, symbol: str, quantity: float = 10, price: float = 100.0) -> None:
    response = client.post(
        "/portfolio/trades",
        json={
            "account_id": account_id,
            "symbol": symbol,
            "trade_type": "BUY",
            "quantity": quantity,
            "price": price,
            "fee": 0.0,
            "trade_date": "2026-01-01T00:00:00",
        },
    )
    assert response.status_code == 201


def test_empty_positions_returns_empty_series(db_session):
    series = build_portfolio_return_series(db_session, [])

    assert series.symbols == []
    assert series.prices_by_symbol == {}
    assert series.dates_by_symbol == {}
    assert series.returns_by_symbol == {}
    assert series.factor_returns == {}
    assert series.weights == {}
    assert series.skipped_symbols == []


def test_symbol_without_enough_history_is_skipped_not_dropped_silently(client, db_session, seeded_price_history):
    account_id = client.post("/portfolio/accounts", json={"name": "Partial"}).json()["id"]
    _buy(client, account_id, PRICE_HISTORY_SYMBOLS[0])
    # NFLX has no ingested PriceHistory at all in this fixture set.
    _buy(client, account_id, "NFLX")

    positions = crud.list_positions(db_session, account_id)
    series = build_portfolio_return_series(db_session, positions)

    assert series.symbols == [PRICE_HISTORY_SYMBOLS[0]]
    assert series.skipped_symbols == ["NFLX"]


def test_aligns_returns_across_symbols_and_builds_market_factor(client, db_session, seeded_price_history):
    account_id = client.post("/portfolio/accounts", json={"name": "Aligned"}).json()["id"]
    for symbol in PRICE_HISTORY_SYMBOLS:
        _buy(client, account_id, symbol)

    positions = crud.list_positions(db_session, account_id)
    series = build_portfolio_return_series(db_session, positions)

    assert set(series.symbols) == set(PRICE_HISTORY_SYMBOLS)
    lengths = {len(returns) for returns in series.returns_by_symbol.values()}
    assert len(lengths) == 1, "every symbol's return series must be aligned to the same length"
    assert "market" in series.factor_returns
    assert len(series.factor_returns["market"]) == lengths.pop()


def test_dates_by_symbol_are_real_and_aligned_with_prices(client, db_session, seeded_price_history):
    account_id = client.post("/portfolio/accounts", json={"name": "Dated"}).json()["id"]
    _buy(client, account_id, PRICE_HISTORY_SYMBOLS[0])

    positions = crud.list_positions(db_session, account_id)
    series = build_portfolio_return_series(db_session, positions)

    symbol = PRICE_HISTORY_SYMBOLS[0]
    dates = series.dates_by_symbol[symbol]
    assert len(dates) == len(series.prices_by_symbol[symbol])
    # ISO calendar dates, strictly increasing (real trading days, not fabricated).
    assert dates == sorted(dates)
    assert all(len(d) == 10 and d[4] == "-" and d[7] == "-" for d in dates)


def test_weights_reflect_real_position_cost_basis(client, db_session, seeded_price_history):
    account_id = client.post("/portfolio/accounts", json={"name": "Weighted"}).json()["id"]
    _buy(client, account_id, PRICE_HISTORY_SYMBOLS[0], quantity=10, price=100.0)
    _buy(client, account_id, PRICE_HISTORY_SYMBOLS[1], quantity=5, price=200.0)

    positions = crud.list_positions(db_session, account_id)
    series = build_portfolio_return_series(db_session, positions)

    assert series.weights[PRICE_HISTORY_SYMBOLS[0]] == 10 * 100.0
    assert series.weights[PRICE_HISTORY_SYMBOLS[1]] == 5 * 200.0
