"""Trading calendars and financial years, per market.

`calendar_for()` returns the deployment market's exchange calendar
(MarketProfile.calendar): NYSE for the US, NSE (shared by BSE) for India.
Used wherever "which days should have a price" matters, e.g. Data
Validation's missing-day check, so an exchange holiday isn't reported as a
data gap.
"""

import logging
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from app.markets import holidays
from app.markets.registry import get_market

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ExchangeCalendar:
    code: str  # ISO 10383 MIC
    name: str
    timezone: str
    open: time  # regular session open, exchange local time
    close: time  # regular session close, exchange local time
    holidays: frozenset[date]
    special_sessions: frozenset[date]  # weekend days that traded
    known_through: int  # last year with published holiday data

    def is_trading_day(self, day: date) -> bool:
        if day in self.special_sessions:
            return True
        if day.weekday() >= 5:
            return False
        if day.year > self.known_through:
            # No published calendar yet: weekdays only (refresh app.markets.holidays).
            return True
        return day not in self.holidays

    def sessions(self, start: date, end: date) -> list[date]:
        """Every trading day from `start` to `end`, inclusive."""
        days, day = [], start
        while day <= end:
            if self.is_trading_day(day):
                days.append(day)
            day += timedelta(days=1)
        return days

    def previous_session(self, day: date) -> date:
        day -= timedelta(days=1)
        while not self.is_trading_day(day):
            day -= timedelta(days=1)
        return day

    def is_open(self, now: datetime | None = None) -> bool:
        """Inside the regular session right now (trading day, open <= t < close)."""
        local = (now or datetime.now(timezone.utc)).astimezone(ZoneInfo(self.timezone))
        return self.is_trading_day(local.date()) and self.open <= local.time() < self.close

    def last_complete_session(self, now: datetime | None = None) -> date:
        """The most recent session whose close has passed: the day an EOD
        price should exist for."""
        local = (now or datetime.now(timezone.utc)).astimezone(ZoneInfo(self.timezone))
        today = local.date()
        if self.is_trading_day(today) and local.time() >= self.close:
            return today
        return self.previous_session(today)


CALENDARS: dict[str, ExchangeCalendar] = {
    "XNYS": ExchangeCalendar(
        code="XNYS", name="New York Stock Exchange", timezone="America/New_York", open=time(9, 30), close=time(16, 0),
        holidays=holidays.NYSE_HOLIDAYS, special_sessions=holidays.NYSE_SPECIAL_SESSIONS,
        known_through=holidays.KNOWN_THROUGH["XNYS"],
    ),
    "XNSE": ExchangeCalendar(
        code="XNSE", name="National Stock Exchange of India", timezone="Asia/Kolkata", open=time(9, 15), close=time(15, 30),
        holidays=holidays.NSE_HOLIDAYS, special_sessions=holidays.NSE_SPECIAL_SESSIONS,
        known_through=holidays.KNOWN_THROUGH["XNSE"],
    ),
}
CALENDARS["XBOM"] = CALENDARS["XNSE"]  # BSE closes on the same days as NSE


def calendar_for(code: str | None = None) -> ExchangeCalendar:
    """The named calendar, or the deployment market's."""
    return CALENDARS[code or get_market().calendar]


def fiscal_year_start(day: date, start_month: int | None = None) -> int:
    """The calendar year the financial year containing `day` starts in:
    2026 for any 2026 date on the US calendar year; on India's April–March
    year, 2026 for 2026-04-01 .. 2027-03-31."""
    month = start_month or get_market().fiscal_year_start_month
    return day.year if day.month >= month else day.year - 1


def fiscal_year_label(day: date, start_month: int | None = None) -> str:
    """"2026" (calendar year) or "FY 2026-27" (Indian financial year),
    matching the frontend's fiscalYearLabel."""
    month = start_month or get_market().fiscal_year_start_month
    start = fiscal_year_start(day, month)
    if month == 1:
        return str(start)
    return f"FY {start}-{str(start + 1)[-2:]}"
