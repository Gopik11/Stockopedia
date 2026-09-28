"""A membership with role="viewer" must be read-only across the book — see
app.auth.dependencies.require_write_access. Before this, nothing checked
role at all: an invited viewer had full trade/account/broker write access,
identical to an owner."""


def _register(raw_client, email, password="SecurePass123", **extra):
    return raw_client.post("/auth/register", json={"email": email, "password": password, **extra})


def _invite_as_viewer_and_get_scoped_token(raw_client, owner_email: str, viewer_email: str) -> tuple[str, str]:
    """Registers an owner (with their own org) and a separate user, invites
    that user into the owner's org as `viewer`, then logs the viewer in and
    switches their active org to the owner's — returning (owner_token,
    viewer_token_scoped_to_owner_org)."""
    owner_response = _register(raw_client, owner_email, org_name="Write Access Co")
    owner_token = owner_response.json()["access_token"]
    org_id = owner_response.json()["org"]["id"]

    _register(raw_client, viewer_email)

    invite_response = raw_client.post(
        "/org/invites",
        json={"email": viewer_email, "role": "viewer"},
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    assert invite_response.status_code == 201

    login_response = raw_client.post("/auth/login", json={"email": viewer_email, "password": "SecurePass123"})
    viewer_own_token = login_response.json()["access_token"]

    switch_response = raw_client.post(
        "/auth/switch-org",
        json={"org_id": org_id},
        headers={"Authorization": f"Bearer {viewer_own_token}"},
    )
    assert switch_response.status_code == 200
    assert switch_response.json()["entitlements"]["role"] == "viewer"

    return owner_token, switch_response.json()["access_token"]


def _get_auto_provisioned_account(raw_client, owner_token: str) -> int:
    """Mini auto-provisions one "Personal" account at registration (account_limit=1),
    so tests use that instead of creating a second one, which would 402."""
    response = raw_client.get("/portfolio/accounts", headers={"Authorization": f"Bearer {owner_token}"})
    assert response.status_code == 200
    return response.json()[0]["id"]


def test_viewer_gets_403_creating_a_trade(raw_client):
    owner_token, viewer_token = _invite_as_viewer_and_get_scoped_token(
        raw_client, "trade-owner@example.com", "trade-viewer@example.com"
    )
    account_id = _get_auto_provisioned_account(raw_client, owner_token)

    response = raw_client.post(
        "/portfolio/trades",
        json={
            "account_id": account_id,
            "symbol": "AAPL",
            "trade_type": "BUY",
            "quantity": 1,
            "price": 100.0,
            "fee": 0,
            "trade_date": "2026-01-05T00:00:00",
        },
        headers={"Authorization": f"Bearer {viewer_token}"},
    )
    assert response.status_code == 403


def test_viewer_gets_403_creating_an_account(raw_client):
    _, viewer_token = _invite_as_viewer_and_get_scoped_token(
        raw_client, "acct-owner@example.com", "acct-viewer@example.com"
    )

    response = raw_client.post(
        "/portfolio/accounts",
        json={"name": "New Account"},
        headers={"Authorization": f"Bearer {viewer_token}"},
    )
    assert response.status_code == 403


def test_viewer_gets_403_updating_and_deleting_an_account(raw_client):
    owner_token, viewer_token = _invite_as_viewer_and_get_scoped_token(
        raw_client, "upd-owner@example.com", "upd-viewer@example.com"
    )
    account_id = _get_auto_provisioned_account(raw_client, owner_token)

    update_response = raw_client.put(
        f"/portfolio/accounts/{account_id}",
        json={"name": "Renamed"},
        headers={"Authorization": f"Bearer {viewer_token}"},
    )
    assert update_response.status_code == 403

    delete_response = raw_client.delete(
        f"/portfolio/accounts/{account_id}",
        headers={"Authorization": f"Bearer {viewer_token}"},
    )
    assert delete_response.status_code == 403


def test_viewer_gets_403_on_csv_ingest(raw_client):
    owner_token, viewer_token = _invite_as_viewer_and_get_scoped_token(
        raw_client, "csv-owner@example.com", "csv-viewer@example.com"
    )
    account_id = _get_auto_provisioned_account(raw_client, owner_token)

    csv_content = (
        "account_id,symbol,trade_type,quantity,price,fee,trade_date\n"
        f"{account_id},AAPL,BUY,1,100.0,0,2026-01-05T00:00:00\n"
    )
    response = raw_client.post(
        "/portfolio/ingest/csv",
        files={"file": ("trades.csv", csv_content, "text/csv")},
        headers={"Authorization": f"Bearer {viewer_token}"},
    )
    assert response.status_code == 403


def test_viewer_gets_403_connecting_a_broker(raw_client):
    owner_token, viewer_token = _invite_as_viewer_and_get_scoped_token(
        raw_client, "broker-owner@example.com", "broker-viewer@example.com"
    )
    account_id = _get_auto_provisioned_account(raw_client, owner_token)

    response = raw_client.post(
        "/broker/connect",
        json={
            "account_id": account_id,
            "credentials": {"base_url": "https://paper-api.example.com", "api_key": "k", "api_secret": "s"},
        },
        headers={"Authorization": f"Bearer {viewer_token}"},
    )
    assert response.status_code == 403


def test_viewer_can_still_read_accounts_positions_and_trades(raw_client):
    owner_token, viewer_token = _invite_as_viewer_and_get_scoped_token(
        raw_client, "read-owner@example.com", "read-viewer@example.com"
    )
    account_id = _get_auto_provisioned_account(raw_client, owner_token)
    raw_client.post(
        "/portfolio/trades",
        json={
            "account_id": account_id,
            "symbol": "AAPL",
            "trade_type": "BUY",
            "quantity": 1,
            "price": 100.0,
            "fee": 0,
            "trade_date": "2026-01-05T00:00:00",
        },
        headers={"Authorization": f"Bearer {owner_token}"},
    )

    headers = {"Authorization": f"Bearer {viewer_token}"}
    assert raw_client.get("/portfolio/accounts", headers=headers).status_code == 200
    assert raw_client.get("/portfolio/positions", headers=headers).status_code == 200
    assert raw_client.get("/portfolio/trades", headers=headers).status_code == 200
    assert raw_client.get("/portfolio/positions/summary", headers=headers).status_code == 200


def test_viewer_gets_403_running_optimization(raw_client):
    owner_token, viewer_token = _invite_as_viewer_and_get_scoped_token(
        raw_client, "opt-owner@example.com", "opt-viewer@example.com"
    )
    account_id = _get_auto_provisioned_account(raw_client, owner_token)

    response = raw_client.post(
        "/optimization/run",
        json={"portfolio_id": account_id},
        headers={"Authorization": f"Bearer {viewer_token}"},
    )
    assert response.status_code == 403


def test_viewer_gets_403_running_performance_evaluation(raw_client):
    _, viewer_token = _invite_as_viewer_and_get_scoped_token(
        raw_client, "perf-owner@example.com", "perf-viewer@example.com"
    )

    response = raw_client.post("/performance/run_now", headers={"Authorization": f"Bearer {viewer_token}"})
    assert response.status_code == 403


def test_viewer_gets_403_running_weekly_report(raw_client):
    _, viewer_token = _invite_as_viewer_and_get_scoped_token(
        raw_client, "report-owner@example.com", "report-viewer@example.com"
    )

    response = raw_client.post("/reports/run_now", headers={"Authorization": f"Bearer {viewer_token}"})
    assert response.status_code == 403


def test_viewer_gets_403_running_daily_intelligence(raw_client):
    _, viewer_token = _invite_as_viewer_and_get_scoped_token(
        raw_client, "intel-owner@example.com", "intel-viewer@example.com"
    )

    response = raw_client.post("/intelligence/run_now", headers={"Authorization": f"Bearer {viewer_token}"})
    assert response.status_code == 403


def test_viewer_gets_403_running_alert_notifications(raw_client):
    _, viewer_token = _invite_as_viewer_and_get_scoped_token(
        raw_client, "alert-owner@example.com", "alert-viewer@example.com"
    )

    response = raw_client.post("/alerts/run_now", headers={"Authorization": f"Bearer {viewer_token}"})
    assert response.status_code == 403


def test_viewer_gets_403_running_price_ingestion(raw_client):
    _, viewer_token = _invite_as_viewer_and_get_scoped_token(
        raw_client, "livedata-owner@example.com", "livedata-viewer@example.com"
    )

    response = raw_client.post(
        "/live_data/run_ingestion", json={"symbols": []}, headers={"Authorization": f"Bearer {viewer_token}"}
    )
    assert response.status_code == 403


def test_viewer_can_still_read_live_data_status(raw_client):
    _, viewer_token = _invite_as_viewer_and_get_scoped_token(
        raw_client, "livedata-read-owner@example.com", "livedata-read-viewer@example.com"
    )

    response = raw_client.get("/live_data/status", headers={"Authorization": f"Bearer {viewer_token}"})
    assert response.status_code == 200


def test_viewer_gets_403_building_a_model_portfolio(raw_client):
    """POST /model_portfolio/build persists InvestorProfile via
    profile_crud.upsert_profile — an org-scoped write missed in the first two
    enforcement passes."""
    _, viewer_token = _invite_as_viewer_and_get_scoped_token(
        raw_client, "modelportfolio-owner@example.com", "modelportfolio-viewer@example.com"
    )

    response = raw_client.post(
        "/model_portfolio/build",
        json={
            "investment_amount": 10000,
            "time_horizon": "long",
            "risk_tolerance": "moderate",
            "return_expectation": "balanced",
        },
        headers={"Authorization": f"Bearer {viewer_token}"},
    )
    assert response.status_code == 403


def test_viewer_gets_403_ingesting_price_history(raw_client):
    """POST /market_data/price_history/ingest writes shared PriceHistory —
    had no org scoping at all before this fix, so it also had no role check."""
    _, viewer_token = _invite_as_viewer_and_get_scoped_token(
        raw_client, "pricehistory-owner@example.com", "pricehistory-viewer@example.com"
    )

    csv_content = "symbol,date,close\nAAPL,2026-01-05,150.0\n"
    response = raw_client.post(
        "/market_data/price_history/ingest",
        files={"file": ("prices.csv", csv_content, "text/csv")},
        headers={"Authorization": f"Bearer {viewer_token}"},
    )
    assert response.status_code == 403


def test_viewer_gets_403_running_a_backtest(raw_client):
    """POST /backtesting/run persists shared BacktestResult rows — same
    missing-org-scoping gap as price history ingest."""
    _, viewer_token = _invite_as_viewer_and_get_scoped_token(
        raw_client, "backtest-owner@example.com", "backtest-viewer@example.com"
    )

    response = raw_client.post(
        "/backtesting/run",
        json={"symbols": ["AAPL"]},
        headers={"Authorization": f"Bearer {viewer_token}"},
    )
    assert response.status_code == 403


def test_owner_writes_still_work(raw_client):
    """Sanity check that require_write_access doesn't over-block a real writer role."""
    owner_token, _ = _invite_as_viewer_and_get_scoped_token(
        raw_client, "owner-writes@example.com", "owner-writes-viewer@example.com"
    )
    account_id = _get_auto_provisioned_account(raw_client, owner_token)

    response = raw_client.post(
        "/portfolio/trades",
        json={
            "account_id": account_id,
            "symbol": "AAPL",
            "trade_type": "BUY",
            "quantity": 1,
            "price": 100.0,
            "fee": 0,
            "trade_date": "2026-01-05T00:00:00",
        },
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    assert response.status_code == 201
