import uuid
from datetime import date

import pytest
from sqlalchemy import select

from app.db.models.signal import Signal
from app.db.models.signal_metrics import SignalMetrics
from app.db.models.signal_performance import SignalPerformance
from app.performance.evaluation_pipeline import EvaluationPipeline
from app.predictive.regime_detection import VALID_LABELS
from tests.conftest import org_id_of, user_id_of


def _create_signal(db_session, account_id, org_id, user_id, asset, signal_date, **fields) -> Signal:
    signal = Signal(
        id=uuid.uuid4(), portfolio_id=account_id, org_id=org_id, user_id=user_id, asset=asset, date=signal_date, **fields
    )
    db_session.add(signal)
    db_session.commit()
    db_session.refresh(signal)
    return signal


def _ingest_price_history(client, symbol: str, prices: dict[str, float]) -> None:
    rows = "\n".join(f"{symbol},{day},{price}" for day, price in prices.items())
    csv_content = "symbol,date,close\n" + rows + "\n"
    response = client.post("/market_data/price_history/ingest", files={"file": ("prices.csv", csv_content, "text/csv")})
    assert response.status_code == 200
    assert response.json()["failed"] == 0


PRICES = {
    "2026-01-01": 100.0,
    "2026-01-02": 102.0,
    "2026-01-03": 103.0,
    "2026-01-04": 104.0,
    "2026-01-05": 101.0,
    "2026-01-06": 105.0,
    "2026-01-07": 106.0,
    "2026-01-08": 110.0,
}


def test_evaluation_pipeline_computes_horizon_returns_and_hit_rate(client, db_session):
    account_id = client.post("/portfolio/accounts", json={"name": "Eval Test"}).json()["id"]
    user_id = user_id_of(client)
    org_id = org_id_of(client)
    _ingest_price_history(client, "AAPL", PRICES)
    _create_signal(
        db_session, account_id, org_id, user_id, "AAPL", date(2026, 1, 1),
        ml_prob_up=0.8, volatility_forecast=0.20,
        factor_drift={"market": {"current_beta": 1.0, "drift_score": 0.1}},
        correlation_spike_prob=0.3, trend_direction=0.05, regime="risk-on",
    )

    pipeline = EvaluationPipeline(db_session)
    results = pipeline.run(evaluation_date=date(2026, 1, 10), org_id=org_id)

    assert len(results) == 1
    performance = results[0]
    assert performance.horizon_return_1d == pytest.approx(0.02)
    assert performance.horizon_return_3d == pytest.approx(0.04)
    assert performance.horizon_return_7d == pytest.approx(0.10)
    assert performance.hit_rate == pytest.approx(1.0)  # predicted up, realized up
    assert performance.alpha_contribution == pytest.approx(0.0)  # sole signal in the run == its own benchmark
    assert performance.realized_vol is not None and performance.realized_vol > 0
    assert performance.realized_regime in VALID_LABELS
    assert performance.error == pytest.approx(abs(0.20 - performance.realized_vol))


def test_evaluation_pipeline_stores_rolling_metrics_for_touched_assets(client, db_session):
    account_id = client.post("/portfolio/accounts", json={"name": "Metrics Trigger Test"}).json()["id"]
    user_id = user_id_of(client)
    org_id = org_id_of(client)
    _ingest_price_history(client, "AAPL", PRICES)
    _create_signal(db_session, account_id, org_id, user_id, "AAPL", date(2026, 1, 1), ml_prob_up=0.8, volatility_forecast=0.2)

    pipeline = EvaluationPipeline(db_session)
    pipeline.run(evaluation_date=date(2026, 1, 10), org_id=org_id)

    stored = db_session.scalar(
        select(SignalMetrics).where(
            SignalMetrics.user_id == user_id, SignalMetrics.portfolio_id == account_id, SignalMetrics.asset == "AAPL"
        )
    )
    assert stored is not None
    assert stored.date == date(2026, 1, 10)
    assert "alpha_score" in stored.metrics_json


def test_evaluation_pipeline_skips_signals_without_price_history(client, db_session):
    account_id = client.post("/portfolio/accounts", json={"name": "No Price History Test"}).json()["id"]
    user_id = user_id_of(client)
    org_id = org_id_of(client)
    _create_signal(db_session, account_id, org_id, user_id, "ZZZZ", date(2026, 1, 1), ml_prob_up=0.8)

    pipeline = EvaluationPipeline(db_session)
    results = pipeline.run(evaluation_date=date(2026, 1, 10), org_id=org_id)

    assert results == []


def test_evaluation_pipeline_does_not_evaluate_signals_from_the_evaluation_date_itself(client, db_session):
    account_id = client.post("/portfolio/accounts", json={"name": "Same Day Test"}).json()["id"]
    user_id = user_id_of(client)
    org_id = org_id_of(client)
    _ingest_price_history(client, "AAPL", PRICES)
    _create_signal(db_session, account_id, org_id, user_id, "AAPL", date(2026, 1, 10), ml_prob_up=0.8)

    pipeline = EvaluationPipeline(db_session)
    results = pipeline.run(evaluation_date=date(2026, 1, 10), org_id=org_id)

    assert results == []


def test_evaluation_pipeline_does_not_re_evaluate_an_already_evaluated_signal(client, db_session):
    account_id = client.post("/portfolio/accounts", json={"name": "No Duplicate Test"}).json()["id"]
    user_id = user_id_of(client)
    org_id = org_id_of(client)
    _ingest_price_history(client, "AAPL", PRICES)
    _create_signal(db_session, account_id, org_id, user_id, "AAPL", date(2026, 1, 1), ml_prob_up=0.8, volatility_forecast=0.2)

    pipeline = EvaluationPipeline(db_session)
    first_run = pipeline.run(evaluation_date=date(2026, 1, 10), org_id=org_id)
    second_run = pipeline.run(evaluation_date=date(2026, 1, 10), org_id=org_id)

    assert len(first_run) == 1
    assert second_run == []
    all_rows = list(db_session.scalars(select(SignalPerformance)))
    assert len(all_rows) == 1


def test_evaluation_pipeline_scopes_to_requested_org(client, second_client, db_session):
    account_id = client.post("/portfolio/accounts", json={"name": "Scoping Test"}).json()["id"]
    user_id = user_id_of(client)
    org_id = org_id_of(client)
    second_org_id = org_id_of(second_client)
    _ingest_price_history(client, "AAPL", PRICES)
    _create_signal(db_session, account_id, org_id, user_id, "AAPL", date(2026, 1, 1), ml_prob_up=0.8, volatility_forecast=0.2)

    pipeline = EvaluationPipeline(db_session)
    results = pipeline.run(evaluation_date=date(2026, 1, 10), org_id=second_org_id)

    assert results == []
