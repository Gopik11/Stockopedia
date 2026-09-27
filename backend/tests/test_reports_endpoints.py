import pytest
from starlette.websockets import WebSocketDisconnect


def test_run_now_generates_a_report_per_account(client):
    client.post("/portfolio/accounts", json={"name": "Run Now Report"})

    response = client.post("/reports/run_now")

    assert response.status_code == 200
    body = response.json()
    # 2: the auto-provisioned "Personal" account plus "Run Now Report".
    assert body["generated_count"] == 2
    assert body["reports"][0]["report"]["summary"] is not None


def test_latest_and_history_endpoints_after_run_now(client):
    account_id = client.post("/portfolio/accounts", json={"name": "Latest Test"}).json()["id"]
    client.post("/reports/run_now")

    latest = client.get("/reports/latest", params={"portfolio_id": account_id})
    assert latest.status_code == 200
    assert latest.json()["report"] is not None
    assert latest.json()["report"]["portfolio_id"] == account_id

    history = client.get("/reports/history", params={"portfolio_id": account_id})
    assert history.status_code == 200
    assert len(history.json()["reports"]) == 1


def test_latest_with_no_reports_returns_null(client):
    account_id = client.post("/portfolio/accounts", json={"name": "No Reports"}).json()["id"]

    response = client.get("/reports/latest", params={"portfolio_id": account_id})

    assert response.status_code == 200
    assert response.json() == {"report": None}


def test_latest_pdf_endpoint_returns_pdf_content_after_run_now(client):
    account_id = client.post("/portfolio/accounts", json={"name": "PDF Test"}).json()["id"]
    client.post("/reports/run_now")

    response = client.get("/reports/latest/pdf", params={"portfolio_id": account_id})

    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert response.content[:4] == b"%PDF"
    assert "attachment" in response.headers["content-disposition"]


def test_latest_pdf_with_no_report_returns_404(client):
    account_id = client.post("/portfolio/accounts", json={"name": "No PDF"}).json()["id"]

    response = client.get("/reports/latest/pdf", params={"portfolio_id": account_id})

    assert response.status_code == 404


def test_ws_reports_sends_snapshot(client):
    with client.websocket_connect(f"/ws/reports?token={client.auth_token}") as websocket:
        message = websocket.receive_json()
        assert message["type"] == "snapshot"


def test_ws_reports_rejects_missing_token(client):
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect("/ws/reports"):
            pass


def test_ai_weekly_report_endpoint_with_no_data(client):
    account_id = client.post("/portfolio/accounts", json={"name": "AI No Data"}).json()["id"]

    response = client.get("/ai/weekly_report", params={"portfolio_id": account_id})

    assert response.status_code == 200
    body = response.json()
    assert body["week_start"] is None
    assert "run the weekly report pipeline" in body["narrative_summary"]


def test_ai_weekly_report_endpoint_after_run_now(client):
    account_id = client.post("/portfolio/accounts", json={"name": "AI After Run"}).json()["id"]
    client.post("/reports/run_now")

    response = client.get("/ai/weekly_report", params={"portfolio_id": account_id})

    assert response.status_code == 200
    body = response.json()
    assert body["week_start"] is not None
    assert body["narrative_summary"]


def test_reports_endpoints_reject_cross_user_portfolio_id(client, second_client):
    account_id = client.post("/portfolio/accounts", json={"name": "Private Reports"}).json()["id"]
    client.post("/reports/run_now")

    assert second_client.get("/reports/latest", params={"portfolio_id": account_id}).status_code == 404
    assert second_client.get("/reports/history", params={"portfolio_id": account_id}).status_code == 404
    assert second_client.get("/reports/latest/pdf", params={"portfolio_id": account_id}).status_code == 404
    assert second_client.get("/ai/weekly_report", params={"portfolio_id": account_id}).status_code == 404


def test_run_now_only_generates_reports_for_the_calling_users_own_accounts(client, second_client):
    client.post("/portfolio/accounts", json={"name": "Alice Account"})
    second_client.post("/portfolio/accounts", json={"name": "Bob Account 1"})
    second_client.post("/portfolio/accounts", json={"name": "Bob Account 2"})

    alice_response = client.post("/reports/run_now")
    bob_response = second_client.post("/reports/run_now")

    # +1 each for the auto-provisioned "Personal" account from registration.
    assert alice_response.json()["generated_count"] == 2
    assert bob_response.json()["generated_count"] == 3


def test_unauthenticated_request_is_rejected(raw_client):
    response = raw_client.get("/reports/latest", params={"portfolio_id": 1})

    assert response.status_code == 401
