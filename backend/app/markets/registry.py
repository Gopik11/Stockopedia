from functools import lru_cache

from app.core.config import settings
from app.markets.profile import Benchmark, MarketProfile

# Market-level feature flags. A flag off for a market stays off for every org
# on that deployment, whatever its plan (see app.entitlements.resolve).
#   research      Stock Signals, Hidden Gems, forecast rankings/ratings
#   broker_import live broker sync (Alpaca is US-only)
#   mutual_funds  mutual funds / SIPs (India, Phase 2 — off until built)
#   cas_import    NSDL/CDSL CAS statement import (India, Phase 1 — off until built)

US = MarketProfile(
    code="US",
    name="United States",
    brand_name="StockNova",
    currency="USD",
    locale="en-US",
    timezone="America/New_York",
    fiscal_year_start_month=1,
    benchmark=Benchmark(symbol="SPY", label="S&P 500 (SPY)"),
    exchanges=("NYSE", "NASDAQ", "NYSE American"),
    calendar="XNYS",
    tax_regime="US",
    payments="manual",
    features={"research": True, "broker_import": True, "mutual_funds": False, "cas_import": False},
    disclaimer="Analytics and research scores only — not investment advice.",
)

IN = MarketProfile(
    code="IN",
    name="India",
    brand_name="StockNova India",
    currency="INR",
    locale="en-IN",
    timezone="Asia/Kolkata",
    fiscal_year_start_month=4,
    benchmark=Benchmark(symbol="NIFTY50", label="NIFTY 50"),
    exchanges=("NSE", "BSE"),
    calendar="XNSE",
    tax_regime="IN",
    payments="manual",
    # Research stays off until a SEBI path exists (Research Analyst
    # registration, a registered partner, or counsel-approved scope):
    # publishing ratings or recommendations to Indian retail investors needs
    # registration. Broker sync: Alpaca doesn't serve Indian markets.
    features={"research": False, "broker_import": False, "mutual_funds": False, "cas_import": False},
    disclaimer=(
        "StockNova India is a portfolio tracking and tax tool. It is not registered with SEBI as a "
        "Research Analyst or Investment Adviser, and nothing here is a recommendation to buy, sell or hold "
        "any security."
    ),
    # A licensed NSE/BSE vendor (redistribution rights) or, on staging, a CSV
    # loader: registered in app.markets.data when they land (Phase 0 PR 7).
    eod_provider="nse_bse_eod",
)

MARKETS: dict[str, MarketProfile] = {profile.code: profile for profile in (US, IN)}


@lru_cache
def get_market() -> MarketProfile:
    """The market this deployment serves, from settings.MARKET (default US)."""
    code = (settings.MARKET or "US").strip().upper()
    try:
        return MARKETS[code]
    except KeyError:
        raise RuntimeError(f"Unknown MARKET '{settings.MARKET}'; expected one of {sorted(MARKETS)}") from None
