from datetime import date, timedelta

import pytest

from app.db.models.account import Account
from app.reports.report_builder import WeeklyReportBuilder, week_bounds
from tests.conftest import seed_performance_row, user_id_of


def _find_weekday(year: int, month: int, target_weekday: int) -> date:
    day = date(year, month, 1)
    while day.weekday() != target_weekday:
        day += timedelta(days=1)
    return day


def _ingest_price_history(client, symbol: str, prices: dict[str, float]) -> None:
    rows = "\n".join(f"{symbol},{day},{price}" for day, price in prices.items())
    csv_content = "symbol,date,close\n" + rows + "\n"
    response = client.post("/market_data/price_history/ingest", files={"file": ("prices.csv", csv_content, "text/csv")})
    assert response.status_code == 200
    assert response.json()["failed"] == 0


def test_week_bounds_sunday_reference_is_its_own_week_end():
    sunday = _find_weekday(2026, 3, 6)  # Sunday=6

    start, end = week_bounds(sunday)

    assert end == sunday
    assert start == sunday - timedelta(days=6)


def test_week_bounds_monday_reference_uses_the_previous_sunday():
    monday = _find_weekday(2026, 3, 0)  # Monday=0

    start, end = week_bounds(monday)

    assert end == monday - timedelta(days=1)
    assert start == end - timedelta(days=6)


def test_build_with_no_positions_or_signals_returns_graceful_empty_report(client, db_session):
    account_id = client.post("/portfolio/accounts", json={"name": "Empty Report"}).json()["id"]
    account = db_session.get(Account, account_id)

    report = WeeklyReportBuilder(db_session).build(account)

    assert report["summary"]["total_return"] is None
    assert report["contributors"] == {"top": [], "bottom": []}
    assert report["signal_performance"]["sample_size"] == 0
    assert report["risk_and_regime"]["regime_history"] == []
    assert "ai_analysis" in report
    assert report["ai_analysis"]["narrative_summary"]


def test_build_computes_total_return_and_contributors_from_positions_and_price_history(client, db_session):
    account_id = client.post("/portfolio/accounts", json={"name": "Return Test"}).json()["id"]
    account = db_session.get(Account, account_id)

    sunday = _find_weekday(2026, 4, 6)
    monday = sunday - timedelta(days=6)

    client.post(
        "/portfolio/trades",
        json={
            "account_id": account_id, "symbol": "AAPL", "trade_type": "BUY",
            "quantity": 10, "price": 100.0, "fee": 0.0, "trade_date": "2026-01-01T00:00:00",
        },
    )
    client.post(
        "/portfolio/trades",
        json={
            "account_id": account_id, "symbol": "MSFT", "trade_type": "BUY",
            "quantity": 10, "price": 100.0, "fee": 0.0, "trade_date": "2026-01-01T00:00:00",
        },
    )

    _ingest_price_history(client, "AAPL", {monday.isoformat(): 100.0, sunday.isoformat(): 110.0})  # +10%
    _ingest_price_history(client, "MSFT", {monday.isoformat(): 100.0, sunday.isoformat(): 90.0})  # -10%

    report = WeeklyReportBuilder(db_session).build(account, reference=sunday)

    assert report["summary"]["total_return"] == pytest.approx(0.0)  # equal weights, +10% and -10% cancel out
    assert len(report["holdings"]) == 2

    top_assets = {entry["asset"] for entry in report["contributors"]["top"]}
    assert "AAPL" in top_assets


def test_build_computes_volatility_change_and_dominant_regime_from_signals(client, db_session):
    import uuid as uuid_module

    from app.db.models.signal import Signal

    account_id = client.post("/portfolio/accounts", json={"name": "Regime Test"}).json()["id"]
    account = db_session.get(Account, account_id)
    user_id = user_id_of(client)

    sunday = _find_weekday(2026, 5, 6)
    monday = sunday - timedelta(days=6)
    prev_sunday = monday - timedelta(days=1)
    prev_monday = prev_sunday - timedelta(days=6)

    for day_offset in range(7):
        db_session.add(
            Signal(
                id=uuid_module.uuid4(), portfolio_id=account_id, org_id=account.org_id, user_id=user_id, asset="AAPL",
                date=monday + timedelta(days=day_offset), volatility_forecast=0.30, regime="risk-off",
            )
        )
    for day_offset in range(7):
        db_session.add(
            Signal(
                id=uuid_module.uuid4(), portfolio_id=account_id, org_id=account.org_id, user_id=user_id, asset="AAPL",
                date=prev_monday + timedelta(days=day_offset), volatility_forecast=0.20, regime="risk-on",
            )
        )
    db_session.commit()

    report = WeeklyReportBuilder(db_session).build(account, reference=sunday)

    assert report["summary"]["dominant_regime"] == "risk-off"
    assert report["summary"]["volatility_forecast_avg"] == pytest.approx(0.30)
    assert report["summary"]["volatility_change"] == pytest.approx(0.10)


def test_build_counts_stress_and_correlation_spike_events(client, db_session):
    import uuid as uuid_module

    from app.db.models.signal import Signal

    account_id = client.post("/portfolio/accounts", json={"name": "Stress Test"}).json()["id"]
    account = db_session.get(Account, account_id)
    user_id = user_id_of(client)
    sunday = _find_weekday(2026, 6, 6)
    monday = sunday - timedelta(days=6)

    db_session.add(
        Signal(
            id=uuid_module.uuid4(), portfolio_id=account_id, org_id=account.org_id, user_id=user_id, asset="AAPL", date=monday,
            stress_impact={"shock_symbol": "AAPL", "shock_pct": -0.1, "position_impacts": {}, "portfolio_impact_pct": -0.08},
            correlation_spike_prob=0.9,
        )
    )
    db_session.add(
        Signal(
            id=uuid_module.uuid4(), portfolio_id=account_id, org_id=account.org_id, user_id=user_id, asset="AAPL", date=monday + timedelta(days=1),
            stress_impact={"shock_symbol": "AAPL", "shock_pct": -0.1, "position_impacts": {}, "portfolio_impact_pct": -0.01},
            correlation_spike_prob=0.1,
        )
    )
    db_session.commit()

    report = WeeklyReportBuilder(db_session).build(account, reference=sunday)

    assert report["risk_and_regime"]["stress_events"] == 1
    assert report["risk_and_regime"]["correlation_spike_events"] == 1


def test_build_uses_weekly_scoped_performance_rows_for_signal_performance(client, db_session):
    account_id = client.post("/portfolio/accounts", json={"name": "Weekly Perf Test"}).json()["id"]
    account = db_session.get(Account, account_id)
    user_id = user_id_of(client)
    sunday = _find_weekday(2026, 7, 6)
    monday = sunday - timedelta(days=6)
    days_into_week = (monday - date(2026, 1, 1)).days

    seed_performance_row(
        db_session, account_id, user_id, "AAPL", days_into_week, ml_prob_up=0.9, horizon_return_1d=0.01,
        alpha_contribution=0.02,
    )

    report = WeeklyReportBuilder(db_session).build(account, reference=sunday)

    assert report["signal_performance"]["sample_size"] == 1
    assert report["signal_performance"]["hit_rate"] == pytest.approx(1.0)
