from datetime import date

from app.live_data.validation import fetch_and_validate_via_api, validate_price_rows


def test_validate_price_rows_with_clean_data_is_valid():
    rows = [
        {"date": date(2026, 9, 11), "close": 150.0},
        {"date": date(2026, 9, 14), "close": 151.5},
    ]

    report = validate_price_rows("AAPL", rows)

    assert report["is_valid"] is True
    assert report["errors"] == []
    assert report["row_count"] == 2
    assert report["earliest_date"] == "2026-09-11"
    assert report["latest_date"] == "2026-09-14"


def test_validate_price_rows_flags_negative_price():
    rows = [{"date": date(2026, 9, 11), "close": -5.0}]

    report = validate_price_rows("AAPL", rows)

    assert report["is_valid"] is False
    assert any("negative close price" in error for error in report["errors"])


def test_validate_price_rows_flags_zero_price():
    rows = [{"date": date(2026, 9, 11), "close": 0.0}]

    report = validate_price_rows("AAPL", rows)

    assert report["is_valid"] is False
    assert any("zero close price" in error for error in report["errors"])


def test_validate_price_rows_flags_missing_close():
    rows = [{"date": date(2026, 9, 11), "close": None}]

    report = validate_price_rows("AAPL", rows)

    assert report["is_valid"] is False
    assert any("missing its close price" in error for error in report["errors"])


def test_validate_price_rows_flags_missing_date():
    rows = [{"date": None, "close": 150.0}]

    report = validate_price_rows("AAPL", rows)

    assert report["is_valid"] is False
    assert any("missing its date" in error for error in report["errors"])


def test_validate_price_rows_reports_missing_business_days():
    rows = [{"date": date(2026, 9, 11), "close": 150.0}, {"date": date(2026, 9, 15), "close": 151.0}]

    report = validate_price_rows("AAPL", rows)

    assert report["is_valid"] is True  # a data gap isn't an error, just reported
    assert report["missing_day_count"] == 1
    assert "2026-09-14" in report["missing_days"]


def test_validate_price_rows_with_no_rows():
    report = validate_price_rows("AAPL", [])

    assert report["row_count"] == 0
    assert report["earliest_date"] is None
    assert report["is_valid"] is True  # no data isn't itself invalid data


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
    def __init__(self, payload) -> None:
        self._payload = payload

    def get(self, path: str, params=None) -> DummyResponse:
        return DummyResponse(200, self._payload)


def test_fetch_and_validate_via_api_parses_the_price_history_response():
    payload = {
        "symbol": "AAPL",
        "points": [
            {"price_date": "2026-09-11", "close_price": 150.0},
            {"price_date": "2026-09-14", "close_price": 151.5},
        ],
    }
    session = FakeSession(payload)

    report = fetch_and_validate_via_api(session, "AAPL")

    assert report["symbol"] == "AAPL"
    assert report["row_count"] == 2
    assert report["is_valid"] is True


def test_fetch_and_validate_via_api_with_empty_points():
    session = FakeSession({"symbol": "AAPL", "points": []})

    report = fetch_and_validate_via_api(session, "AAPL")

    assert report["row_count"] == 0
    assert report["is_valid"] is True
