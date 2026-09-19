def _fake_result(sample_size: int = 50, hit_rate: float = 0.55) -> dict:
    return {
        "sample_size": sample_size,
        "date_range": {"start": "2026-01-01", "end": "2026-03-15"} if sample_size else None,
        "hit_rate": hit_rate if sample_size else None,
        "precision": 0.56 if sample_size else None,
        "recall": 0.6 if sample_size else None,
        "baseline_always_up_hit_rate": 0.52 if sample_size else None,
        "baseline_random_hit_rate": 0.5,
        "beats_always_up_baseline": hit_rate > 0.52 if sample_size else None,
        "beats_random_baseline": hit_rate > 0.5 if sample_size else None,
        "mean_daily_strategy_return": 0.001 if sample_size else None,
        "mean_daily_buy_and_hold_return": 0.0005 if sample_size else None,
        "reason": None if sample_size else "Not enough ingested prices.",
    }


def test_results_with_nothing_run_yet_is_empty(client):
    response = client.get("/backtesting/results")

    assert response.status_code == 200
    assert response.json() == {"results": []}


def test_run_backtest_persists_and_returns_results(client, monkeypatch):
    monkeypatch.setattr(
        "app.backtesting.router.backtest_ml_direction_signal",
        lambda db, symbol, model_type="gradient_boosting": _fake_result(),
    )

    response = client.post("/backtesting/run", json={"symbols": ["AAPL", "MSFT"]})

    assert response.status_code == 200
    body = response.json()
    assert {r["symbol"] for r in body["results"]} == {"AAPL", "MSFT"}
    assert all(r["hit_rate"] == 0.55 for r in body["results"])

    # Persisted — a plain GET afterward sees it without re-running anything.
    follow_up = client.get("/backtesting/results")
    assert len(follow_up.json()["results"]) == 2


def test_run_backtest_rejects_more_than_five_symbols(client):
    response = client.post("/backtesting/run", json={"symbols": ["A", "B", "C", "D", "E", "F"]})

    assert response.status_code == 422


def test_run_backtest_rejects_empty_symbol_list(client):
    response = client.post("/backtesting/run", json={"symbols": []})

    assert response.status_code == 422


def test_run_backtest_handles_skipped_symbols_gracefully(client, monkeypatch):
    monkeypatch.setattr(
        "app.backtesting.router.backtest_ml_direction_signal",
        lambda db, symbol, model_type="gradient_boosting": _fake_result(sample_size=0),
    )

    response = client.post("/backtesting/run", json={"symbols": ["NOPE"]})

    assert response.status_code == 200
    result = response.json()["results"][0]
    assert result["sample_size"] == 0
    assert result["reason"] == "Not enough ingested prices."


def test_running_twice_updates_the_same_row_not_duplicates(client, monkeypatch):
    monkeypatch.setattr(
        "app.backtesting.router.backtest_ml_direction_signal",
        lambda db, symbol, model_type="gradient_boosting": _fake_result(hit_rate=0.55),
    )
    client.post("/backtesting/run", json={"symbols": ["AAPL"]})

    monkeypatch.setattr(
        "app.backtesting.router.backtest_ml_direction_signal",
        lambda db, symbol, model_type="gradient_boosting": _fake_result(hit_rate=0.61),
    )
    client.post("/backtesting/run", json={"symbols": ["AAPL"]})

    response = client.get("/backtesting/results")

    assert len(response.json()["results"]) == 1
    assert response.json()["results"][0]["hit_rate"] == 0.61


def test_backtesting_endpoints_are_shared_across_users(client, second_client, monkeypatch):
    """Backtest results are global data (see BacktestResult's own docstring) —
    like /live_data, not per-tenant."""
    monkeypatch.setattr(
        "app.backtesting.router.backtest_ml_direction_signal",
        lambda db, symbol, model_type="gradient_boosting": _fake_result(),
    )
    client.post("/backtesting/run", json={"symbols": ["AAPL"]})

    bob_view = second_client.get("/backtesting/results")

    assert len(bob_view.json()["results"]) == 1
    assert bob_view.json()["results"][0]["symbol"] == "AAPL"


def test_backtesting_endpoints_reject_unauthenticated_requests(raw_client):
    assert raw_client.get("/backtesting/results").status_code == 401
    assert raw_client.post("/backtesting/run", json={"symbols": ["AAPL"]}).status_code == 401
