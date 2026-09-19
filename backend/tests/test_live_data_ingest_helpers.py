from datetime import date

from app.live_data.ingest_helpers import build_ingest_csv, compute_missing_days, summarize_ingestion


def test_build_ingest_csv_only_includes_symbol_date_close():
    rows = [
        {"symbol": "AAPL", "date": date(2026, 9, 11), "close": 150.25, "open": 149.0, "volume": 1000},
        {"symbol": "AAPL", "date": date(2026, 9, 14), "close": 152.5, "open": 151.0, "volume": 2000},
    ]

    csv_text = build_ingest_csv(rows)

    lines = csv_text.strip().splitlines()
    assert lines[0] == "symbol,date,close"
    assert lines[1] == "AAPL,2026-09-11,150.25"
    assert lines[2] == "AAPL,2026-09-14,152.5"
    assert "open" not in csv_text
    assert "volume" not in csv_text


def test_compute_missing_days_uses_business_days_for_equities():
    # 2026-09-11 is a Friday, 2026-09-15 the following Tuesday — the weekend and
    # Monday the 14th are missing business days.
    dates = [date(2026, 9, 11), date(2026, 9, 15)]

    missing = compute_missing_days("AAPL", dates)

    assert date(2026, 9, 14) in missing
    assert date(2026, 9, 12) not in missing  # Saturday is not a business day at all, not "missing"
    assert date(2026, 9, 13) not in missing  # Sunday, same reasoning


def test_compute_missing_days_uses_calendar_days_for_continuously_traded_symbols():
    dates = [date(2026, 9, 11), date(2026, 9, 14)]  # Friday -> Monday, with a real weekend gap

    missing = compute_missing_days("BTC-USD", dates)

    assert date(2026, 9, 12) in missing
    assert date(2026, 9, 13) in missing


def test_compute_missing_days_with_fewer_than_two_dates_is_empty():
    assert compute_missing_days("AAPL", []) == []
    assert compute_missing_days("AAPL", [date(2026, 9, 11)]) == []


def test_compute_missing_days_with_no_gaps_is_empty():
    dates = [date(2026, 9, 14), date(2026, 9, 15), date(2026, 9, 16)]

    assert compute_missing_days("AAPL", dates) == []


def test_summarize_ingestion_reports_range_and_missing_days():
    rows = [
        {"date": date(2026, 9, 11), "close": 150.0},
        {"date": date(2026, 9, 15), "close": 152.0},
    ]

    summary = summarize_ingestion("AAPL", rows)

    assert summary["symbol"] == "AAPL"
    assert summary["days_ingested"] == 2
    assert summary["earliest_date"] == "2026-09-11"
    assert summary["latest_date"] == "2026-09-15"
    assert summary["missing_day_count"] == 1
    assert "2026-09-14" in summary["missing_days"]


def test_summarize_ingestion_with_no_rows():
    summary = summarize_ingestion("AAPL", [])

    assert summary["days_ingested"] == 0
    assert summary["earliest_date"] is None
    assert summary["latest_date"] is None
    assert summary["missing_days"] == []
