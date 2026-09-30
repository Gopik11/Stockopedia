from datetime import date, datetime, timezone

import fakeredis
import pytest

from app.db.models.hidden_gem import HiddenGem, HiddenGemScan
from app.hidden_gems import router as hidden_gems_router
from app.hidden_gems import scheduler
from app.stock_signals import pipeline as stock_signals_pipeline
from tests.test_stock_signals_router import _grant_labs, _org_id_from_token, _platform_admin_headers
from tests.test_write_role_enforcement import _invite_as_viewer_and_get_scoped_token

SCAN_DATE = date(2026, 10, 3)
SPEC_KEYS = [
    "ticker", "company_name", "exchange", "sector", "industry", "market_cap_category",
    "hidden_gem_score", "scores", "key_drivers", "risk_notes",
]


@pytest.fixture(autouse=True)
def fake_redis(monkeypatch):
    from app.market_data import cache

    client = fakeredis.FakeRedis(decode_responses=True)
    monkeypatch.setattr(cache, "redis_client", client)
    yield client


def _seed(db_session, scan_date: date = SCAN_DATE, status: str = "complete") -> HiddenGemScan:
    scan = HiddenGemScan(
        scan_date=scan_date, frequency="weekly", universe_size=6, finalists=5,
        started_at=datetime(2026, 10, 3, 14, 0, tzinfo=timezone.utc),
        finished_at=datetime(2026, 10, 3, 15, 10, tzinfo=timezone.utc),
        engine_version="hidden-gems-v1", status=status,
    )
    db_session.add(scan)
    db_session.flush()
    specs = [
        # ticker, sector, industry, cap, score, F, R, delta, finalist
        ("SEMI1", "Technology", "Semiconductors", "small", 82.0, 8.5, 6.0, 0.2, True),
        ("SEMI2", "Technology", "Semiconductors", "mid", 71.0, 6.0, 4.0, -0.1, True),
        ("BIO1", "Healthcare", "Biotechnology", "small", 65.0, 7.5, 5.5, None, True),
        ("OIL1", "Energy", "Oil & Gas E&P", "mid", 58.0, 5.0, 7.0, 0.4, True),
        ("BANK1", "Financial Services", "Banks - Regional", "large", 44.0, 4.0, 8.0, 0.0, True),
        ("NOPE", "Technology", "Software", "small", 90.0, 9.0, 9.0, 0.5, False),
    ]
    for rank, (ticker, sector, industry, cap, score, f, r, delta, finalist) in enumerate(specs, start=1):
        db_session.add(
            HiddenGem(
                scan_id=scan.id, rank=rank, ticker=ticker, company_name=f"{ticker} Inc.", exchange="NASDAQ",
                sector=sector, industry=industry, market_cap=1e9, market_cap_category=cap,
                hidden_gem_score=score, label="Moderate hidden gem candidate",
                score_f=f, score_g=6.0, score_v=6.0, score_m=6.0, score_s=6.0, score_n=6.0, score_i=6.0, score_r=r,
                company_sentiment=0.3 if finalist else None, sentiment_delta=delta, is_finalist=finalist,
                key_drivers=["Revenue 3Y CAGR 34.0% — top 6% of scanned stocks"], risk_notes=["Beta 1.80 (high volatility)"],
                assumptions=[], inputs={},
            )
        )
    db_session.commit()
    return scan


def _labs(client, db_session):
    _grant_labs(db_session, _org_id_from_token(client.auth_token))


def test_mini_workspace_is_refused(client):
    assert client.get("/hidden-gems/latest").status_code == 403
    assert client.get("/hidden-gems/facets").status_code == 403


def test_latest_returns_the_requested_shape_from_finalists_only(client, db_session):
    _labs(client, db_session)
    _seed(db_session)

    body = client.get("/hidden-gems/latest").json()

    assert body["universe"] == "US equities (NYSE + NASDAQ + AMEX)"
    assert body["scan_frequency"] == "weekly"
    assert body["scan_timestamp"].startswith("2026-10-03T15:10")
    assert "not investment advice" in body["disclaimer"]
    assert "LLM" in body["sentiment_source"]
    tickers = [gem["ticker"] for gem in body["hidden_gems"]]
    assert tickers == ["SEMI1", "SEMI2", "BIO1", "OIL1", "BANK1"]  # NOPE is not a finalist
    first = body["hidden_gems"][0]
    assert all(key in first for key in SPEC_KEYS)
    assert set(first["scores"]) == {"F", "G", "V", "M", "S", "N", "I", "R"}


@pytest.mark.parametrize(
    "query, expected",
    [
        ("sector=Technology", ["SEMI1", "SEMI2"]),
        ("industry=Biotechnology", ["BIO1"]),
        ("cap=small", ["SEMI1", "BIO1"]),
        ("min_score=60", ["SEMI1", "SEMI2", "BIO1"]),
        ("min_F=7&min_R=5", ["SEMI1", "BIO1"]),  # strong fundamentals, moderate risk
        ("improving_sentiment=true", ["SEMI1", "OIL1"]),
        ("sort=R&limit=2", ["BANK1", "OIL1"]),
    ],
)
def test_filters(client, db_session, query, expected):
    _labs(client, db_session)
    _seed(db_session)
    body = client.get(f"/hidden-gems/latest?{query}").json()
    assert [gem["ticker"] for gem in body["hidden_gems"]] == expected


def test_a_running_or_failed_scan_never_replaces_the_latest_complete_one(client, db_session):
    _labs(client, db_session)
    _seed(db_session)
    _seed(db_session, scan_date=date(2026, 10, 10), status="failed")
    body = client.get("/hidden-gems/latest").json()
    assert body["scan_date"] == "2026-10-03"


def test_empty_state_before_the_first_scan(client, db_session):
    _labs(client, db_session)
    body = client.get("/hidden-gems/latest").json()
    assert body["hidden_gems"] == [] and body["scan_date"] is None and body["matched"] == 0


def test_facets_cover_finalists(client, db_session):
    _labs(client, db_session)
    _seed(db_session)
    body = client.get("/hidden-gems/facets").json()
    assert {f["name"]: f["count"] for f in body["sectors"]} == {
        "Energy": 1, "Financial Services": 1, "Healthcare": 1, "Technology": 2,
    }
    assert {f["name"] for f in body["market_cap_categories"]} == {"small", "mid", "large"}


def test_viewer_can_read(raw_client, db_session):
    owner_token, viewer_token = _invite_as_viewer_and_get_scoped_token(
        raw_client, "gems-owner@example.com", "gems-viewer@example.com"
    )
    _grant_labs(db_session, _org_id_from_token(owner_token))
    _seed(db_session)
    headers = {"Authorization": f"Bearer {viewer_token}"}
    assert raw_client.get("/hidden-gems/latest", headers=headers).status_code == 200
    assert raw_client.post("/hidden-gems/run", headers=headers).status_code == 403


def test_enterprise_owner_cannot_start_a_scan_or_read_status(client, db_session):
    _labs(client, db_session)
    assert client.post("/hidden-gems/run").status_code == 403
    assert client.get("/hidden-gems/status").status_code == 403


def test_superadmin_starts_a_scan_and_conflicts_are_refused(raw_client, db_session, monkeypatch):
    headers = _platform_admin_headers(db_session, "gems-superadmin@example.com")
    started: list[int] = []
    monkeypatch.setattr(scheduler, "run_job", lambda limit: started.append(limit))

    assert raw_client.post("/hidden-gems/run", headers=headers).status_code == 202
    assert started == [0]

    token = scheduler.RUN_LOCK.acquire()
    assert raw_client.post("/hidden-gems/run", headers=headers).status_code == 409
    # And a manual Stock Signals run is refused while a scan runs.
    assert raw_client.post("/stock-signals/run", headers=headers).status_code == 409
    scheduler.RUN_LOCK.release(token)

    stock_signals_pipeline.acquire_run_lock()
    response = raw_client.post("/hidden-gems/run", headers=headers)
    assert response.status_code == 409
    assert "Stock Signals" in response.json()["detail"]


def test_superadmin_status(raw_client, db_session):
    headers = _platform_admin_headers(db_session, "gems-status-admin@example.com")
    empty = raw_client.get("/hidden-gems/status", headers=headers).json()
    assert empty["last_scan_date"] is None and empty["run_in_progress"] is False

    _seed(db_session)
    body = raw_client.get("/hidden-gems/status", headers=headers).json()
    assert body["last_scan_date"] == "2026-10-03"
    assert body["last_scan_status"] == "complete"
    assert (body["universe_size"], body["finalists"]) == (6, 5)


def test_router_module_exposes_the_disclaimer():
    assert "backtest" in hidden_gems_router.DISCLAIMER
