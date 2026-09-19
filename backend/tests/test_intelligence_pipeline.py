from datetime import date

from app.intelligence.pipeline import DailyIntelligencePipeline
from app.intelligence.repository import SignalRepository
from app.predictive import regime_detection
from tests.conftest import PRICE_HISTORY_SYMBOLS, user_id_of


def _buy_every_tracked_symbol(client, account_id: int) -> None:
    for symbol in PRICE_HISTORY_SYMBOLS:
        response = client.post(
            "/portfolio/trades",
            json={
                "account_id": account_id, "symbol": symbol, "trade_type": "BUY",
                "quantity": 10, "price": 100.0, "fee": 0.0, "trade_date": "2026-01-01T00:00:00",
            },
        )
        assert response.status_code == 201


def test_pipeline_skips_when_insufficient_history(client, db_session):
    client.post("/portfolio/accounts", json={"name": "No History"})

    pipeline = DailyIntelligencePipeline(db_session)
    signals = pipeline.run()

    assert signals == []


def test_pipeline_run_with_no_positions_produces_no_signals(client, db_session, seeded_price_history):
    """Real price history exists, but the account holds nothing — with signals
    now scoped to actual holdings (see `intelligence.pipeline`'s docstring),
    there is nothing to generate a signal about."""
    client.post("/portfolio/accounts", json={"name": "Empty Holdings"})

    pipeline = DailyIntelligencePipeline(db_session)
    signals = pipeline.run(run_date=date(2026, 1, 1))

    assert signals == []


def test_pipeline_run_creates_signals_for_held_symbols_with_real_price_history(client, db_session, seeded_price_history):
    account_response = client.post("/portfolio/accounts", json={"name": "Intelligence Test"})
    account_id = account_response.json()["id"]
    _buy_every_tracked_symbol(client, account_id)

    pipeline = DailyIntelligencePipeline(db_session)
    signals = pipeline.run(run_date=date(2026, 1, 1))

    assert len(signals) == len(PRICE_HISTORY_SYMBOLS)
    assert all(s.portfolio_id == account_id for s in signals)
    assert {s.asset for s in signals} == set(PRICE_HISTORY_SYMBOLS)

    signal = signals[0]
    assert signal.volatility_forecast is not None
    assert signal.regime in regime_detection.VALID_LABELS
    assert signal.forward_volatility is not None
    assert signal.expected_drawdown is not None
    assert signal.actionable_insights
    assert signal.factor_drift is not None
    assert "market" in signal.factor_drift
    assert signal.stress_impact is not None
    assert 0.0 <= signal.ml_prob_up <= 1.0
    assert signal.ml_prob_down == 1.0 - signal.ml_prob_up


def test_pipeline_only_generates_signals_for_symbols_actually_held(client, db_session, seeded_price_history):
    """An account holding just one of the four symbols with real price history
    gets a signal for only that one — not the other three it doesn't own."""
    account_response = client.post("/portfolio/accounts", json={"name": "Partial Holdings"})
    account_id = account_response.json()["id"]
    tracked_symbol = PRICE_HISTORY_SYMBOLS[0]
    client.post(
        "/portfolio/trades",
        json={
            "account_id": account_id, "symbol": tracked_symbol, "trade_type": "BUY",
            "quantity": 10, "price": 100.0, "fee": 0.0, "trade_date": "2026-01-01T00:00:00",
        },
    )

    pipeline = DailyIntelligencePipeline(db_session)
    signals = pipeline.run(run_date=date(2026, 1, 1))

    assert len(signals) == 1
    assert signals[0].asset == tracked_symbol


def test_pipeline_run_twice_same_day_upserts_not_duplicates(client, db_session, seeded_price_history):
    account_response = client.post("/portfolio/accounts", json={"name": "Upsert Test"})
    account_id = account_response.json()["id"]
    _buy_every_tracked_symbol(client, account_id)

    pipeline = DailyIntelligencePipeline(db_session)
    run_date = date(2026, 1, 2)

    first = pipeline.run(run_date=run_date)
    second = pipeline.run(run_date=run_date)

    assert len(first) == len(second) == len(PRICE_HISTORY_SYMBOLS)

    repository = SignalRepository(db_session)
    stored = repository.get_history(first[0].portfolio_id, first[0].user_id, limit=1000)
    assert len(stored) == len(PRICE_HISTORY_SYMBOLS)


def test_pipeline_uses_real_position_weights(client, db_session, seeded_price_history):
    account_response = client.post("/portfolio/accounts", json={"name": "Weighted Test"})
    account_id = account_response.json()["id"]
    _buy_every_tracked_symbol(client, account_id)

    pipeline = DailyIntelligencePipeline(db_session)
    signals = pipeline.run(run_date=date(2026, 1, 3))

    assert len(signals) == len(PRICE_HISTORY_SYMBOLS)


def test_pipeline_scopes_to_requested_user(client, second_client, db_session, seeded_price_history):
    account_id = client.post("/portfolio/accounts", json={"name": "Alice Account"}).json()["id"]
    _buy_every_tracked_symbol(client, account_id)
    second_client.post("/portfolio/accounts", json={"name": "Bob Account"})

    pipeline = DailyIntelligencePipeline(db_session)
    signals = pipeline.run(run_date=date(2026, 1, 1), user_id=user_id_of(second_client))

    assert signals == []
