from datetime import date

from app.core.exceptions import ExternalServiceError
from app.live_data.ingest_runner import MAX_ATTEMPTS, run_ingestion_for_all, run_ingestion_for_symbol


class DummyResponse:
    def __init__(self, status_code: int, payload) -> None:
        self.status_code = status_code
        self._payload = payload

    def json(self):
        return self._payload

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")


class FakeSession:
    def __init__(self, responses=None, fail_times: int = 0) -> None:
        self.posted_csv: list[tuple[str, str, str]] = []
        self._responses = responses or []
        self._fail_times = fail_times
        self._calls = 0

    def post_csv(self, path: str, filename: str, csv_content: str) -> DummyResponse:
        self.posted_csv.append((path, filename, csv_content))
        self._calls += 1
        if self._calls <= self._fail_times:
            raise ConnectionError("simulated network failure")
        if self._responses:
            return self._responses.pop(0)
        return DummyResponse(200, {"total_rows": 1, "successful": 1, "failed": 0, "errors": []})


SAMPLE_ROWS = [
    {"symbol": "AAPL", "date": date(2026, 9, 11), "open": 149.0, "high": 151.0, "low": 148.0, "close": 150.0, "volume": 1000},
    {"symbol": "AAPL", "date": date(2026, 9, 14), "open": 150.5, "high": 152.0, "low": 149.5, "close": 151.5, "volume": 1200},
]


def test_run_ingestion_for_symbol_posts_the_correct_csv_and_summarizes(monkeypatch):
    monkeypatch.setattr("app.live_data.fetch_market_data.fetch_ohlcv", lambda symbol, range_="1y": SAMPLE_ROWS)
    session = FakeSession()

    summary = run_ingestion_for_symbol(session, "AAPL")

    assert len(session.posted_csv) == 1
    path, filename, csv_content = session.posted_csv[0]
    assert path == "/market_data/price_history/ingest"
    assert filename == "AAPL.csv"
    assert "symbol,date,open,high,low,close,volume" in csv_content
    assert "AAPL,2026-09-11,149.0,151.0,148.0,150.0,1000" in csv_content

    assert summary["symbol"] == "AAPL"
    assert summary["days_ingested"] == 2
    assert summary["successful"] == 1
    assert summary["failed"] == 0


def test_run_ingestion_for_symbol_with_no_fetched_rows(monkeypatch):
    monkeypatch.setattr("app.live_data.fetch_market_data.fetch_ohlcv", lambda symbol, range_="1y": [])
    session = FakeSession()

    summary = run_ingestion_for_symbol(session, "AAPL")

    assert summary["days_ingested"] == 0
    assert session.posted_csv == []
    assert "No rows fetched" in summary["errors"]


def test_run_ingestion_for_symbol_retries_and_eventually_succeeds(monkeypatch):
    monkeypatch.setattr("app.live_data.fetch_market_data.fetch_ohlcv", lambda symbol, range_="1y": SAMPLE_ROWS)
    monkeypatch.setattr("app.live_data.ingest_runner.time.sleep", lambda seconds: None)
    session = FakeSession(fail_times=1)  # fails once, succeeds on the retry

    summary = run_ingestion_for_symbol(session, "AAPL")

    assert summary["successful"] == 1
    assert len(session.posted_csv) == 2  # one failed attempt, one that succeeded


def test_run_ingestion_for_symbol_gives_up_after_max_attempts(monkeypatch):
    monkeypatch.setattr("app.live_data.fetch_market_data.fetch_ohlcv", lambda symbol, range_="1y": SAMPLE_ROWS)
    monkeypatch.setattr("app.live_data.ingest_runner.time.sleep", lambda seconds: None)
    session = FakeSession(fail_times=MAX_ATTEMPTS)

    summary = run_ingestion_for_symbol(session, "AAPL")

    assert summary["successful"] == 0
    assert summary["days_ingested"] == 0
    assert len(session.posted_csv) == MAX_ATTEMPTS
    assert "Failed after" in summary["errors"][0]


def test_run_ingestion_for_symbol_surfaces_fetch_failures(monkeypatch):
    def _raise(symbol, range_="1y"):
        raise ExternalServiceError("Yahoo is down")

    monkeypatch.setattr("app.live_data.fetch_market_data.fetch_ohlcv", _raise)
    monkeypatch.setattr("app.live_data.ingest_runner.time.sleep", lambda seconds: None)
    session = FakeSession()

    summary = run_ingestion_for_symbol(session, "AAPL")

    assert summary["successful"] == 0
    assert session.posted_csv == []


def test_run_ingestion_for_all_processes_every_symbol(monkeypatch):
    monkeypatch.setattr("app.live_data.fetch_market_data.fetch_ohlcv", lambda symbol, range_="1y": SAMPLE_ROWS)
    monkeypatch.setattr("app.live_data.ingest_runner.time.sleep", lambda seconds: None)
    session = FakeSession(responses=[
        DummyResponse(200, {"total_rows": 2, "successful": 2, "failed": 0, "errors": []}),
        DummyResponse(200, {"total_rows": 2, "successful": 2, "failed": 0, "errors": []}),
    ])

    summaries = run_ingestion_for_all(session, ["AAPL", "MSFT"])

    assert [s["symbol"] for s in summaries] == ["AAPL", "MSFT"]
    assert all(s["successful"] == 2 for s in summaries)
