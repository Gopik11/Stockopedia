def test_factors_endpoint(client):
    payload = {
        "instrument_returns": {
            "AAPL": [0.01, 0.02, -0.01, 0.03, 0.00, 0.015, -0.02, 0.01],
            "MSFT": [0.005, 0.015, -0.02, 0.02, 0.01, 0.01, -0.015, 0.02],
        },
        "weights": {"AAPL": 60.0, "MSFT": 40.0},
    }
    response = client.post("/analytics/factors", json=payload)
    assert response.status_code == 200
    body = response.json()
    assert len(body["instrument_betas"]) == 2
    assert "market" in body["portfolio_exposures"]


def test_attribution_endpoint(client):
    payload = {
        "start_prices": {"AAPL": 100.0, "MSFT": 200.0},
        "end_prices": {"AAPL": 110.0, "MSFT": 190.0},
        "start_weights": {"AAPL": 60.0, "MSFT": 40.0},
        "sectors": {"AAPL": "Technology", "MSFT": "Technology"},
    }
    response = client.post("/analytics/attribution", json=payload)
    assert response.status_code == 200
    body = response.json()
    assert body["sector_attribution"]["Technology"] == body["portfolio_return"]


def test_optimize_endpoint(client):
    payload = {
        "returns": {
            "AAPL": [0.01, 0.02, -0.01, 0.03, 0.00],
            "MSFT": [0.005, 0.015, -0.02, 0.02, 0.01],
        },
        "objective": "min_variance",
    }
    response = client.post("/analytics/optimize", json=payload)
    assert response.status_code == 200
    body = response.json()
    assert body["objective"] == "min_variance"
    assert sum(body["weights"].values()) == 1.0 or abs(sum(body["weights"].values()) - 1.0) < 1e-4


def test_health_endpoint(client):
    payload = {"weights": {"AAPL": 0.4}, "prices": [100, 120, 60]}
    response = client.post("/analytics/health", json=payload)
    assert response.status_code == 200
    assert response.json()["health_score"] < 100


def test_alerts_endpoint(client):
    payload = {"weights": {"AAPL": 0.4}}
    response = client.post("/alerts", json=payload)
    assert response.status_code == 200
    assert len(response.json()["alerts"]) == 1


def test_daily_briefing_endpoint(client):
    payload = {"account_id": 1, "volatility": 0.3, "previous_volatility": 0.2}
    response = client.post("/ai/daily_briefing", json=payload)
    assert response.status_code == 200
    body = response.json()
    assert body["account_id"] == 1
    assert len(body["key_insights"]) >= 1


def test_price_history_ingest_and_fetch(client):
    csv_content = "symbol,date,close\nAAPL,2026-01-01,150.0\nAAPL,2026-01-02,152.0\n"
    response = client.post(
        "/market_data/price_history/ingest",
        files={"file": ("prices.csv", csv_content, "text/csv")},
    )
    assert response.status_code == 200
    result = response.json()
    assert result["successful"] == 2

    series = client.get("/market_data/price_history/AAPL").json()
    assert series["symbol"] == "AAPL"
    assert len(series["points"]) == 2
