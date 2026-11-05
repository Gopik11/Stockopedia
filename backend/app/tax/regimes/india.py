"""India (listed equity shares, STT paid) — Phase 0 skeleton.

What's implemented:
- FIFO lots (the same ledger as the US).
- Holding period: long-term when held for MORE than 12 months (s.2(42A)
  for listed equity), so a lot sold on the 12-month anniversary of purchase
  is still short-term.
- No wash-sale rule.
- Financial year April–March; tax year 2026 = FY 2026-27.

Not yet (Phase 1): tax amounts, the LTCG annual exemption, the 31 Jan 2018
grandfathering of cost for pre-2018 holdings, set-off and carry-forward of
losses, Schedule 112A output, and other asset classes (mutual funds,
unlisted shares). RATE_PERIODS records where the rules changed, without
amounts, so Phase 1 fills in reviewed figures rather than a new structure.
"""

import calendar
from datetime import date, datetime

from app.tax.regimes.base import RatePeriod

RATE_PERIODS: tuple[RatePeriod, ...] = (
    RatePeriod(
        effective_from=date(2018, 4, 1),
        notes=("LTCG on listed equity taxable again (s.112A), with cost grandfathered to the 31 Jan 2018 price.",),
    ),
    RatePeriod(
        effective_from=date(2024, 7, 23),
        notes=("Finance (No. 2) Act 2024 changed the STCG (s.111A) and LTCG (s.112A) rates and the exemption.",),
    ),
)


def _add_months(day: date, months: int) -> date:
    month_index = day.month - 1 + months
    year, month = day.year + month_index // 12, month_index % 12 + 1
    return date(year, month, min(day.day, calendar.monthrange(year, month)[1]))


class IndiaTaxRegime:
    code = "IN"
    lot_method = "fifo"
    has_wash_sales = False
    engine_version = "in-v1-fifo-12m"
    short_term_label = "STCG"
    long_term_label = "LTCG"
    rate_periods = RATE_PERIODS
    disclaimer = (
        "Indicative capital gains for your records and your CA — not a tax computation or filing. Tax amounts, "
        "the LTCG exemption, grandfathering and Schedule 112A arrive in a later release."
    )
    csv_disclaimer = (
        "# Indicative capital gains (FIFO, listed equity) for your CA; not a tax computation or a "
        "Schedule 112A statement."
    )

    def classify_term(self, acquired: date, sold: date) -> str:
        acquired_day = acquired.date() if isinstance(acquired, datetime) else acquired
        sold_day = sold.date() if isinstance(sold, datetime) else sold
        return "LT" if sold_day > _add_months(acquired_day, 12) else "ST"

    def tax_year_bounds(self, year: int) -> tuple[date, date]:
        return date(year, 4, 1), date(year + 1, 4, 1)

    def tax_year_label(self, year: int) -> str:
        return f"FY {year}-{str(year + 1)[-2:]}"
