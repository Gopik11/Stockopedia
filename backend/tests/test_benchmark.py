from datetime import date, timedelta

import numpy as np
import pytest

from app.core.exceptions import ValidationAppError
from app.db.models.position import Position
from app.db.models.price_history import PriceHistory
from app.performance import benchmark
from app.portfolio import crud

N_DAYS = 40


def _seed_prices(db_session, symbol: str, prices: list[float], dates: list[date]) -> None:
    instrument = crud.get_or_create_instrument(db_session, symbol)
    for price_date, price in zip(dates, prices):
        db_session.add(PriceHistory(instrument_id=instrument.id, price_date=price_date, close_price=float(price)))
    db_session.commit()


def _prices_from_returns(returns: list[float], start: float = 100.0) -> list[float]:
    prices = [start]
    for r in returns:
        prices.append(prices[-1] * (1 + r))
    return prices


def _get_account(client):
    return client.post("/portfolio/accounts", json={"name": "Benchmark Test"}).json()["id"]


def test_raises_when_no_held_symbol_has_enough_history(client, db_session):
    account_id = _get_account(client)
    instrument = crud.get_or_create_instrument(db_session, "AAA")
    org_id = crud.get_account(db_session, account_id).org_id
    db_session.add(Position(account_id=account_id, org_id=org_id, instrument_id=instrument.id, quantity=10, avg_cost=100))
    db_session.commit()

    with pytest.raises(ValidationAppError):
        benchmark.compute_benchmark_comparison(db_session, account_id, "SPY")


def test_computes_exact_beta_and_correlation_for_a_scaled_benchmark(client, db_session):
    account_id = _get_account(client)
    dates = [date.today() - timedelta(days=N_DAYS - i) for i in range(N_DAYS + 1)]

    rng = np.random.default_rng(7)
    base_returns = rng.normal(0.0005, 0.01, N_DAYS).tolist()
    benchmark_prices = _prices_from_returns(base_returns)
    portfolio_prices = _prices_from_returns([2 * r for r in base_returns])  # exactly 2x the benchmark's return

    _seed_prices(db_session, "AAA", portfolio_prices, dates)
    _seed_prices(db_session, "SPY", benchmark_prices, dates)

    instrument = crud.get_or_create_instrument(db_session, "AAA")
    org_id = crud.get_account(db_session, account_id).org_id
    db_session.add(Position(account_id=account_id, org_id=org_id, instrument_id=instrument.id, quantity=10, avg_cost=100))
    db_session.commit()

    result = benchmark.compute_benchmark_comparison(db_session, account_id, "spy")

    assert result["benchmark_symbol"] == "SPY"
    assert len(result["dates"]) == N_DAYS
    assert result["beta"] == pytest.approx(2.0, abs=1e-6)
    assert result["correlation"] == pytest.approx(1.0, abs=1e-6)
    assert result["total_portfolio_return"] == pytest.approx(portfolio_prices[-1] / portfolio_prices[0] - 1, abs=1e-9)
    assert result["total_benchmark_return"] == pytest.approx(benchmark_prices[-1] / benchmark_prices[0] - 1, abs=1e-9)
    assert result["excess_return"] == pytest.approx(
        result["total_portfolio_return"] - result["total_benchmark_return"], abs=1e-9
    )


def test_raises_when_benchmark_has_no_overlapping_history(client, db_session):
    account_id = _get_account(client)
    dates = [date.today() - timedelta(days=N_DAYS - i) for i in range(N_DAYS + 1)]
    rng = np.random.default_rng(3)
    portfolio_prices = _prices_from_returns(rng.normal(0.0005, 0.01, N_DAYS).tolist())
    _seed_prices(db_session, "AAA", portfolio_prices, dates)
    # SPY never ingested at all — get_price_series returns an empty series for it.

    instrument = crud.get_or_create_instrument(db_session, "AAA")
    org_id = crud.get_account(db_session, account_id).org_id
    db_session.add(Position(account_id=account_id, org_id=org_id, instrument_id=instrument.id, quantity=10, avg_cost=100))
    db_session.commit()

    with pytest.raises(ValidationAppError):
        benchmark.compute_benchmark_comparison(db_session, account_id, "SPY")


def test_router_returns_comparison_and_enforces_ownership(client, second_client, db_session):
    account_id = _get_account(client)
    dates = [date.today() - timedelta(days=N_DAYS - i) for i in range(N_DAYS + 1)]
    rng = np.random.default_rng(11)
    base_returns = rng.normal(0.0005, 0.01, N_DAYS).tolist()
    _seed_prices(db_session, "AAA", _prices_from_returns(base_returns), dates)
    _seed_prices(db_session, "SPY", _prices_from_returns([0.5 * r for r in base_returns]), dates)

    instrument = crud.get_or_create_instrument(db_session, "AAA")
    org_id = crud.get_account(db_session, account_id).org_id
    db_session.add(Position(account_id=account_id, org_id=org_id, instrument_id=instrument.id, quantity=10, avg_cost=100))
    db_session.commit()

    response = client.get(f"/performance/benchmark/{account_id}")
    assert response.status_code == 200
    body = response.json()
    # Portfolio return = base_returns, benchmark return = 0.5 * base_returns,
    # so portfolio = 2x benchmark => beta = 2.0 (beta scales with the portfolio's
    # multiple of the benchmark, not its inverse).
    assert body["beta"] == pytest.approx(2.0, abs=1e-6)

    assert second_client.get(f"/performance/benchmark/{account_id}").status_code == 404


def test_router_requires_auth(raw_client):
    assert raw_client.get("/performance/benchmark/1").status_code == 401
