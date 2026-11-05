"""United States: exactly the rules app.tax applied before regimes existed.

Short-term = held one year (365 days) or less; wash-sale *candidates* within
sale date +/- 30 days (app.tax.wash_sale); calendar tax year.
"""

from datetime import date, timedelta

from app.tax.wash_sale import ENGINE_VERSION

ONE_YEAR = timedelta(days=365)


class USTaxRegime:
    code = "US"
    lot_method = "fifo"
    has_wash_sales = True
    engine_version = ENGINE_VERSION
    short_term_label = "Short-term"
    long_term_label = "Long-term"
    disclaimer = (
        "Candidate flags for your CPA. Not a determination under IRC Section 1091. Not a Form 1099-B — your "
        "broker's own tax documents govern."
    )
    csv_disclaimer = (
        "# Not an official 1099-B; your broker's tax form governs. Candidate "
        "flags for your CPA, not a determination under IRC Section 1091."
    )

    def classify_term(self, acquired: date, sold: date) -> str:
        return "ST" if (sold - acquired) <= ONE_YEAR else "LT"

    def tax_year_bounds(self, year: int) -> tuple[date, date]:
        return date(year, 1, 1), date(year + 1, 1, 1)

    def tax_year_label(self, year: int) -> str:
        return str(year)
