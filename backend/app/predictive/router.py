import uuid

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.markets.gating import market_allows, require_market_feature
from app.auth.dependencies import get_current_org_id, get_current_user
from app.core.exceptions import ForbiddenError
from app.db.models.organization import Organization
from app.db.models.user import User
from app.entitlements import resolve as resolve_entitlements
from app.db.models.instrument import Instrument
from app.db.session import get_db
from app.market_data.portfolio_series import MIN_HISTORY_LENGTH, build_portfolio_return_series
from app.portfolio import crud
from app.portfolio.service import require_account
from app.predictive import factor_forecast, ml_signals, portfolio_risk_forecast, regime_detection
from app.predictive import stress_propagation as stress_propagation_module
from app.predictive import volatility_forecast
from app.predictive.forecast import service as forecast_service
from app.predictive.schemas import (
    BetaDriftResult,
    CorrelationSpikeForecast,
    EgarchFitResult,
    FactorForecastRequest,
    FactorForecastResponse,
    ForecastBlock,
    HorizonScore,
    GarchFitResult,
    KalmanTrendResult,
    MarkovSwitchingResult,
    MLSignalRequest,
    MLSignalResponse,
    PCAResult,
    PortfolioDataResponse,
    PortfolioRiskForecastRequest,
    PortfolioRiskForecastResponse,
    RegimeClassification,
    RegimeHistoryPoint,
    RegimeRequest,
    RegimeResponse,
    SectorRotationRequest,
    SectorRotationResult,
    StressPropagationResult,
    StressRequest,
    StressResponse,
    UniverseScore,
    VolatilityForecastRequest,
    VolatilityForecastResponse,
)
from app.predictive.utils import returns_from_prices

router = APIRouter(prefix="/predict", tags=["predictive"], dependencies=[Depends(get_current_user)])


@router.get("/portfolio_data/{account_id}", response_model=PortfolioDataResponse)
def get_portfolio_data(
    account_id: int, db: Session = Depends(get_db), org_id: uuid.UUID = Depends(get_current_org_id)
) -> PortfolioDataResponse:
    """Real, ingested-price-history-backed return series for an account's held
    positions. Lets the six predictive pages below default to "my actual
    holdings" instead of requiring the user to hand-paste a return series —
    the same aligned real data `intelligence.pipeline.DailyIntelligencePipeline`
    generates daily signals from. Manual paste remains available on every page
    for a symbol not currently held."""
    require_account(db, account_id, org_id)
    positions = crud.list_positions(db, account_id)
    series = build_portfolio_return_series(db, positions)

    sector_rows = db.execute(
        select(Instrument.symbol, Instrument.sector).where(
            Instrument.symbol.in_(series.symbols), Instrument.sector.is_not(None)
        )
    ).all()
    sector_by_symbol = {symbol: sector for symbol, sector in sector_rows}

    research = {}
    if market_allows("research"):
        # Research scores ride along for the Holdings research card; a market
        # without research gets the price/return series only.
        held = [position.instrument.symbol for position in positions if position.quantity]
        scores = forecast_service.scores_for(db, held)
        research = {
            "forecasts_by_symbol": {symbol: [HorizonScore(**s) for s in rows] for symbol, rows in scores.items()},
            "forecast": ForecastBlock(**forecast_service.forecast_block(db)),
            "weak_share_by_horizon": forecast_service.weak_share_by_horizon(scores, series.weights),
        }

    return PortfolioDataResponse(
        **research,
        symbols=series.symbols,
        prices_by_symbol=series.prices_by_symbol,
        dates_by_symbol=series.dates_by_symbol,
        returns_by_symbol=series.returns_by_symbol,
        factor_returns=series.factor_returns,
        weights=series.weights,
        skipped_symbols=series.skipped_symbols,
        min_history_length=MIN_HISTORY_LENGTH,
        sector_by_symbol=sector_by_symbol,
    )


@router.post("/volatility", response_model=VolatilityForecastResponse)
def predict_volatility(payload: VolatilityForecastRequest) -> VolatilityForecastResponse:
    returns = returns_from_prices(payload.prices).tolist()

    ewma_series = volatility_forecast.ewma_volatility(returns, payload.ewma_lambda)
    rolling_series = volatility_forecast.rolling_realized_volatility(returns, payload.rolling_window)

    garch_fit = volatility_forecast.fit_garch(returns)
    garch_forecast = volatility_forecast.forecast_garch(returns, garch_fit, payload.horizon)

    egarch_fit = volatility_forecast.fit_egarch(returns)
    egarch_forecast = volatility_forecast.forecast_egarch(returns, egarch_fit, payload.horizon)

    spike, message = volatility_forecast.detect_volatility_spike(rolling_series, payload.spike_threshold_multiplier)

    return VolatilityForecastResponse(
        ewma_series=ewma_series,
        ewma_current=ewma_series[-1],
        rolling_series=rolling_series,
        garch=GarchFitResult(
            omega=garch_fit["omega"],
            alpha=garch_fit["alpha"],
            beta=garch_fit["beta"],
            persistence=garch_fit["alpha"] + garch_fit["beta"],
        ),
        garch_forecast=garch_forecast,
        egarch=EgarchFitResult(
            omega=egarch_fit["omega"], alpha=egarch_fit["alpha"], gamma=egarch_fit["gamma"], beta=egarch_fit["beta"]
        ),
        egarch_forecast=egarch_forecast,
        spike_warning=spike,
        spike_message=message,
    )


@router.post("/regime", response_model=RegimeResponse)
def predict_regime(payload: RegimeRequest) -> RegimeResponse:
    current = regime_detection.classify_regime(payload.prices, payload.window)
    history = regime_detection.regime_history(payload.prices, payload.window, payload.history_step)
    markov = regime_detection.two_state_markov_switching(payload.prices, max(payload.window // 2, 5))
    kalman = regime_detection.kalman_trend(payload.prices)

    return RegimeResponse(
        current_regime=RegimeClassification(**current),
        regime_history=[RegimeHistoryPoint(**h) for h in history],
        markov_switching=MarkovSwitchingResult(**markov),
        kalman_trend=KalmanTrendResult(**kalman),
    )


@router.post("/factors", response_model=FactorForecastResponse)
def predict_factors(payload: FactorForecastRequest) -> FactorForecastResponse:
    beta_drift_results = []
    for symbol, inst_returns in payload.instrument_returns.items():
        for factor_name, fac_returns in payload.factor_returns.items():
            betas = factor_forecast.rolling_betas(inst_returns, fac_returns, payload.rolling_window)
            drift = factor_forecast.forecast_beta_drift(betas, payload.horizon)
            beta_drift_results.append(BetaDriftResult(symbol=symbol, factor=factor_name, **drift))

    pca_result = factor_forecast.pca_factors(payload.instrument_returns, payload.pca_components)

    return FactorForecastResponse(beta_drift=beta_drift_results, pca=PCAResult(**pca_result))


@router.post("/stress", response_model=StressResponse)
def predict_stress(payload: StressRequest) -> StressResponse:
    symbols = list(payload.returns_by_symbol.keys())
    correlation_forecasts = []
    for i in range(len(symbols)):
        for j in range(i + 1, len(symbols)):
            symbol_a, symbol_b = symbols[i], symbols[j]
            rolling = stress_propagation_module.rolling_correlation(
                payload.returns_by_symbol[symbol_a], payload.returns_by_symbol[symbol_b], payload.rolling_window
            )
            forecast = stress_propagation_module.predict_correlation_spike(
                rolling, payload.horizon, payload.spike_threshold
            )
            correlation_forecasts.append(CorrelationSpikeForecast(symbol_a=symbol_a, symbol_b=symbol_b, **forecast))

    stress_result = stress_propagation_module.stress_propagation(
        payload.shock_symbol, payload.shock_pct, payload.returns_by_symbol, payload.weights
    )

    return StressResponse(
        correlation_forecasts=correlation_forecasts,
        stress_propagation=StressPropagationResult(**stress_result),
    )


@router.post("/stress/sector-rotation", response_model=SectorRotationResult)
def predict_sector_rotation(payload: SectorRotationRequest) -> SectorRotationResult:
    result = stress_propagation_module.sector_rotation_shock(
        payload.shock_sector, payload.shock_pct, payload.returns_by_symbol, payload.weights, payload.sector_by_symbol
    )
    return SectorRotationResult(**result)


@router.post("/signals", response_model=MLSignalResponse, dependencies=[Depends(require_market_feature("research"))])
def predict_signals(
    payload: MLSignalRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    org_id: uuid.UUID = Depends(get_current_org_id),
) -> MLSignalResponse:
    """With `symbol`: the stored walk-forward research score (read, never
    refit). With `prices` only: the legacy per-request model, flagged
    `legacy_unvalidated`. `universe` (Enterprise Lab) adds the ranked
    cross-section."""
    response = MLSignalResponse()
    if payload.symbol or payload.universe:
        response.forecast = ForecastBlock(**forecast_service.forecast_block(db, payload.symbol))
    if payload.universe:
        org = db.get(Organization, org_id)
        ent = resolve_entitlements(db, org, user_id=current_user.id) if org else None
        if ent is None or not ent.access or not ent.features.get("labs"):
            raise ForbiddenError("The cross-sectional universe requires the 'labs' entitlement (Enterprise Lab)")
        response.universe = [UniverseScore(**row) for row in forecast_service.universe_ranking(db, payload.horizon)]
    if payload.prices:
        direction = ml_signals.train_and_predict_direction(payload.prices, payload.model_type)
        anomalies = ml_signals.detect_anomalies(payload.prices, payload.anomaly_contamination)
        returns = returns_from_prices(payload.prices).tolist()
        ewma_series = volatility_forecast.ewma_volatility(returns)
        response.model_type = direction["model_type"]
        response.probability_up = direction["probability_up"]
        response.probability_down = direction["probability_down"]
        response.train_accuracy = direction["train_accuracy"]
        response.feature_importances = direction["feature_importances"]
        response.short_term_volatility_forecast = ewma_series[-1]
        response.anomaly_detected = anomalies["is_latest_anomaly"]
        response.num_anomalies_in_history = anomalies["num_anomalies"]
        response.anomaly_indices = anomalies["anomaly_indices"]
        response.legacy_unvalidated = True
    return response


@router.post("/portfolio_risk", response_model=PortfolioRiskForecastResponse)
def predict_portfolio_risk(payload: PortfolioRiskForecastRequest) -> PortfolioRiskForecastResponse:
    forward_cov = portfolio_risk_forecast.forward_covariance_matrix(payload.returns_by_symbol, payload.ewma_lambda)
    forward_vol = portfolio_risk_forecast.forward_portfolio_volatility(
        forward_cov["forward_covariance"], forward_cov["symbols"], payload.weights
    )
    drawdown = portfolio_risk_forecast.monte_carlo_expected_drawdown(
        forward_cov["forward_covariance"],
        forward_cov["symbols"],
        payload.weights,
        payload.horizon_days,
        payload.num_simulations,
    )

    factor_exposures = None
    if payload.factor_returns:
        factor_exposures = portfolio_risk_forecast.forward_factor_exposures(
            payload.returns_by_symbol, payload.factor_returns, payload.rolling_window
        )

    return PortfolioRiskForecastResponse(
        symbols=forward_cov["symbols"],
        forward_volatility=forward_cov["forward_volatility"],
        expected_correlation=forward_cov["expected_correlation"],
        forward_portfolio_volatility=forward_vol,
        expected_drawdown=drawdown["expected_drawdown"],
        worst_case_drawdown_95pct=drawdown["worst_case_drawdown_95pct"],
        forward_factor_exposures=factor_exposures,
    )
