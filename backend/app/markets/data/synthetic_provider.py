"""EOD adapter for the deterministic fictional India dataset."""
from datetime import date, timedelta

from app.markets.calendars import CALENDARS
from app.markets.data.base import EodRow
from app.markets.data.synthetic import generate_companies, generate_prices

class SyntheticEodProvider:
    name = "synthetic"
    test_only = True
    rate_limit_seconds = 0.0

    def fetch_eod(self, symbol: str, range_: str = "1y") -> list[EodRow]:
        company = next((c for c in generate_companies(20) if c["symbol"] == symbol.upper()), None)
        if company is None:
            return []
        days = {"1mo": 31, "3mo": 92, "6mo": 183, "1y": 366,
                "2y": 732, "5y": 1830, "max": 1830}.get(range_, 366)
        end = CALENDARS["XNSE"].last_complete_session()
        start = end - timedelta(days=days)
        return [
            {"symbol": row["symbol"], "date": date.fromisoformat(row["date"]),
             "open": row["open"], "high": row["high"], "low": row["low"],
             "close": row["close"], "volume": row["volume"]}
            for row in generate_prices(company, start, end)
        ]
