from datetime import date, datetime, timezone

import pytest

from app.live_data.ingest_helpers import compute_missing_days
from app.markets.calendars import CALENDARS, calendar_for, fiscal_year_label, fiscal_year_start
from app.performance.benchmark import default_benchmark_symbol

NSE = CALENDARS["XNSE"]
NYSE = CALENDARS["XNYS"]


def test_each_market_uses_its_exchange_calendar(market):
    market("US")
    assert calendar_for() is NYSE
    market("IN")
    assert calendar_for() is NSE
    assert CALENDARS["XBOM"] is NSE  # BSE shares NSE's holidays


@pytest.mark.parametrize(
    "day,expected",
    [
        (date(2026, 1, 26), False),  # Republic Day
        (date(2026, 1, 15), False),  # Maharashtra municipal elections (added closure)
        (date(2026, 3, 3), False),  # Holi
        (date(2026, 11, 10), False),  # Diwali Balipratipada
        (date(2026, 11, 8), True),  # Sunday Muhurat trading session
        (date(2025, 2, 1), True),  # Saturday Union Budget session
        (date(2026, 11, 7), False),  # ordinary Saturday
        (date(2026, 11, 5), True),  # ordinary Thursday
        (date(2027, 1, 26), True),  # 2027 not published yet -> weekdays only
    ],
)
def test_nse_trading_days(day, expected):
    assert NSE.is_trading_day(day) is expected


def test_nyse_trading_days():
    assert NYSE.is_trading_day(date(2026, 11, 26)) is False  # Thanksgiving
    assert NYSE.is_trading_day(date(2025, 1, 9)) is False  # national day of mourning
    assert NYSE.is_trading_day(date(2027, 6, 18)) is False  # Juneteenth observed
    assert NYSE.is_trading_day(date(2026, 1, 26)) is True  # Republic Day is an Indian holiday only


def test_sessions_and_previous_session():
    assert NSE.sessions(date(2026, 1, 23), date(2026, 1, 28)) == [date(2026, 1, 23), date(2026, 1, 27), date(2026, 1, 28)]
    assert NSE.previous_session(date(2026, 1, 27)) == date(2026, 1, 23)  # skips the weekend and Republic Day


def test_last_complete_session_respects_each_exchanges_close():
    # 10:30 UTC = 16:00 IST (after NSE's 15:30 close) and 05:30 New York (before NYSE's open).
    now = datetime(2026, 11, 5, 10, 30, tzinfo=timezone.utc)
    assert NSE.last_complete_session(now) == date(2026, 11, 5)
    assert NYSE.last_complete_session(now) == date(2026, 11, 4)
    # 09:00 UTC = 14:30 IST: today's NSE session isn't over yet.
    assert NSE.last_complete_session(datetime(2026, 11, 5, 9, 0, tzinfo=timezone.utc)) == date(2026, 11, 4)
    # Before the open on the day after Republic Day: the last session is the Friday before.
    assert NSE.last_complete_session(datetime(2026, 1, 27, 2, 0, tzinfo=timezone.utc)) == date(2026, 1, 23)


def test_financial_years(market):
    market("US")
    assert fiscal_year_start(date(2026, 2, 1)) == 2026
    assert fiscal_year_label(date(2026, 2, 1)) == "2026"
    market("IN")
    assert fiscal_year_start(date(2026, 4, 1)) == 2026
    assert fiscal_year_start(date(2027, 3, 31)) == 2026
    assert fiscal_year_label(date(2026, 11, 5)) == "FY 2026-27"
    assert fiscal_year_label(date(2026, 3, 31)) == "FY 2025-26"
    assert fiscal_year_label(date(2099, 6, 1)) == "FY 2099-00"


def test_exchange_holidays_are_not_reported_as_missing_days(market):
    # 2026-01-23 (Fri) .. 2026-01-28 (Wed) with the 27th genuinely missing.
    present = [date(2026, 1, 23), date(2026, 1, 28)]
    market("IN")
    assert compute_missing_days("NSE:TCS", present) == [date(2026, 1, 27)]  # 26th is Republic Day
    market("US")
    assert compute_missing_days("AAPL", present) == [date(2026, 1, 26), date(2026, 1, 27)]
    # Continuously traded symbols still expect every calendar day.
    assert compute_missing_days("BTC-USD", [date(2026, 1, 23), date(2026, 1, 25)]) == [date(2026, 1, 24)]


def test_benchmark_defaults_to_the_market(market):
    market("US")
    assert default_benchmark_symbol() == "SPY"
    market("IN")
    assert default_benchmark_symbol() == "NIFTY50"
