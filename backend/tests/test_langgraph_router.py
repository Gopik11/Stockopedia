"""LangGraph analysis endpoints: off by default; when enabled they require a
workspace user, plan + market research gating, account ownership, and never
leak errors or let callers pick graph memory keys."""

import pytest

from app.ai.graphs import router as graphs
from app.core.config import settings
from app.main import app
from tests.conftest import make_authenticated_client, org_id_of
from tests.test_stock_signals_router import _grant_labs


def test_graphs_are_not_mounted_by_default():
    assert settings.ENABLE_LANGGRAPH_GRAPHS is False
    assert not any(getattr(route, "path", "").startswith("/ai/graphs") for route in app.routes)


@pytest.fixture(scope="module", autouse=True)
def mounted():
    """Mount the router as a deployment with ENABLE_LANGGRAPH_GRAPHS=true would."""
    if not any(getattr(route, "path", "").startswith("/ai/graphs") for route in app.routes):
        app.include_router(graphs.router)
    yield


class FakeGraph:
    def __init__(self, result=None, error=None):
        self.result, self.error, self.calls = result or {}, error, []

    def invoke(self, initial, config):
        self.calls.append((initial, config))
        if self.error:
            raise self.error
        return {**initial, **self.result}


@pytest.fixture
def lab_client(client, db_session):
    _grant_labs(db_session, org_id_of(client))
    return client


def test_endpoints_require_sign_in(raw_client):
    for path, body in (("/ai/graphs/holdings-analysis", {"symbol": "AAPL"}), ("/ai/graphs/hidden-gems", {}), ("/ai/graphs/weekly-report", {"account_id": 1})):
        assert raw_client.post(path, json=body).status_code == 401


def test_research_graphs_need_the_lab_plan_and_market_research(client, lab_client, market, monkeypatch):
    fake = FakeGraph({"plain_english_summary": "ok"})
    monkeypatch.setattr(graphs, "holdings_analysis_graph", fake)
    market("US")
    mini = make_authenticated_client("mini-graphs@example.com")
    assert mini.post("/ai/graphs/holdings-analysis", json={"symbol": "AAPL"}).status_code == 403
    assert lab_client.post("/ai/graphs/holdings-analysis", json={"symbol": "aapl"}).status_code == 200

    market("IN")  # research off for the India market
    assert lab_client.post("/ai/graphs/holdings-analysis", json={"symbol": "NSE:TCS"}).status_code == 403
    assert lab_client.post("/ai/graphs/hidden-gems", json={}).status_code == 403


def test_holdings_analysis_returns_the_regime_details(lab_client, market, monkeypatch):
    market("US")
    details = {"label": "momentum", "volatility_state": "low-vol"}
    monkeypatch.setattr(graphs, "holdings_analysis_graph", FakeGraph({"plain_english_summary": "ok", "regime_details": details}))
    assert lab_client.post("/ai/graphs/holdings-analysis", json={"symbol": "AAPL"}).json()["regime_details"] == details


def test_graph_memory_is_keyed_by_workspace_not_by_the_caller(lab_client, market, monkeypatch):
    market("US")
    fake = FakeGraph({"plain_english_summary": "ok"})
    monkeypatch.setattr(graphs, "holdings_analysis_graph", fake)
    lab_client.post("/ai/graphs/holdings-analysis", json={"symbol": "aapl", "thread_id": "attacker-chosen"})
    _initial, config = fake.calls[0]
    assert config["configurable"]["thread_id"] == f"{org_id_of(lab_client)}:holdings:AAPL"


def test_weekly_report_only_for_accounts_in_the_callers_workspace(client, second_client, monkeypatch):
    monkeypatch.setattr(graphs, "weekly_report_graph", FakeGraph({"narrative": "n"}))
    mine = client.post("/portfolio/accounts", json={"name": "Mine"}).json()["id"]
    assert client.post("/ai/graphs/weekly-report", json={"account_id": mine}).status_code == 200
    assert second_client.post("/ai/graphs/weekly-report", json={"account_id": mine}).status_code == 404


def test_failures_return_a_generic_message(lab_client, market, monkeypatch):
    market("US")
    monkeypatch.setattr(graphs, "holdings_analysis_graph", FakeGraph(error=RuntimeError("db password=hunter2 leaked")))
    response = lab_client.post("/ai/graphs/holdings-analysis", json={"symbol": "AAPL"})
    assert response.status_code == 502
    assert "hunter2" not in response.text and "could not be completed" in response.text


def test_graph_endpoints_do_not_block_the_event_loop():
    import inspect

    for endpoint in (graphs.run_holdings_analysis, graphs.run_hidden_gems, graphs.run_weekly_report):
        assert not inspect.iscoroutinefunction(endpoint)  # FastAPI runs plain defs in worker threads
