from app.markets.registry import get_market
from app.tax.regimes.base import RatePeriod, TaxRegime
from app.tax.regimes.india import IndiaTaxRegime
from app.tax.regimes.us import USTaxRegime

REGIMES: dict[str, TaxRegime] = {"US": USTaxRegime(), "IN": IndiaTaxRegime()}


def get_regime() -> TaxRegime:
    """The tax regime of this deployment's market (MarketProfile.tax_regime)."""
    return REGIMES[get_market().tax_regime]


__all__ = ["REGIMES", "RatePeriod", "TaxRegime", "get_regime"]
