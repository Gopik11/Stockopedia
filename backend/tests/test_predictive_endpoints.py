import numpy as np

from tests.conftest import PRICE_HISTORY_SYMBOLS


def _prices(n: int, seed: int) -> list[float]:
    rng = np.random.default_rng(seed)
    return (100 * np.cumprod(1 + rng.normal(0.0002, 0.01, n))).tolist()


def _returns(n: int, seed: int) -> list[float]:
    rng = np.random.default_rng(seed)
    return rng.normal(0, 0.01, n).tolist()


def test_predict_volatility_endpoint(client):
    payload = {"prices": _prices(60, 1)}
    response = client.post("/predict/volatility", json=payload)
    assert response.status_code == 200
    body = response.json()
    assert "garch" in body and "egarch" in body
    assert len(body["garch_forecast"]) == 5


def test_predict_regime_endpoint(client):
    payload = {"prices": _prices(80, 2)}
    response = client.post("/predict/regime", json=payload)
    assert response.status_code == 200
    body = response.json()
    assert body["current_regime"]["label"] in [
        "momentum",
        "mean-reversion",
        "risk-on",
        "risk-off",
        "rate-shock",
        "liquidity-crisis",
    ]


def test_predict_factors_endpoint(client):
    payload = {
        "instrument_returns": {"AAPL": _returns(40, 3)},
        "factor_returns": {"market": _returns(40, 4)},
    }
    response = client.post("/predict/factors", json=payload)
    assert response.status_code == 200
    body = response.json()
    assert len(body["beta_drift"]) == 1
    assert body["beta_drift"][0]["symbol"] == "AAPL"


def test_predict_stress_endpoint(client):
    payload = {
        "returns_by_symbol": {"AAPL": _returns(40, 5), "MSFT": _returns(40, 6)},
        "weights": {"AAPL": 0.5, "MSFT": 0.5},
        "shock_symbol": "AAPL",
        "shock_pct": -0.1,
    }
    response = client.post("/predict/stress", json=payload)
    assert response.status_code == 200
    body = response.json()
    assert body["stress_propagation"]["shock_symbol"] == "AAPL"
    assert len(body["correlation_forecasts"]) == 1


def test_predict_signals_endpoint(client):
    payload = {"prices": _prices(60, 7)}
    response = client.post("/predict/signals", json=payload)
    assert response.status_code == 200
    body = response.json()
    assert 0.0 <= body["probability_up"] <= 1.0
    assert body["probability_down"] == 1.0 - body["probability_up"]


def test_predict_portfolio_risk_endpoint(client):
    payload = {
        "returns_by_symbol": {"AAPL": _returns(40, 8), "MSFT": _returns(40, 9)},
        "weights": {"AAPL": 0.6, "MSFT": 0.4},
    }
    response = client.post("/predict/portfolio_risk", json=payload)
    assert response.status_code == 200
    body = response.json()
    assert body["forward_portfolio_volatility"] > 0
    assert body["expected_drawdown"] <= 0


def test_ai_predictive_insights_endpoint(client):
    payload = {"regime_label": "risk-off", "probability_down": 0.7}
    response = client.post("/ai/predictive_insights", json=payload)
    assert response.status_code == 200
    body = response.json()
    assert len(body["insights"]) == 2


def test_portfolio_data_endpoint_with_no_positions_returns_empty(client):
    account_id = client.post("/portfolio/accounts", json={"name": "Empty"}).json()["id"]
    response = client.get(f"/predict/portfolio_data/{account_id}")
    assert response.status_code == 200
    body = response.json()
    assert body["symbols"] == []
    assert body["min_history_length"] == 35


def test_portfolio_data_endpoint_returns_real_aligned_returns_for_held_symbols(client, seeded_price_history):
    account_id = client.post("/portfolio/accounts", json={"name": "Real Data"}).json()["id"]
    for symbol in PRICE_HISTORY_SYMBOLS:
        client.post(
            "/portfolio/trades",
            json={
                "account_id": account_id, "symbol": symbol, "trade_type": "BUY",
                "quantity": 10, "price": 100.0, "fee": 0.0, "trade_date": "2026-01-01T00:00:00",
            },
        )

    response = client.get(f"/predict/portfolio_data/{account_id}")
    assert response.status_code == 200
    body = response.json()
    assert set(body["symbols"]) == set(PRICE_HISTORY_SYMBOLS)
    assert "market" in body["factor_returns"]
    for symbol in PRICE_HISTORY_SYMBOLS:
        assert len(body["prices_by_symbol"][symbol]) > 0
        assert len(body["dates_by_symbol"][symbol]) == len(body["prices_by_symbol"][symbol])
        assert body["weights"][symbol] == 10 * 100.0


def test_portfolio_data_endpoint_includes_real_sector_classification(client, db_session, seeded_price_history):
    from app.live_data.sector_classification import backfill_sector_classification

    account_id = client.post("/portfolio/accounts", json={"name": "Sector Data"}).json()["id"]
    for symbol in PRICE_HISTORY_SYMBOLS:
        client.post(
            "/portfolio/trades",
            json={
                "account_id": account_id, "symbol": symbol, "trade_type": "BUY",
                "quantity": 10, "price": 100.0, "fee": 0.0, "trade_date": "2026-01-01T00:00:00",
            },
        )
    backfill_sector_classification(db_session)

    response = client.get(f"/predict/portfolio_data/{account_id}")
    assert response.status_code == 200
    body = response.json()

    # AAPL/MSFT/GOOGL are real, curated Technology tickers; AMZN isn't in the
    # classification map at all — it must simply be absent, not "Unclassified".
    assert body["sector_by_symbol"]["AAPL"] == "Technology"
    assert body["sector_by_symbol"]["MSFT"] == "Technology"
    assert body["sector_by_symbol"]["GOOGL"] == "Technology"
    assert "AMZN" not in body["sector_by_symbol"]


def test_predict_sector_rotation_endpoint(client):
    payload = {
        "returns_by_symbol": {"AAA": _returns(40, 10), "BBB": _returns(40, 11), "CCC": _returns(40, 12)},
        "weights": {"AAA": 0.4, "BBB": 0.4, "CCC": 0.2},
        "sector_by_symbol": {"AAA": "Technology", "BBB": "Technology", "CCC": "Financials"},
        "shock_sector": "Technology",
        "shock_pct": -0.15,
    }
    response = client.post("/predict/stress/sector-rotation", json=payload)
    assert response.status_code == 200
    body = response.json()
    assert body["shock_sector"] == "Technology"
    assert set(body["sector_impacts"].keys()) == {"Technology", "Financials"}
    assert "AAA" in body["position_impacts"] and "CCC" in body["position_impacts"]


def test_predict_sector_rotation_endpoint_rejects_unknown_sector(client):
    payload = {
        "returns_by_symbol": {"AAA": _returns(40, 13)},
        "weights": {"AAA": 1.0},
        "sector_by_symbol": {"AAA": "Technology"},
        "shock_sector": "Energy",
    }
    response = client.post("/predict/stress/sector-rotation", json=payload)
    assert response.status_code == 422


def test_predict_sector_rotation_endpoint_requires_auth(raw_client):
    response = raw_client.post(
        "/predict/stress/sector-rotation",
        json={
            "returns_by_symbol": {"AAA": [0.01, 0.02]},
            "weights": {"AAA": 1.0},
            "sector_by_symbol": {"AAA": "Technology"},
            "shock_sector": "Technology",
        },
    )
    assert response.status_code == 401


def test_portfolio_data_endpoint_rejects_another_users_account(client, second_client):
    account_id = client.post("/portfolio/accounts", json={"name": "Alice Only"}).json()["id"]
    response = second_client.get(f"/predict/portfolio_data/{account_id}")
    assert response.status_code == 404


def test_portfolio_data_endpoint_requires_auth(raw_client):
    response = raw_client.get("/predict/portfolio_data/1")
    assert response.status_code == 401
