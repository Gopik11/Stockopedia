from datetime import date

import pytest

from app.db.models.signal_metrics import SignalMetrics
from app.performance import metrics
from tests.conftest import org_id_of, seed_performance_row, user_id_of


def test_compute_rolling_metrics_with_no_data_returns_all_none(client, db_session):
    account_id = client.post("/portfolio/accounts", json={"name": "Empty Metrics"}).json()["id"]
    user_id = user_id_of(client)

    result = metrics.compute_rolling_metrics(db_session, user_id, account_id, "AAPL")

    assert result["sample_size"] == 0
    assert result["hit_rate_1d"] is None
    assert result["alpha_score"] is None


def test_hit_rate_1d_counts_ml_directional_matches(client, db_session):
    account_id = client.post("/portfolio/accounts", json={"name": "Hit Rate Test"}).json()["id"]
    user_id = user_id_of(client)

    seed_performance_row(db_session, account_id, user_id, "AAPL", 0, ml_prob_up=0.9, horizon_return_1d=0.01)
    seed_performance_row(db_session, account_id, user_id, "AAPL", 1, ml_prob_up=0.9, horizon_return_1d=-0.01)
    seed_performance_row(db_session, account_id, user_id, "AAPL", 2, ml_prob_up=0.9, horizon_return_1d=0.02)

    result = metrics.compute_rolling_metrics(db_session, user_id, account_id, "AAPL")

    assert result["hit_rate_1d"] == pytest.approx(2 / 3)


def test_directional_accuracy_uses_trend_direction_independent_of_ml(client, db_session):
    account_id = client.post("/portfolio/accounts", json={"name": "Trend Test"}).json()["id"]
    user_id = user_id_of(client)

    seed_performance_row(db_session, account_id, user_id, "AAPL", 0, trend_direction=0.1, horizon_return_1d=0.02)
    seed_performance_row(db_session, account_id, user_id, "AAPL", 1, trend_direction=-0.1, horizon_return_1d=0.03)

    result = metrics.compute_rolling_metrics(db_session, user_id, account_id, "AAPL")

    assert result["directional_accuracy"] == pytest.approx(0.5)
    assert result["hit_rate_1d"] is None  # no ml_prob_up on either row — genuinely independent metrics


def test_mae_and_rmse_from_error_column(client, db_session):
    account_id = client.post("/portfolio/accounts", json={"name": "Error Test"}).json()["id"]
    user_id = user_id_of(client)

    for i, error in enumerate([0.1, 0.2, 0.3]):
        seed_performance_row(db_session, account_id, user_id, "AAPL", i, error=error)

    result = metrics.compute_rolling_metrics(db_session, user_id, account_id, "AAPL")

    assert result["mae"] == pytest.approx(0.2)
    assert result["rmse"] == pytest.approx((0.14 / 3) ** 0.5)


def test_volatility_forecast_error_is_relative_to_realized_vol(client, db_session):
    account_id = client.post("/portfolio/accounts", json={"name": "Vol Error Test"}).json()["id"]
    user_id = user_id_of(client)

    seed_performance_row(db_session, account_id, user_id, "AAPL", 0, error=0.02, realized_vol=0.20)
    seed_performance_row(db_session, account_id, user_id, "AAPL", 1, error=0.04, realized_vol=0.20)

    result = metrics.compute_rolling_metrics(db_session, user_id, account_id, "AAPL")

    assert result["volatility_forecast_error"] == pytest.approx(0.15)


def test_regime_prediction_accuracy_compares_predicted_vs_realized_regime(client, db_session):
    account_id = client.post("/portfolio/accounts", json={"name": "Regime Test"}).json()["id"]
    user_id = user_id_of(client)

    seed_performance_row(db_session, account_id, user_id, "AAPL", 0, regime="risk-on", realized_regime="risk-on")
    seed_performance_row(db_session, account_id, user_id, "AAPL", 1, regime="risk-on", realized_regime="risk-off")
    seed_performance_row(db_session, account_id, user_id, "AAPL", 2, regime="momentum", realized_regime="momentum")

    result = metrics.compute_rolling_metrics(db_session, user_id, account_id, "AAPL")

    assert result["regime_prediction_accuracy"] == pytest.approx(2 / 3)


def test_factor_drift_error_compares_predicted_drift_to_realized_move_magnitude(client, db_session):
    account_id = client.post("/portfolio/accounts", json={"name": "Drift Test"}).json()["id"]
    user_id = user_id_of(client)

    seed_performance_row(
        db_session,
        account_id,
        user_id,
        "AAPL",
        0,
        factor_drift={"market": {"current_beta": 1.0, "drift_score": 0.05}},
        horizon_return_1d=0.01,
    )
    seed_performance_row(db_session, account_id, user_id, "AAPL", 1, factor_drift=None, horizon_return_1d=-0.03)

    result = metrics.compute_rolling_metrics(db_session, user_id, account_id, "AAPL")

    assert result["factor_drift_error"] == pytest.approx((0.04 + 0.03) / 2)


def test_correlation_spike_accuracy_compares_predicted_spike_to_outsized_move(client, db_session):
    account_id = client.post("/portfolio/accounts", json={"name": "Spike Test"}).json()["id"]
    user_id = user_id_of(client)

    # Predicted spike (>0.5), but the realized move is small relative to realized_vol -> mismatch.
    seed_performance_row(
        db_session, account_id, user_id, "AAPL", 0, correlation_spike_prob=0.9, realized_vol=0.30, horizon_return_1d=0.005
    )
    # Predicted spike, and the realized move genuinely dwarfs realized_vol -> match.
    seed_performance_row(
        db_session, account_id, user_id, "AAPL", 1, correlation_spike_prob=0.9, realized_vol=0.05, horizon_return_1d=0.05
    )

    result = metrics.compute_rolling_metrics(db_session, user_id, account_id, "AAPL")

    assert result["correlation_spike_accuracy"] == pytest.approx(0.5)


def test_ml_precision_and_recall(client, db_session):
    account_id = client.post("/portfolio/accounts", json={"name": "Precision Test"}).json()["id"]
    user_id = user_id_of(client)

    seed_performance_row(db_session, account_id, user_id, "AAPL", 0, ml_prob_up=0.8, horizon_return_1d=0.01)  # TP
    seed_performance_row(db_session, account_id, user_id, "AAPL", 1, ml_prob_up=0.8, horizon_return_1d=-0.01)  # FP
    seed_performance_row(db_session, account_id, user_id, "AAPL", 2, ml_prob_up=0.2, horizon_return_1d=0.02)  # FN

    result = metrics.compute_rolling_metrics(db_session, user_id, account_id, "AAPL")

    assert result["ml_precision"] == pytest.approx(0.5)
    assert result["ml_recall"] == pytest.approx(0.5)


def test_alpha_score_is_the_product_of_its_three_components(client, db_session):
    account_id = client.post("/portfolio/accounts", json={"name": "Alpha Score Test"}).json()["id"]
    user_id = user_id_of(client)

    seed_performance_row(
        db_session, account_id, user_id, "AAPL", 0,
        ml_prob_up=0.9, trend_direction=0.1, horizon_return_1d=0.02, alpha_contribution=0.03,
    )
    seed_performance_row(
        db_session, account_id, user_id, "AAPL", 1,
        ml_prob_up=0.9, trend_direction=0.1, horizon_return_1d=-0.01, alpha_contribution=0.01,
    )
    seed_performance_row(
        db_session, account_id, user_id, "AAPL", 2,
        ml_prob_up=0.9, trend_direction=-0.1, horizon_return_1d=0.02, alpha_contribution=0.02,
    )

    result = metrics.compute_rolling_metrics(db_session, user_id, account_id, "AAPL")

    assert result["hit_rate_1d"] is not None
    assert result["directional_accuracy"] is not None
    assert result["sharpe_contribution"] is not None
    expected = result["hit_rate_1d"] * result["directional_accuracy"] * max(result["sharpe_contribution"], 0.0)
    assert result["alpha_score"] == pytest.approx(expected)


def test_compute_and_store_metrics_persists_a_signal_metrics_row(client, db_session):
    account_id = client.post("/portfolio/accounts", json={"name": "Store Metrics Test"}).json()["id"]
    user_id = user_id_of(client)
    org_id = org_id_of(client)
    seed_performance_row(db_session, account_id, user_id, "AAPL", 0, ml_prob_up=0.9, horizon_return_1d=0.01, error=0.02)

    record = metrics.compute_and_store_metrics(db_session, user_id, org_id, account_id, "AAPL", date(2026, 1, 5))

    assert isinstance(record, SignalMetrics)
    assert record.asset == "AAPL"
    assert "hit_rate_1d" in record.metrics_json
    assert "volatility_model_errors" in record.metrics_json
    assert record.metrics_json["volatility_model_errors"]["garch"] == pytest.approx(record.metrics_json["mae"])

    # Running again for the same (user, portfolio, asset, date) updates in place.
    again = metrics.compute_and_store_metrics(db_session, user_id, org_id, account_id, "AAPL", date(2026, 1, 5))
    assert again.id == record.id
