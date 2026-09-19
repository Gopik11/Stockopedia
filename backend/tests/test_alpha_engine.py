import pytest

from app.performance import alpha_engine
from tests.conftest import seed_performance_row, user_id_of


def _seed_consistently_correct_signal(db_session, account_id, user_id, asset, rows=6):
    """A signal that's right every time on every horizon, with a positive (but not
    perfectly constant, so its Sharpe ratio stays finite and well-defined)
    alpha_contribution series — should land in Tier 1."""
    alpha_values = [0.05, 0.06, 0.04]
    for i in range(rows):
        seed_performance_row(
            db_session,
            account_id,
            user_id,
            asset,
            i,
            ml_prob_up=0.95,
            trend_direction=0.2,
            horizon_return_1d=0.02,
            horizon_return_3d=0.03,
            horizon_return_7d=0.05,
            alpha_contribution=alpha_values[i % len(alpha_values)],
        )


def _seed_consistently_wrong_signal(db_session, account_id, user_id, asset, rows=6):
    """A signal that's wrong every time and loses money every time — should land in
    Tier 3."""
    for i in range(rows):
        seed_performance_row(
            db_session,
            account_id,
            user_id,
            asset,
            i,
            ml_prob_up=0.9,
            trend_direction=0.2,
            horizon_return_1d=-0.02,
            horizon_return_3d=-0.03,
            horizon_return_7d=-0.04,
            alpha_contribution=-0.05,
        )


def test_compute_alpha_score_with_no_data_is_tier_3(client, db_session):
    account_id = client.post("/portfolio/accounts", json={"name": "No Data Alpha"}).json()["id"]
    user_id = user_id_of(client)

    result = alpha_engine.compute_alpha_score(db_session, user_id, account_id, "AAPL")

    assert result["alpha_1d"] is None
    assert result["tier"] == alpha_engine.TIER_3
    assert result["sample_size"] == 0


def test_consistently_correct_signal_scores_tier_1(client, db_session):
    account_id = client.post("/portfolio/accounts", json={"name": "Tier 1 Test"}).json()["id"]
    user_id = user_id_of(client)
    _seed_consistently_correct_signal(db_session, account_id, user_id, "AAPL")

    result = alpha_engine.compute_alpha_score(db_session, user_id, account_id, "AAPL")

    # hit_rate=1 and directional_accuracy=1 on every horizon here, so alpha_<h> reduces
    # to the (positive) Sharpe ratio of the alpha_contribution series — a large but
    # well-defined number given real deployments will see far noisier hit rates.
    assert result["alpha_1d"] > 0
    assert result["alpha_3d"] > 0
    assert result["alpha_7d"] > 0
    assert result["tier"] == alpha_engine.TIER_1


def test_consistently_wrong_signal_scores_tier_3(client, db_session):
    account_id = client.post("/portfolio/accounts", json={"name": "Tier 3 Test"}).json()["id"]
    user_id = user_id_of(client)
    _seed_consistently_wrong_signal(db_session, account_id, user_id, "AAPL")

    result = alpha_engine.compute_alpha_score(db_session, user_id, account_id, "AAPL")

    assert result["alpha_1d"] == pytest.approx(0.0)  # hit_rate=0 zeroes the product out entirely
    assert result["tier"] == alpha_engine.TIER_3


def test_alpha_trend_is_positive_when_second_half_outperforms_first(client, db_session):
    account_id = client.post("/portfolio/accounts", json={"name": "Trend Test"}).json()["id"]
    user_id = user_id_of(client)

    # First half: wrong every time. Second half: right every time.
    for i in range(3):
        seed_performance_row(
            db_session, account_id, user_id, "AAPL", i,
            ml_prob_up=0.9, trend_direction=0.1, horizon_return_1d=-0.01, alpha_contribution=-0.02,
        )
    for i in range(3, 6):
        seed_performance_row(
            db_session, account_id, user_id, "AAPL", i,
            ml_prob_up=0.9, trend_direction=0.1, horizon_return_1d=0.02, alpha_contribution=0.03,
        )

    result = alpha_engine.compute_alpha_score(db_session, user_id, account_id, "AAPL")

    assert result["alpha_trend"] is not None
    assert result["alpha_trend"] > 0


def test_rank_signals_orders_by_alpha_1d_descending(client, db_session):
    account_id = client.post("/portfolio/accounts", json={"name": "Ranking Test"}).json()["id"]
    user_id = user_id_of(client)
    _seed_consistently_correct_signal(db_session, account_id, user_id, "AAPL")
    _seed_consistently_wrong_signal(db_session, account_id, user_id, "MSFT")

    rankings = alpha_engine.rank_signals(db_session, user_id, account_id)

    assert [entry["asset"] for entry in rankings] == ["AAPL", "MSFT"]
    assert rankings[0]["tier"] == alpha_engine.TIER_1
    assert rankings[1]["tier"] == alpha_engine.TIER_3


def test_rank_signals_only_includes_assets_for_this_portfolio(client, db_session):
    account_a = client.post("/portfolio/accounts", json={"name": "Portfolio A"}).json()["id"]
    account_b = client.post("/portfolio/accounts", json={"name": "Portfolio B"}).json()["id"]
    user_id = user_id_of(client)
    _seed_consistently_correct_signal(db_session, account_a, user_id, "AAPL")
    _seed_consistently_correct_signal(db_session, account_b, user_id, "MSFT")

    rankings_a = alpha_engine.rank_signals(db_session, user_id, account_a)

    assert [entry["asset"] for entry in rankings_a] == ["AAPL"]
