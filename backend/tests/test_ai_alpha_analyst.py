from app.performance.ai_alpha_analyst import generate_alpha_analysis
from tests.conftest import seed_performance_row, user_id_of


def test_generate_alpha_analysis_with_no_data_returns_placeholder_narrative(client, db_session):
    account_id = client.post("/portfolio/accounts", json={"name": "No Data Analyst"}).json()["id"]
    user_id = user_id_of(client)

    result = generate_alpha_analysis(db_session, user_id, account_id)

    assert result["date"] is None
    assert result["strongest_signals"] == []
    assert result["weakest_signals"] == []
    assert "run the evaluation pipeline" in result["narrative"]


def test_generate_alpha_analysis_identifies_strongest_and_weakest_signals(client, db_session):
    account_id = client.post("/portfolio/accounts", json={"name": "Analyst Test"}).json()["id"]
    user_id = user_id_of(client)

    alpha_values = [0.05, 0.06, 0.04]
    for i in range(6):
        seed_performance_row(
            db_session, account_id, user_id, "AAPL", i,
            ml_prob_up=0.95, trend_direction=0.2, horizon_return_1d=0.02, horizon_return_3d=0.02,
            horizon_return_7d=0.02, alpha_contribution=alpha_values[i % 3], realized_regime="risk-on", hit_rate=1.0,
        )
    for i in range(6):
        seed_performance_row(
            db_session, account_id, user_id, "MSFT", i,
            ml_prob_up=0.9, trend_direction=0.2, horizon_return_1d=-0.02, horizon_return_3d=-0.02,
            horizon_return_7d=-0.02, alpha_contribution=-0.03, realized_regime="risk-off", hit_rate=0.0,
        )

    result = generate_alpha_analysis(db_session, user_id, account_id)

    assert result["strongest_signals"] == ["AAPL"]
    assert result["weakest_signals"] == ["MSFT"]
    assert result["regime_performance"]["risk-on"] == 1.0
    assert result["regime_performance"]["risk-off"] == 0.0
    assert "AAPL" in result["top_alpha_contributors"]
    assert result["date"] is not None
    assert result["narrative"]


def test_generate_alpha_analysis_reports_ml_precision_recall_when_available(client, db_session):
    account_id = client.post("/portfolio/accounts", json={"name": "ML Summary Test"}).json()["id"]
    user_id = user_id_of(client)

    seed_performance_row(db_session, account_id, user_id, "AAPL", 0, ml_prob_up=0.9, horizon_return_1d=0.01)
    seed_performance_row(db_session, account_id, user_id, "AAPL", 1, ml_prob_up=0.9, horizon_return_1d=-0.01)

    result = generate_alpha_analysis(db_session, user_id, account_id)

    assert "precision" in result["ml_signal_summary"]
