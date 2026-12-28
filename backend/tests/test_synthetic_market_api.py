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
