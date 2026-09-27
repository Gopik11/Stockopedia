from datetime import date, timedelta

from app.optimization.repository import OptimizationRepository, to_read
from tests.conftest import org_id_of, user_id_of

SAMPLE_RATIONALE = {
    "method": "mean_variance",
    "regime_adjustment": None,
    "factor_adjustment": None,
    "constraints_applied": {"max_weight": 0.5},
    "notes": [],
    "current_weights": {"AAPL": 1.0},
    "factor_exposures": {"market": 1.1},
    "alpha_scores": {"AAPL": 0.4},
    "regime_context": "risk-on",
    "symbols_used": ["AAPL"],
    "symbols_excluded": [],
    "rebalance": {"trades": [], "turnover": 0.0, "estimated_cost": 0.0, "cost_bps_assumption": 5.0, "portfolio_value": 1000.0},
}
SAMPLE_RISK_METRICS = {
    "expected_return": 0.08, "expected_volatility": 0.15, "sharpe_ratio": 0.53,
    "expected_drawdown": -0.1, "worst_case_drawdown_95pct": -0.2, "risk_target": None, "risk_target_met": None,
}


def test_upsert_creates_then_updates(client, db_session):
    account_id = client.post("/portfolio/accounts", json={"name": "Repo Test"}).json()["id"]
    user_id = user_id_of(client)
    org_id = org_id_of(client)
    repository = OptimizationRepository(db_session)

    created = repository.upsert(
        user_id=user_id, org_id=org_id, portfolio_id=account_id, date=date(2026, 1, 5),
        optimal_weights={"AAPL": 1.0}, rationale=SAMPLE_RATIONALE, risk_metrics=SAMPLE_RISK_METRICS,
    )
    assert created.optimal_weights == {"AAPL": 1.0}

    updated_weights = {"AAPL": 0.5, "MSFT": 0.5}
    updated = repository.upsert(
        user_id=user_id, org_id=org_id, portfolio_id=account_id, date=date(2026, 1, 5),
        optimal_weights=updated_weights, rationale=SAMPLE_RATIONALE, risk_metrics=SAMPLE_RISK_METRICS,
    )

    assert updated.id == created.id
    assert updated.optimal_weights == updated_weights


def test_get_latest_returns_the_most_recent_date(client, db_session):
    account_id = client.post("/portfolio/accounts", json={"name": "Latest Test"}).json()["id"]
    user_id = user_id_of(client)
    org_id = org_id_of(client)
    repository = OptimizationRepository(db_session)

    repository.upsert(
        user_id=user_id, org_id=org_id, portfolio_id=account_id, date=date(2026, 1, 5),
        optimal_weights={}, rationale=SAMPLE_RATIONALE, risk_metrics=SAMPLE_RISK_METRICS,
    )
    repository.upsert(
        user_id=user_id, org_id=org_id, portfolio_id=account_id, date=date(2026, 1, 6),
        optimal_weights={"MSFT": 1.0}, rationale=SAMPLE_RATIONALE, risk_metrics=SAMPLE_RISK_METRICS,
    )

    latest = repository.get_latest(account_id, org_id)

    assert latest.date == date(2026, 1, 6)
    assert latest.optimal_weights == {"MSFT": 1.0}


def test_get_latest_with_no_results_returns_none(client, db_session):
    account_id = client.post("/portfolio/accounts", json={"name": "Empty Latest"}).json()["id"]
    org_id = org_id_of(client)

    assert OptimizationRepository(db_session).get_latest(account_id, org_id) is None


def test_get_history_respects_limit(client, db_session):
    account_id = client.post("/portfolio/accounts", json={"name": "History Test"}).json()["id"]
    user_id = user_id_of(client)
    org_id = org_id_of(client)
    repository = OptimizationRepository(db_session)

    for i in range(4):
        repository.upsert(
            user_id=user_id, org_id=org_id, portfolio_id=account_id, date=date(2026, 1, 5) + timedelta(days=i),
            optimal_weights={}, rationale=SAMPLE_RATIONALE, risk_metrics=SAMPLE_RISK_METRICS,
        )

    history = repository.get_history(account_id, org_id, limit=2)

    assert len(history) == 2


def test_to_read_reconstructs_full_result_from_rationale_and_risk_metrics(client, db_session):
    account_id = client.post("/portfolio/accounts", json={"name": "Read Test"}).json()["id"]
    user_id = user_id_of(client)
    org_id = org_id_of(client)
    record = OptimizationRepository(db_session).upsert(
        user_id=user_id, org_id=org_id, portfolio_id=account_id, date=date(2026, 1, 5),
        optimal_weights={"AAPL": 1.0}, rationale=SAMPLE_RATIONALE, risk_metrics=SAMPLE_RISK_METRICS,
    )

    read = to_read(record)

    assert read.method == "mean_variance"
    assert read.optimal_weights == {"AAPL": 1.0}
    assert read.current_weights == {"AAPL": 1.0}
    assert read.factor_exposures == {"market": 1.1}
    assert read.alpha_scores == {"AAPL": 0.4}
    assert read.regime_context == "risk-on"
    assert read.risk_metrics.expected_return == 0.08
    assert read.rebalance.turnover == 0.0
