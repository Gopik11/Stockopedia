from app.core import metrics


def _counter_value(counter, **labels) -> float:
    return counter.labels(**labels)._value.get()


def test_http_requests_total_increments_on_real_request(client):
    before = 0.0
    try:
        before = _counter_value(metrics.HTTP_REQUESTS_TOTAL, method="GET", path="/health", status_code="200")
    except KeyError:
        pass

    client.get("/health")

    after = _counter_value(metrics.HTTP_REQUESTS_TOTAL, method="GET", path="/health", status_code="200")
    assert after == before + 1


def test_metrics_endpoint_returns_prometheus_text_format(client):
    client.get("/health")  # generate at least one data point first

    response = client.get("/metrics")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/plain")
    body = response.text
    assert "stocknova_http_requests_total" in body
    assert "stocknova_http_request_duration_seconds" in body


def test_metrics_endpoint_requires_no_auth(raw_client):
    response = raw_client.get("/metrics")
    assert response.status_code == 200


def test_background_job_runs_total_has_job_and_outcome_labels():
    metrics.BACKGROUND_JOB_RUNS_TOTAL.labels(job="alerts", outcome="success").inc()
    value = _counter_value(metrics.BACKGROUND_JOB_RUNS_TOTAL, job="alerts", outcome="success")
    assert value >= 1
