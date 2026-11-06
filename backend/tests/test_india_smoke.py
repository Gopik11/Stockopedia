"""Smoke test for a deployment booted with MARKET=IN (CI runs it that way; see
.github/workflows/ci.yml). Unlike the rest of the suite it never switches
markets per test: it checks what the app does when India is the default
from startup. Skipped in the ordinary (US) run."""

import pytest

from app.core.config import settings
from app.main import background_jobs

pytestmark = pytest.mark.skipif(settings.MARKET.upper() != "IN", reason="run with MARKET=IN")


def test_india_boots_as_india(raw_client):
    body = raw_client.get("/market").json()
    assert (body["code"], body["currency"], body["benchmark"]["symbol"]) == ("IN", "INR", "NIFTY50")
    assert body["features"]["research"] is False


def test_only_tracking_jobs_start():
    assert {name for name, _ in background_jobs()} == {"weekly_report", "alert_notifications"}


def test_signup_to_tax_on_india(client):
    account = client.get("/portfolio/accounts").json()[0]
    assert account["base_currency"] == "INR"

    symbols = {t["symbol"] for t in client.get("/live_data/status").json()["tickers"]}
    assert "NSE:RELIANCE" in symbols and "AAPL" not in symbols

    assert client.get("/stock-signals/latest").status_code == 403
    assert client.get("/tax/regime").json()["code"] == "IN"
