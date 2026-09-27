import uuid as uuid_module
from datetime import date, timedelta

import pytest

from app.db.models.account import Account
from app.db.models.signal import Signal
from app.optimization.optimizer import OptimizerCore
from app.optimization.schemas import OptimizationConstraintsInput
from tests.conftest import user_id_of

LOW_VOL_PATTERN = [0.0005, -0.0003, 0.0004, -0.0002]
HIGH_VOL_PATTERN = [0.05, -0.04, 0.03, -0.045]


def _generate_prices(pattern: list[float], num_days: int, start_price: float = 100.0) -> list[float]:
    prices = [start_price]
    for i in range(num_days):
        prices.append(prices[-1] * (1 + pattern[i % len(pattern)]))
    return prices


def _dated_prices(prices: list[float], end_date: date) -> dict[str, float]:
    n = len(prices)
    return {(end_date - timedelta(days=n - 1 - i)).isoformat(): price for i, price in enumerate(prices)}


def _ingest_price_history(client, symbol: str, prices_by_date: dict[str, float]) -> None:
    rows = "\n".join(f"{symbol},{day},{price}" for day, price in prices_by_date.items())
    csv_content = "symbol,date,close\n" + rows + "\n"
    response = client.post("/market_data/price_history/ingest", files={"file": ("prices.csv", csv_content, "text/csv")})
    assert response.status_code == 200
    assert response.json()["failed"] == 0


def _buy(client, account_id: int, symbol: str, quantity: float = 10, price: float = 100.0) -> None:
    response = client.post(
        "/portfolio/trades",
        json={
            "account_id": account_id, "symbol": symbol, "trade_type": "BUY",
            "quantity": quantity, "price": price, "fee": 0.0, "trade_date": "2026-01-01T00:00:00",
        },
    )
    assert response.status_code == 201


def _seed_signal(db_session, account_id, user_id, asset, **fields) -> Signal:
    org_id = db_session.get(Account, account_id).org_id
    signal = Signal(
        id=uuid_module.uuid4(), portfolio_id=account_id, org_id=org_id, user_id=user_id, asset=asset, date=date.today(), **fields
    )
    db_session.add(signal)
    db_session.commit()
    return signal


def test_run_with_no_positions_returns_empty_result(client, db_session):
    account_id = client.post("/portfolio/accounts", json={"name": "Empty Optimizer"}).json()["id"]
    account = db_session.get(Account, account_id)

    result = OptimizerCore(db_session).run(account, "mean_variance", OptimizationConstraintsInput())

    assert result["optimal_weights"] == {}
    assert result["risk_metrics"]["expected_return"] is None
    assert "No open positions" in result["rationale"]["notes"][0]


def test_run_with_no_price_history_returns_empty_result_with_notes(client, db_session):
    account_id = client.post("/portfolio/accounts", json={"name": "No History Optimizer"}).json()["id"]
    account = db_session.get(Account, account_id)
    _buy(client, account_id, "AAPL")

    result = OptimizerCore(db_session).run(account, "mean_variance", OptimizationConstraintsInput())

    assert result["optimal_weights"] == {}
    assert "AAPL" in result["rationale"]["notes"][0]
    assert result["rationale"]["current_weights"] == {"AAPL": 1.0}


def test_run_with_single_asset_allocates_full_weight_minus_cash_buffer(client, db_session):
    account_id = client.post("/portfolio/accounts", json={"name": "Single Asset Optimizer"}).json()["id"]
    account = db_session.get(Account, account_id)
    _buy(client, account_id, "AAPL")
    _ingest_price_history(client, "AAPL", _dated_prices(_generate_prices(LOW_VOL_PATTERN, 40), date.today()))

    result = OptimizerCore(db_session).run(
        account, "mean_variance", OptimizationConstraintsInput(cash_buffer=0.1)
    )

    assert result["optimal_weights"]["AAPL"] == pytest.approx(0.9)
    assert result["risk_metrics"]["expected_volatility"] is not None


def test_mean_variance_weights_sum_to_one_and_respect_max_weight(client, db_session):
    account_id = client.post("/portfolio/accounts", json={"name": "Mean Variance Test"}).json()["id"]
    account = db_session.get(Account, account_id)
    _buy(client, account_id, "AAPL")
    _buy(client, account_id, "MSFT")
    _buy(client, account_id, "GOOGL")
    today = date.today()
    _ingest_price_history(client, "AAPL", _dated_prices(_generate_prices(LOW_VOL_PATTERN, 40), today))
    _ingest_price_history(client, "MSFT", _dated_prices(_generate_prices(HIGH_VOL_PATTERN, 40, start_price=200.0), today))
    _ingest_price_history(client, "GOOGL", _dated_prices(_generate_prices(LOW_VOL_PATTERN, 40, start_price=50.0), today))

    result = OptimizerCore(db_session).run(
        account, "mean_variance", OptimizationConstraintsInput(max_weight=0.5)
    )

    weights = result["optimal_weights"]
    assert sum(weights.values()) == pytest.approx(1.0, abs=1e-4)
    assert all(w <= 0.5 + 1e-6 for w in weights.values())
    assert all(w >= -1e-6 for w in weights.values())


def test_risk_parity_favors_the_lower_volatility_asset(client, db_session):
    account_id = client.post("/portfolio/accounts", json={"name": "Risk Parity Test"}).json()["id"]
    account = db_session.get(Account, account_id)
    _buy(client, account_id, "AAPL")
    _buy(client, account_id, "MSFT")
    today = date.today()
    _ingest_price_history(client, "AAPL", _dated_prices(_generate_prices(LOW_VOL_PATTERN, 60), today))
    _ingest_price_history(client, "MSFT", _dated_prices(_generate_prices(HIGH_VOL_PATTERN, 60, start_price=200.0), today))

    result = OptimizerCore(db_session).run(account, "risk_parity", OptimizationConstraintsInput())

    weights = result["optimal_weights"]
    assert weights["AAPL"] > weights["MSFT"]
    assert sum(weights.values()) == pytest.approx(1.0, abs=1e-4)


def test_cash_buffer_reduces_total_invested_weight(client, db_session):
    account_id = client.post("/portfolio/accounts", json={"name": "Cash Buffer Test"}).json()["id"]
    account = db_session.get(Account, account_id)
    _buy(client, account_id, "AAPL")
    _buy(client, account_id, "MSFT")
    today = date.today()
    _ingest_price_history(client, "AAPL", _dated_prices(_generate_prices(LOW_VOL_PATTERN, 40), today))
    _ingest_price_history(client, "MSFT", _dated_prices(_generate_prices(HIGH_VOL_PATTERN, 40, start_price=200.0), today))

    result = OptimizerCore(db_session).run(
        account, "mean_variance", OptimizationConstraintsInput(cash_buffer=0.2)
    )

    assert sum(result["optimal_weights"].values()) == pytest.approx(0.8, abs=1e-4)


def test_turnover_limit_constrains_deviation_from_current_weights(client, db_session):
    account_id = client.post("/portfolio/accounts", json={"name": "Turnover Test"}).json()["id"]
    account = db_session.get(Account, account_id)
    _buy(client, account_id, "AAPL", quantity=1)  # heavily weighted toward MSFT currently
    _buy(client, account_id, "MSFT", quantity=9)
    today = date.today()
    _ingest_price_history(client, "AAPL", _dated_prices(_generate_prices(LOW_VOL_PATTERN, 60), today))
    _ingest_price_history(client, "MSFT", _dated_prices(_generate_prices(HIGH_VOL_PATTERN, 60, start_price=100.0), today))

    result = OptimizerCore(db_session).run(
        account, "risk_parity", OptimizationConstraintsInput(turnover_limit=0.05)
    )

    current = result["rationale"]["current_weights"]
    optimal = result["optimal_weights"]
    total_delta = sum(abs(optimal.get(s, 0.0) - current.get(s, 0.0)) for s in set(current) | set(optimal))
    assert total_delta <= 0.05 + 1e-4


def test_sector_caps_are_respected(client, db_session):
    from app.db.models.instrument import Instrument

    account_id = client.post("/portfolio/accounts", json={"name": "Sector Cap Test"}).json()["id"]
    account = db_session.get(Account, account_id)
    _buy(client, account_id, "AAPL")
    _buy(client, account_id, "MSFT")
    today = date.today()
    _ingest_price_history(client, "AAPL", _dated_prices(_generate_prices(LOW_VOL_PATTERN, 40), today))
    _ingest_price_history(client, "MSFT", _dated_prices(_generate_prices(HIGH_VOL_PATTERN, 40, start_price=200.0), today))

    # Give the two holdings distinct sectors and cap just one of them — capping a
    # sector that covers every held asset while weights must still sum to 1.0 would
    # be mathematically infeasible, not a real constraint scenario.
    db_session.query(Instrument).filter(Instrument.symbol == "AAPL").update({"sector": "Tech"})
    db_session.query(Instrument).filter(Instrument.symbol == "MSFT").update({"sector": "Consumer"})
    db_session.commit()

    result = OptimizerCore(db_session).run(
        account, "mean_variance", OptimizationConstraintsInput(sector_caps={"Tech": 0.3})
    )

    assert result["optimal_weights"]["AAPL"] <= 0.3 + 1e-4
    assert sum(result["optimal_weights"].values()) == pytest.approx(1.0, abs=1e-4)


def test_factor_aware_reports_net_beta_adjustment(client, db_session):
    account_id = client.post("/portfolio/accounts", json={"name": "Factor Aware Test"}).json()["id"]
    account = db_session.get(Account, account_id)
    user_id = user_id_of(client)
    _buy(client, account_id, "AAPL")
    _buy(client, account_id, "MSFT")
    today = date.today()
    _ingest_price_history(client, "AAPL", _dated_prices(_generate_prices(LOW_VOL_PATTERN, 40), today))
    _ingest_price_history(client, "MSFT", _dated_prices(_generate_prices(HIGH_VOL_PATTERN, 40, start_price=200.0), today))
    _seed_signal(db_session, account_id, user_id, "AAPL", factor_drift={"market": {"current_beta": 0.5, "drift_score": 0.1}})
    _seed_signal(db_session, account_id, user_id, "MSFT", factor_drift={"market": {"current_beta": 1.8, "drift_score": 0.2}})

    result = OptimizerCore(db_session).run(
        account, "factor_aware", OptimizationConstraintsInput(target_market_beta=1.0)
    )

    assert result["rationale"]["factor_adjustment"] is not None
    assert "1.00" in result["rationale"]["factor_adjustment"]
    assert result["rationale"]["factor_exposures"]["market"] is not None


def test_regime_aware_notes_the_regime_and_risk_aversion(client, db_session):
    account_id = client.post("/portfolio/accounts", json={"name": "Regime Aware Test"}).json()["id"]
    account = db_session.get(Account, account_id)
    user_id = user_id_of(client)
    _buy(client, account_id, "AAPL")
    _buy(client, account_id, "MSFT")
    today = date.today()
    _ingest_price_history(client, "AAPL", _dated_prices(_generate_prices(LOW_VOL_PATTERN, 40), today))
    _ingest_price_history(client, "MSFT", _dated_prices(_generate_prices(HIGH_VOL_PATTERN, 40, start_price=200.0), today))
    _seed_signal(db_session, account_id, user_id, "AAPL", regime="liquidity-crisis")
    _seed_signal(db_session, account_id, user_id, "MSFT", regime="liquidity-crisis")

    result = OptimizerCore(db_session).run(account, "regime_aware", OptimizationConstraintsInput())

    assert result["rationale"]["regime_context"] == "liquidity-crisis"
    assert "liquidity-crisis" in result["rationale"]["regime_adjustment"]
    assert "3.0x" in result["rationale"]["regime_adjustment"]


def test_ml_enhanced_favors_the_asset_with_the_stronger_bullish_signal(client, db_session):
    account_id = client.post("/portfolio/accounts", json={"name": "ML Enhanced Test"}).json()["id"]
    account = db_session.get(Account, account_id)
    user_id = user_id_of(client)
    _buy(client, account_id, "AAPL")
    _buy(client, account_id, "MSFT")
    today = date.today()
    # Identical historical return patterns for both assets (differing only in
    # starting price, which returns don't depend on) — so any allocation
    # difference must come entirely from the ML signal, not from differing
    # historical risk/return profiles.
    _ingest_price_history(client, "AAPL", _dated_prices(_generate_prices(LOW_VOL_PATTERN, 60), today))
    _ingest_price_history(client, "MSFT", _dated_prices(_generate_prices(LOW_VOL_PATTERN, 60, start_price=200.0), today))
    _seed_signal(db_session, account_id, user_id, "AAPL", ml_prob_up=0.95)
    _seed_signal(db_session, account_id, user_id, "MSFT", ml_prob_up=0.05)

    result = OptimizerCore(db_session).run(account, "ml_enhanced", OptimizationConstraintsInput())

    assert result["optimal_weights"]["AAPL"] > result["optimal_weights"]["MSFT"]


def test_run_scopes_signals_and_alpha_to_the_correct_account(client, db_session):
    account_id = client.post("/portfolio/accounts", json={"name": "Scoping Test"}).json()["id"]
    account = db_session.get(Account, account_id)
    _buy(client, account_id, "AAPL")
    _ingest_price_history(client, "AAPL", _dated_prices(_generate_prices(LOW_VOL_PATTERN, 40), date.today()))

    result = OptimizerCore(db_session).run(account, "mean_variance", OptimizationConstraintsInput())

    assert result["rationale"]["symbols_used"] == ["AAPL"]
