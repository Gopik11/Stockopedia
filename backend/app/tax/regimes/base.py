"""The tax rules a market's lot engine and tax endpoints follow.

The lot ledger itself (app.tax.lots: FIFO matching, fee handling, proceeds
and cost basis) is market-neutral. What differs by country is captured
here: how a holding period is classified, whether wash-sale rules exist,
which dates make up a tax year, and the disclaimer every figure carries.
"""

from dataclasses import dataclass, field
from datetime import date
from typing import Protocol


@dataclass(frozen=True)
class RatePeriod:
    """Headline capital-gains rates in force from `effective_from`. Amounts
    stay None until they're implemented and reviewed (India: Phase 1);
    nothing computes tax from them yet."""

    effective_from: date
    short_term_rate: float | None = None
    long_term_rate: float | None = None
    long_term_exemption: float | None = None  # per financial year, in the market's currency
    notes: tuple[str, ...] = field(default_factory=tuple)


class TaxRegime(Protocol):
    code: str
    lot_method: str  # "fifo"
    has_wash_sales: bool
    engine_version: str  # stamped on every LotClose this regime produces
    short_term_label: str  # "Short-term" / "STCG"
    long_term_label: str
    disclaimer: str
    csv_disclaimer: str

    def classify_term(self, acquired: date, sold: date) -> str:
        """"ST" or "LT" for a lot held from `acquired` to `sold`."""
        ...

    def tax_year_bounds(self, year: int) -> tuple[date, date]:
        """[start, end) of tax year `year`: a calendar year in the US, the
        financial year starting 1 April `year` in India."""
        ...

    def tax_year_label(self, year: int) -> str: ...
