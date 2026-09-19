from datetime import date

from tests.conftest import user_id_of

LOW_VOL_PATTERN = [0.0005, -0.0003, 0.0004, -0.0002]


def _generate_prices(pattern, num_days, start_price=100.0):
    prices = [start_price]
    for i in range(num_days):
        prices.append(prices[-1] * (1 + pattern[i % len(pattern)]))
    return prices


def _dated_prices(prices, end_date):
    from datetime import timedelta

    n = len(prices)
    return {(end_date - timedelta(days=n - 1 - i)).isoformat(): price for i, price in enumerate(prices)}


def _ingest_price_history(client, symbol, prices_by_date):
    rows = "\n".join(f"{symbol},{day},{price}" for day, price in prices_by_date.items())
    csv_content = "symbol,date,close\n" + rows + "\n"
    response = client.post("/market_data/price_history/ingest", files={"file": ("prices.csv", csv_content, "text/csv")})
    assert response.status_code == 200


def _seed_account_with_history(client, name="Optimizer Endpoint Test", symbol="AAPL"):
    account_id = client.post("/portfolio/accounts", json={"name": name}).json()["id"]
    client.post(
        "/portfolio/trades",
        json={
            "account_id": account_id, "symbol": symbol, "trade_type": "BUY",
            "quantity": 10, "price": 100.0, "fee": 0.0, "trade_date": "2026-01-01T00:00:00",
        },
    )
    _ingest_price_history(client, symbol, _dated_prices(_generate_prices(LOW_VOL_PATTERN, 40), date.today()))
    return account_id


def test_run_optimization_with_no_positions_returns_empty_result(client):
    account_id = client.post("/portfolio/accounts", json={"name": "No Positions"}).json()["id"]

    response = client.post("/optimization/run", json={"portfolio_id": account_id})

    assert response.status_code == 200
    body = response.json()
    assert body["optimal_weights"] == {}
    assert body["risk_metrics"]["expected_return"] is None


def test_run_optimization_defaults_to_mean_variance_and_persists(client, db_session):
    account_id = _seed_account_with_history(client)

    response = client.post("/optimization/run", json={"portfolio_id": account_id})

    assert response.status_code == 200
    body = response.json()
    assert body["method"] == "mean_variance"
    assert body["optimal_weights"]["AAPL"] == 1.0
    assert body["portfolio_id"] == account_id


def test_run_optimization_accepts_method_and_constraints(client):
    account_id = _seed_account_with_history(client)

    response = client.post(
        "/optimization/run",
        json={"portfolio_id": account_id, "method": "risk_parity", "constraints": {"cash_buffer": 0.1}},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["method"] == "risk_parity"
    assert body["optimal_weights"]["AAPL"] == 1.0 - 0.1


def test_run_optimization_rejects_invalid_method(client):
    account_id = _seed_account_with_history(client)

    response = client.post("/optimization/run", json={"portfolio_id": account_id, "method": "not_a_real_method"})

    assert response.status_code == 422


def test_latest_and_history_endpoints_after_run(client):
    account_id = _seed_account_with_history(client)
    client.post("/optimization/run", json={"portfolio_id": account_id})

    latest = client.get("/optimization/latest", params={"portfolio_id": account_id})
    assert latest.status_code == 200
    assert latest.json()["result"]["portfolio_id"] == account_id

    history = client.get("/optimization/history", params={"portfolio_id": account_id})
    assert history.status_code == 200
    assert len(history.json()["results"]) == 1


def test_latest_with_no_results_returns_null(client):
    account_id = client.post("/portfolio/accounts", json={"name": "No Results"}).json()["id"]

    response = client.get("/optimization/latest", params={"portfolio_id": account_id})

    assert response.status_code == 200
    assert response.json() == {"result": None}


def test_running_optimization_twice_same_day_updates_not_duplicates(client):
    account_id = _seed_account_with_history(client)

    client.post("/optimization/run", json={"portfolio_id": account_id})
    client.post("/optimization/run", json={"portfolio_id": account_id, "method": "risk_parity"})

    history = client.get("/optimization/history", params={"portfolio_id": account_id})

    assert len(history.json()["results"]) == 1
    assert history.json()["results"][0]["method"] == "risk_parity"


def test_ai_allocation_analyst_endpoint_with_no_data(client):
    account_id = client.post("/portfolio/accounts", json={"name": "AI No Data"}).json()["id"]

    response = client.get("/ai/allocation_analyst", params={"portfolio_id": account_id})

    assert response.status_code == 200
    body = response.json()
    assert body["date"] is None
    assert "POST /optimization/run" in body["allocation_rationale"]


def test_ai_allocation_analyst_endpoint_after_run(client):
    account_id = _seed_account_with_history(client)
    client.post("/optimization/run", json={"portfolio_id": account_id})

    response = client.get("/ai/allocation_analyst", params={"portfolio_id": account_id})

    assert response.status_code == 200
    body = response.json()
    assert body["date"] is not None
    assert body["allocation_rationale"]


def test_optimization_endpoints_reject_cross_user_portfolio_id(client, second_client):
    account_id = _seed_account_with_history(client, name="Private Optimization")
    client.post("/optimization/run", json={"portfolio_id": account_id})

    assert second_client.get("/optimization/latest", params={"portfolio_id": account_id}).status_code == 404
    assert second_client.get("/optimization/history", params={"portfolio_id": account_id}).status_code == 404
    assert second_client.get("/ai/allocation_analyst", params={"portfolio_id": account_id}).status_code == 404
    assert (
        second_client.post("/optimization/run", json={"portfolio_id": account_id}).status_code == 404
    )


def test_run_optimization_only_affects_the_calling_users_own_account(client, second_client):
    alice_account = _seed_account_with_history(client, name="Alice Account")
    bob_account = _seed_account_with_history(second_client, name="Bob Account")

    client.post("/optimization/run", json={"portfolio_id": alice_account})

    # Bob has no result for his own account yet — Alice's run shouldn't have touched it.
    bob_latest = second_client.get("/optimization/latest", params={"portfolio_id": bob_account})
    assert bob_latest.json() == {"result": None}


def test_unauthenticated_request_is_rejected(raw_client):
    response = raw_client.get("/optimization/latest", params={"portfolio_id": 1})

    assert response.status_code == 401
