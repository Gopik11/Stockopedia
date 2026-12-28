from app.core.config import settings


def test_synthetic_company_search_requires_authenticated_workspace(raw_client):
    response = raw_client.get("/market/simulated/companies?q=NXQ001")
    assert response.status_code == 401


def test_synthetic_company_search_is_explicitly_labelled(client, monkeypatch):
    monkeypatch.setattr(settings, "SYNTHETIC_DATA_ENABLED", True)
    monkeypatch.setattr(settings, "ENV", "development")
    response = client.get("/market/simulated/companies?q=NXQ001")
    assert response.status_code == 200
    payload = response.json()
    assert payload["simulated_data"] is True
    assert payload["data_source"] == "SYNTHETIC"
    assert payload["total"] == 1
    assert payload["companies"][0]["symbol"] == "NXQ001"


def test_synthetic_company_profile_contains_financial_data(client, monkeypatch):
    monkeypatch.setattr(settings, "SYNTHETIC_DATA_ENABLED", True)
    monkeypatch.setattr(settings, "ENV", "development")
    response = client.get("/market/simulated/companies/NXQ001")
    assert response.status_code == 200
    payload = response.json()
    assert payload["simulated_data"] is True
    assert payload["data_source"] == "SYNTHETIC"
    assert payload["company"]["symbol"] == "NXQ001"
    assert payload["prices"]
    assert payload["financials"]["annual"]
    assert payload["financials"]["quarterly"]
    assert "pe" in payload["ratios"]


def test_synthetic_profile_returns_404_for_unknown_symbol(client, monkeypatch):
    monkeypatch.setattr(settings, "SYNTHETIC_DATA_ENABLED", True)
    monkeypatch.setattr(settings, "ENV", "development")
    response = client.get("/market/simulated/companies/NOT-A-SYMBOL")
    assert response.status_code == 404


def test_synthetic_routes_are_hidden_when_feature_disabled(client, monkeypatch):
    monkeypatch.setattr(settings, "SYNTHETIC_DATA_ENABLED", False)
    monkeypatch.setattr(settings, "ENV", "development")
    assert client.get("/market/simulated/companies").status_code == 404


def test_synthetic_routes_are_hidden_in_staging_and_production(client, monkeypatch):
    monkeypatch.setattr(settings, "SYNTHETIC_DATA_ENABLED", True)
    for environment in ("staging", "production"):
        monkeypatch.setattr(settings, "ENV", environment)
        assert client.get("/market/simulated/companies").status_code == 404


def test_synthetic_screener_requires_authenticated_workspace(raw_client):
    response = raw_client.get("/market/simulated/screener")
    assert response.status_code == 401


def test_synthetic_screener_returns_labelled_fundamental_rows(client, monkeypatch):
    monkeypatch.setattr(settings, "SYNTHETIC_DATA_ENABLED", True)
    monkeypatch.setattr(settings, "ENV", "development")
    response = client.get("/market/simulated/screener?sector=Banking&min_roe=0")
    assert response.status_code == 200
    payload = response.json()
    assert payload["simulated_data"] is True
    assert payload["data_source"] == "SYNTHETIC"
    assert payload["total"] >= 1
    assert all(row["sector"] == "Banking" for row in payload["companies"])
    assert all(row["ratios"]["roe"] is not None and row["ratios"]["roe"] >= 0
               for row in payload["companies"])
    assert "reference prices" in payload["valuation_note"]


def test_synthetic_screener_missing_metrics_fail_active_filters(client, monkeypatch):
    monkeypatch.setattr(settings, "SYNTHETIC_DATA_ENABLED", True)
    monkeypatch.setattr(settings, "ENV", "development")
    response = client.get("/market/simulated/screener?max_debt_equity=2")
    assert response.status_code == 200
    rows = response.json()["companies"]
    assert all(row["ratios"]["debt_equity"] is not None
               and row["ratios"]["debt_equity"] <= 2 for row in rows)


def test_synthetic_screener_rejects_invalid_filter_bounds(client, monkeypatch):
    monkeypatch.setattr(settings, "SYNTHETIC_DATA_ENABLED", True)
    monkeypatch.setattr(settings, "ENV", "development")
    assert client.get("/market/simulated/screener?max_pe=0").status_code == 422
    assert client.get("/market/simulated/screener?min_roe=9").status_code == 422
