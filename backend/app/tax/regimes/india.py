"""India (listed equity shares, STT paid).

What's implemented:
- FIFO lots (the same ledger as the US).
- Holding period: long-term when held for MORE than 12 months (s.2(42A)
  for listed equity), so a lot sold on the 12-month anniversary of purchase
  is still short-term.
- No wash-sale rule.
- Financial year April–March; tax year 2026 = FY 2026-27.
- Headline STCG / LTCG rates and LTCG exemption for indicative tax estimates
  (not a full computation: no set-off, carry-forward, STT, surcharge, or
  31 Jan 2018 cost grandfathering).

Not yet: Schedule 112A export, mutual funds / unlisted shares, full set-off.
"""

import calendar
from datetime import date, datetime

from app.tax.regimes.base import RatePeriod

# Rates for listed equity on which STT is paid. Reviewed from Finance (No. 2)
# Act 2024 headlines — always labeled "indicative" in the UI.
RATE_PERIODS: tuple[RatePeriod, ...] = (
    RatePeriod(
        effective_from=date(2018, 4, 1),
        short_term_rate=0.15,
        long_term_rate=0.10,
        long_term_exemption=100_000.0,
        notes=("LTCG on listed equity taxable again (s.112A), with cost grandfathered to the 31 Jan 2018 price.",),
    ),
    RatePeriod(
        effective_from=date(2024, 7, 23),
        short_term_rate=0.20,
        long_term_rate=0.125,
        long_term_exemption=125_000.0,
        notes=(
            "Finance (No. 2) Act 2024: STCG u/s 111A 20%, LTCG u/s 112A 12.5%, "
            "annual LTCG exemption ₹1.25 lakh (listed equity, STT paid).",
        ),
    ),
)


def _add_months(day: date, months: int) -> date:
    month_index = day.month - 1 + months
    year, month = day.year + month_index // 12, month_index % 12 + 1
    return date(year, month, min(day.day, calendar.monthrange(year, month)[1]))


def rate_period_for(sold_on: date) -> RatePeriod:
    """The rate period in force on the sale date (latest effective_from ≤ sold_on)."""
    applicable = [p for p in RATE_PERIODS if p.effective_from <= sold_on]
    return applicable[-1] if applicable else RATE_PERIODS[0]


class IndiaTaxRegime:
    code = "IN"
    lot_method = "fifo"
    has_wash_sales = False
    engine_version = "in-v1-fifo-12m-rates"
    short_term_label = "STCG"
    long_term_label = "LTCG"
    rate_periods = RATE_PERIODS
    disclaimer = (
        "Indicative capital gains and tax for listed equity (STT paid) — for your records and CA only. "
        "Not a tax computation or filing. Does not apply set-off, carry-forward, surcharge, cess, "
        "STT, or 31 Jan 2018 cost grandfathering. Schedule 112A is not generated."
    )
    csv_disclaimer = (
        "# Indicative capital gains (FIFO, listed equity) for your CA; not a tax computation or a "
        "Schedule 112A statement. Tax amounts, if shown elsewhere, ignore set-off and grandfathering."
    )

    def classify_term(self, acquired: date, sold: date) -> str:
        acquired_day = acquired.date() if isinstance(acquired, datetime) else acquired
        sold_day = sold.date() if isinstance(sold, datetime) else sold
        return "LT" if sold_day > _add_months(acquired_day, 12) else "ST"

    def tax_year_bounds(self, year: int) -> tuple[date, date]:
        return date(year, 4, 1), date(year + 1, 4, 1)

    def tax_year_label(self, year: int) -> str:
        return f"FY {year}-{str(year + 1)[-2:]}"

    def indicative_tax(self, short_term_gain: float, long_term_gain: float, year: int) -> dict:
        """Rough tax on net positive STCG / LTCG for the year using headline rates.
        LTCG exemption applies only to positive LTCG; losses are not set off."""
        # Use rates as of the last day of the FY (conservative / current regime).
        end_inclusive = date(year + 1, 3, 31)
        period = rate_period_for(end_inclusive)
        st_rate = period.short_term_rate or 0.0
        lt_rate = period.long_term_rate or 0.0
        exemption = period.long_term_exemption or 0.0

        st_taxable = max(0.0, short_term_gain)
        lt_positive = max(0.0, long_term_gain)
        lt_taxable = max(0.0, lt_positive - exemption)

        st_tax = st_taxable * st_rate
        lt_tax = lt_taxable * lt_rate
        return {
            "short_term_rate": st_rate,
            "long_term_rate": lt_rate,
            "long_term_exemption": exemption,
            "short_term_tax": round(st_tax, 2),
            "long_term_tax": round(lt_tax, 2),
            "total_tax": round(st_tax + lt_tax, 2),
            "notes": list(period.notes),
        }
