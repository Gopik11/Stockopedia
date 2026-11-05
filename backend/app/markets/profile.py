from dataclasses import asdict, dataclass, field


@dataclass(frozen=True)
class Benchmark:
    symbol: str  # the provider's symbol for the index proxy
    label: str  # what users see


@dataclass(frozen=True)
class MarketProfile:
    """Everything market-specific a deployment needs. Values are product
    facts for that market, not per-user preferences: a deployment serves
    exactly one market."""

    code: str  # "US", "IN"
    name: str
    brand_name: str
    currency: str  # ISO 4217
    locale: str  # BCP 47, drives number/date formatting in the frontend
    timezone: str  # IANA
    fiscal_year_start_month: int  # 1 = January, 4 = April
    benchmark: Benchmark
    exchanges: tuple[str, ...]
    calendar: str  # exchange calendar key (ISO 10383 MIC), see app.markets.calendars
    tax_regime: str  # key into app.tax.regimes
    payments: str  # "manual" until a payment provider is integrated
    # Which features may exist on this deployment at all. Entitlements
    # intersect these with the plan's features, so a feature off here stays
    # off for every org regardless of plan.
    features: dict[str, bool] = field(default_factory=dict)
    disclaimer: str = ""
    # Key into app.markets.data.PROVIDERS: where core EOD prices come from.
    eod_provider: str = "yahoo"

    def public_dict(self) -> dict:
        """What GET /market returns to the frontend."""
        data = asdict(self)
        data["exchanges"] = list(self.exchanges)
        data.pop("eod_provider")  # an implementation detail, not for the UI
        return data
