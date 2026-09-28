def test_health_check_reports_real_database_and_redis_status(raw_client):
    response = raw_client.get("/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] in ("ok", "degraded")
    assert body["database"] in ("ok", "error")
    assert body["redis"] in ("ok", "error")
    assert "app" in body and "env" in body


def test_health_check_reports_degraded_when_a_dependency_is_down(raw_client, monkeypatch):
    from app import main

    def raising_connect():
        raise RuntimeError("connection refused")

    monkeypatch.setattr(main.engine, "connect", raising_connect)

    response = raw_client.get("/health")

    assert response.status_code == 200
    body = response.json()
    assert body["database"] == "error"
    assert body["status"] == "degraded"


def test_health_check_requires_no_auth(raw_client):
    response = raw_client.get("/health")
    assert response.status_code == 200
