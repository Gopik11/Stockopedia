from app.core.config import settings


def test_factor_rankings_are_authenticated_and_use_schema_v1(client, raw_client, monkeypatch):
    assert raw_client.get("/market/simulated/factor-rankings").status_code == 401
    monkeypatch.setattr(settings, "SYNTHETIC_DATA_ENABLED", True)
    monkeypatch.setattr(settings, "ENV", "development")
    response = client.get("/market/simulated/factor-rankings?limit=500")
    assert response.status_code == 200
    data = response.json()
    assert data["simulated_data"] is True and data["data_source"] == "SYNTHETIC"
    assert data["factor_weight_schema_version"] == 1
    assert data["total"] == 500
    assert any(row["rank"] == 1 for row in data["companies"])
    assert all(row["factor_coverage"] >= 3 for row in data["companies"] if row["rank"] is not None)
    evidence = data["companies"][0]["factor_evidence"]
    assert evidence["data_source"] == "SYNTHETIC"
    assert evidence["simulated_data"] is True
    assert evidence["evidence_version"] == 1
    assert set(evidence["factor_details"]) == {"value", "quality", "growth", "financial_strength", "cash_generation"}
    metric = evidence["factor_details"]["quality"]["metrics"][0]
    assert {"metric", "value", "higher_is_better", "peer_percentile", "availability", "peer_count"} <= set(metric)
    assert 1 <= metric["peer_count"] <= 500
    assert isinstance(evidence["risk_flags"], list)


def test_factor_rankings_reject_all_zero_weights_and_sector_preserves_baseline(client, monkeypatch):
    monkeypatch.setattr(settings, "SYNTHETIC_DATA_ENABLED", True)
    monkeypatch.setattr(settings, "ENV", "development")
    assert client.get("/market/simulated/factor-rankings?value_weight=0&quality_weight=0&growth_weight=0&financial_strength_weight=0&cash_generation_weight=0").status_code == 422
    full = client.get("/market/simulated/factor-rankings?limit=500").json()
    sectors = sorted({r["sector"] for r in full["companies"]})
    subset = client.get(f"/market/simulated/factor-rankings?sector={sectors[0]}&limit=500").json()
    base = {r["symbol"]: r for r in full["companies"]}
    for row in subset["companies"]:
        assert row["factor_scores"] == base[row["symbol"]]["factor_scores"]
        assert row["overall_score"] == base[row["symbol"]]["overall_score"]


def test_factor_comparison_requires_two_to_five_known_symbols(client, monkeypatch):
    monkeypatch.setattr(settings, "SYNTHETIC_DATA_ENABLED", True)
    monkeypatch.setattr(settings, "ENV", "development")
    result = client.get("/market/simulated/compare?symbols=NXQ001,NXQ002")
    assert result.status_code == 200
    assert result.json()["data_source"] == "SYNTHETIC"
    assert [r["symbol"] for r in result.json()["companies"]] == ["NXQ001", "NXQ002"]
    assert all(r["factor_evidence"]["data_source"] == "SYNTHETIC" for r in result.json()["companies"])
    assert all("risk_flags" in r["factor_evidence"] for r in result.json()["companies"])
    assert client.get("/market/simulated/compare?symbols=NXQ001").status_code == 422
    assert client.get("/market/simulated/compare?symbols=NXQ001,UNKNOWN").status_code == 404
