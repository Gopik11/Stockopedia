from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

# --- Volatility forecasting ---


class VolatilityForecastRequest(BaseModel):
    prices: list[float] = Field(min_length=25)
    horizon: int = Field(default=5, ge=1, le=30)
    ewma_lambda: float = Field(default=0.94, gt=0, lt=1)
    rolling_window: int = Field(default=20, ge=5)
    spike_threshold_multiplier: float = Field(default=1.5, gt=1)


class GarchFitResult(BaseModel):
    omega: float
    alpha: float
    beta: float
    persistence: float


class EgarchFitResult(BaseModel):
    omega: float
    alpha: float
    gamma: float
    beta: float


class VolatilityForecastResponse(BaseModel):
    ewma_series: list[float]
    ewma_current: float
    rolling_series: list[float]
    garch: GarchFitResult
    garch_forecast: list[float]
    egarch: EgarchFitResult
    egarch_forecast: list[float]
    spike_warning: bool
    spike_message: str | None = None


# --- Regime detection ---


class RegimeRequest(BaseModel):
    prices: list[float] = Field(min_length=30)
    window: int = Field(default=20, ge=5)
    history_step: int = Field(default=5, ge=1)


class RegimeClassification(BaseModel):
    label: str
    volatility: float
    volatility_ratio: float
    trend: float
    cumulative_return: float
    drawdown: float
    autocorrelation: float


class RegimeHistoryPoint(BaseModel):
    index: int
    label: str
    volatility: float
    volatility_ratio: float
    trend: float
    cumulative_return: float
    drawdown: float
    autocorrelation: float


class MarkovSwitchingResult(BaseModel):
    current_state: str
    state_series: list[str]
    transition_matrix: list[list[float]]
    persistence: dict[str, float]


class KalmanTrendResult(BaseModel):
    level: list[float]
    trend: list[float]
    direction: str
    current_level: float
    current_trend: float


class RegimeResponse(BaseModel):
    current_regime: RegimeClassification
    regime_history: list[RegimeHistoryPoint]
    markov_switching: MarkovSwitchingResult
    kalman_trend: KalmanTrendResult


# --- Factor forecasting ---


class FactorForecastRequest(BaseModel):
    instrument_returns: dict[str, list[float]] = Field(min_length=1)
    factor_returns: dict[str, list[float]] = Field(min_length=1)
    rolling_window: int = Field(default=20, ge=5)
    horizon: int = Field(default=5, ge=1, le=30)
    pca_components: int = Field(default=3, ge=1, le=10)


class BetaDriftResult(BaseModel):
    symbol: str
    factor: str
    current_beta: float
    slope_per_period: float
    forecast: list[float]
    drift_score: float
    drift_warning: bool


class PCAResult(BaseModel):
    symbols: list[str]
    components: list[str]
    loadings: list[list[float]]
    explained_variance_ratio: list[float]
    scores: list[list[float]]


class FactorForecastResponse(BaseModel):
    beta_drift: list[BetaDriftResult]
    pca: PCAResult


# --- Correlation spike & stress propagation ---


class StressRequest(BaseModel):
    returns_by_symbol: dict[str, list[float]] = Field(min_length=2)
    weights: dict[str, float] = Field(min_length=1)
    shock_symbol: str
    shock_pct: float = -0.10
    rolling_window: int = Field(default=20, ge=5)
    horizon: int = Field(default=5, ge=1, le=30)
    spike_threshold: float = Field(default=0.8, gt=0, le=1)


class CorrelationSpikeForecast(BaseModel):
    symbol_a: str
    symbol_b: str
    current_correlation: float
    slope_per_period: float
    forecast: list[float]
    will_spike: bool
    periods_to_spike: int | None = None


class StressPropagationResult(BaseModel):
    shock_symbol: str
    shock_pct: float
    position_impacts: dict[str, float]
    portfolio_impact_pct: float


class StressResponse(BaseModel):
    correlation_forecasts: list[CorrelationSpikeForecast]
    stress_propagation: StressPropagationResult


class SectorRotationRequest(BaseModel):
    returns_by_symbol: dict[str, list[float]] = Field(min_length=1)
    weights: dict[str, float] = Field(min_length=1)
    # Real sector per symbol (see app.model_portfolio.screening's classification) —
    # caller-supplied, same data-source-agnostic pattern as returns_by_symbol/weights
    # above, so this works for both "my holdings" and manually pasted data.
    sector_by_symbol: dict[str, str] = Field(min_length=1)
    shock_sector: str
    shock_pct: float = -0.10


class SectorRotationResult(BaseModel):
    shock_sector: str
    shock_pct: float
    position_impacts: dict[str, float]
    sector_impacts: dict[str, float]
    portfolio_impact_pct: float


# --- ML signal engine ---


class MLSignalRequest(BaseModel):
    prices: list[float] = Field(min_length=30)
    model_type: Literal["random_forest", "gradient_boosting"] = "gradient_boosting"
    anomaly_contamination: float = Field(default=0.05, gt=0, lt=0.5)


class MLSignalResponse(BaseModel):
    model_type: str
    probability_up: float
    probability_down: float
    train_accuracy: float
    feature_importances: dict[str, float]
    short_term_volatility_forecast: float
    anomaly_detected: bool
    num_anomalies_in_history: int
    anomaly_indices: list[int]


# --- Predictive portfolio risk ---


class PortfolioRiskForecastRequest(BaseModel):
    returns_by_symbol: dict[str, list[float]] = Field(min_length=1)
    weights: dict[str, float] = Field(min_length=1)
    factor_returns: dict[str, list[float]] | None = None
    rolling_window: int = Field(default=20, ge=5)
    horizon_days: int = Field(default=20, ge=1, le=252)
    num_simulations: int = Field(default=2000, ge=100, le=20000)
    ewma_lambda: float = Field(default=0.94, gt=0, lt=1)


class PortfolioRiskForecastResponse(BaseModel):
    symbols: list[str]
    forward_volatility: dict[str, float]
    expected_correlation: list[list[float]]
    forward_portfolio_volatility: float
    expected_drawdown: float
    worst_case_drawdown_95pct: float
    forward_factor_exposures: dict[str, dict[str, float]] | None = None


# --- Real portfolio data (for the predictive pages' "use my holdings" mode) ---


class PortfolioDataResponse(BaseModel):
    symbols: list[str]
    prices_by_symbol: dict[str, list[float]]
    dates_by_symbol: dict[str, list[str]]
    returns_by_symbol: dict[str, list[float]]
    factor_returns: dict[str, list[float]]
    weights: dict[str, float]
    skipped_symbols: list[str]
    min_history_length: int
    # Real classified sector per symbol (see app.model_portfolio.screening) —
    # a symbol simply isn't a key here if it has no real sector classification
    # yet, never a fabricated "Unclassified" placeholder.
    sector_by_symbol: dict[str, str]


# --- Actionable insight engine ---


class BetaDriftWarningInput(BaseModel):
    symbol: str
    factor: str
    drift_score: float


class CorrelationSpikeWarningInput(BaseModel):
    symbol_a: str
    symbol_b: str


class PredictiveInsightsRequest(BaseModel):
    volatility_spike_warning: bool = False
    volatility_spike_message: str | None = None
    regime_label: str | None = None
    beta_drift_warnings: list[BetaDriftWarningInput] = Field(default_factory=list)
    correlation_spike_warnings: list[CorrelationSpikeWarningInput] = Field(default_factory=list)
    probability_up: float | None = None
    probability_down: float | None = None
    expected_drawdown: float | None = None
    concentrated_symbol: str | None = None
    concentrated_weight: float | None = None


class PredictiveInsightsResponse(BaseModel):
    insights: list[str]
    generated_at: datetime
