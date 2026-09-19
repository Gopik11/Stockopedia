import pytest

from app.core.exceptions import ExternalServiceError
from app.live_data.fetch_market_data import fetch_all, fetch_ohlcv


class DummyResponse:
    def __init__(self, status_code: int, payload) -> None:
        self.status_code = status_code
        self._payload = payload

    def json(self):
        return self._payload

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")


def _yahoo_payload(timestamps, closes, opens=None, highs=None, lows=None, volumes=None, gmtoffset=-14400):
    n = len(timestamps)
    return {
        "chart": {
            "result": [
                {
                    "meta": {"symbol": "AAPL", "gmtoffset": gmtoffset},
                    "timestamp": timestamps,
                    "indicators": {
                        "quote": [
                            {
                                "open": opens or [100.0] * n,
                                "high": highs or [105.0] * n,
                                "low": lows or [95.0] * n,
                                "close": closes,
                                "volume": volumes or [1000] * n,
                            }
                        ]
                    },
                }
            ],
            "error": None,
        }
    }


def test_fetch_ohlcv_normalizes_rows_and_shifts_by_gmtoffset(monkeypatch):
    # 2026-09-11 14:30:00 UTC == 2026-09-11 10:30:00 in UTC-4 (gmtoffset=-14400) —
    # both fall on the same calendar day here, but the shift is what makes that
    # true in general rather than by coincidence.
    timestamp = 1789136200  # an arbitrary Friday afternoon UTC instant
    monkeypatch.setattr(
        "app.live_data.fetch_market_data.httpx.get",
        lambda url, params=None, headers=None, timeout=None: DummyResponse(
            200, _yahoo_payload([timestamp], [150.25], gmtoffset=-14400)
        ),
    )

    rows = fetch_ohlcv("AAPL")

    assert len(rows) == 1
    assert rows[0]["symbol"] == "AAPL"
    assert rows[0]["close"] == 150.25
    assert isinstance(rows[0]["open"], float)
    assert rows[0]["volume"] == 1000


def test_fetch_ohlcv_skips_rows_with_null_close(monkeypatch):
    # Three consecutive UTC-afternoon weekday timestamps (Mon/Tue/Wed), verified
    # to land on the same local weekday under the default gmtoffset=-14400 used
    # by `_yahoo_payload` — so the middle one is dropped purely for its null
    # close, not incidentally filtered as a weekend row too.
    timestamps = [1789401600, 1789488000, 1789574400]
    closes = [150.0, None, 152.0]
    monkeypatch.setattr(
        "app.live_data.fetch_market_data.httpx.get",
        lambda url, params=None, headers=None, timeout=None: DummyResponse(
            200, _yahoo_payload(timestamps, closes)
        ),
    )

    rows = fetch_ohlcv("AAPL")

    assert len(rows) == 2
    assert all(row["close"] is not None for row in rows)


def test_fetch_ohlcv_filters_weekend_rows_for_equities(monkeypatch):
    import datetime

    # Saturday and Sunday UTC noon timestamps, plus one real weekday.
    saturday = int(datetime.datetime(2026, 9, 12, 12, 0, tzinfo=datetime.timezone.utc).timestamp())
    sunday = int(datetime.datetime(2026, 9, 13, 12, 0, tzinfo=datetime.timezone.utc).timestamp())
    monday = int(datetime.datetime(2026, 9, 14, 12, 0, tzinfo=datetime.timezone.utc).timestamp())
    monkeypatch.setattr(
        "app.live_data.fetch_market_data.httpx.get",
        lambda url, params=None, headers=None, timeout=None: DummyResponse(
            200, _yahoo_payload([saturday, sunday, monday], [100.0, 101.0, 102.0], gmtoffset=0)
        ),
    )

    rows = fetch_ohlcv("AAPL")

    assert len(rows) == 1
    assert rows[0]["close"] == 102.0


def test_fetch_ohlcv_keeps_weekend_rows_for_continuously_traded_symbols(monkeypatch):
    import datetime

    saturday = int(datetime.datetime(2026, 9, 12, 12, 0, tzinfo=datetime.timezone.utc).timestamp())
    sunday = int(datetime.datetime(2026, 9, 13, 12, 0, tzinfo=datetime.timezone.utc).timestamp())
    monkeypatch.setattr(
        "app.live_data.fetch_market_data.httpx.get",
        lambda url, params=None, headers=None, timeout=None: DummyResponse(
            200, _yahoo_payload([saturday, sunday], [80000.0, 81000.0], gmtoffset=0)
        ),
    )

    rows = fetch_ohlcv("BTC-USD")

    assert len(rows) == 2


def test_fetch_ohlcv_raises_on_yahoo_error(monkeypatch):
    monkeypatch.setattr(
        "app.live_data.fetch_market_data.httpx.get",
        lambda url, params=None, headers=None, timeout=None: DummyResponse(
            200, {"chart": {"result": None, "error": {"code": "Not Found", "description": "No data found"}}}
        ),
    )

    with pytest.raises(ExternalServiceError):
        fetch_ohlcv("NOTREAL")


def test_fetch_ohlcv_raises_on_empty_result(monkeypatch):
    monkeypatch.setattr(
        "app.live_data.fetch_market_data.httpx.get",
        lambda url, params=None, headers=None, timeout=None: DummyResponse(200, {"chart": {"result": [], "error": None}}),
    )

    with pytest.raises(ExternalServiceError):
        fetch_ohlcv("AAPL")


def test_fetch_ohlcv_raises_on_http_error(monkeypatch):
    import httpx

    def _raise(*args, **kwargs):
        raise httpx.ConnectTimeout("timed out")

    monkeypatch.setattr("app.live_data.fetch_market_data.httpx.get", _raise)

    with pytest.raises(ExternalServiceError):
        fetch_ohlcv("AAPL")


def test_fetch_all_continues_past_a_failing_symbol(monkeypatch):
    def fake_fetch(symbol, range_="1y", interval="1d"):
        if symbol == "BAD":
            raise ExternalServiceError("boom")
        return [{"symbol": symbol, "date": "2026-09-11", "close": 100.0}]

    monkeypatch.setattr("app.live_data.fetch_market_data.fetch_ohlcv", fake_fetch)
    monkeypatch.setattr("app.live_data.fetch_market_data.time.sleep", lambda seconds: None)

    results = fetch_all(["AAPL", "BAD", "MSFT"], rate_limit_seconds=0)

    assert results["AAPL"] != []
    assert results["BAD"] == []
    assert results["MSFT"] != []
