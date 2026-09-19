from fastapi import APIRouter, Depends

from app.alerts.schemas import HealthCheckRequest, HealthCheckResponse
from app.alerts import service as alerts_service
from app.analytics import attribution as attribution_module
from app.analytics import factors, optimization, service
from app.auth.dependencies import get_current_user
from app.analytics.schemas import (
    AttributionRequest,
    AttributionResponse,
    CorrelationRequest,
    CorrelationResponse,
    DrawdownRequest,
    DrawdownResponse,
    FactorExposureRequest,
    FactorExposureResponse,
    InstrumentFactorBetas,
    OptimizationRequest,
    OptimizationResponse,
    VolatilityRequest,
    VolatilityResponse,
)
from app.core.exceptions import ValidationAppError

router = APIRouter(prefix="/analytics", tags=["analytics"], dependencies=[Depends(get_current_user)])


@router.post("/volatility", response_model=VolatilityResponse)
def volatility(payload: VolatilityRequest) -> VolatilityResponse:
    value = service.calculate_volatility(payload.prices, payload.annualize, payload.periods_per_year)
    return VolatilityResponse(volatility=value, annualized=payload.annualize)


@router.post("/drawdown", response_model=DrawdownResponse)
def drawdown(payload: DrawdownRequest) -> DrawdownResponse:
    result = service.calculate_max_drawdown(payload.prices)
    return DrawdownResponse(**result)


@router.post("/correlation", response_model=CorrelationResponse)
def correlation(payload: CorrelationRequest) -> CorrelationResponse:
    result = service.calculate_correlation_matrix(payload.returns)
    return CorrelationResponse(**result)


@router.post("/factors", response_model=FactorExposureResponse)
def factor_exposure(payload: FactorExposureRequest) -> FactorExposureResponse:
    lengths = {len(series) for series in payload.instrument_returns.values()}
    if len(lengths) != 1:
        raise ValidationAppError("All instrument return series must have the same length")
    num_periods = lengths.pop()

    factor_returns = factors.generate_synthetic_factor_returns(num_periods, payload.factor_names, payload.seed)

    instrument_betas = {
        symbol: factors.compute_instrument_betas(returns, factor_returns, payload.method, payload.ridge_alpha)
        for symbol, returns in payload.instrument_returns.items()
    }
    portfolio_exposures = factors.compute_portfolio_exposures(instrument_betas, payload.weights)
    correlation_result = factors.compute_factor_correlation(factor_returns)

    return FactorExposureResponse(
        instrument_betas=[InstrumentFactorBetas(symbol=s, betas=b) for s, b in instrument_betas.items()],
        portfolio_exposures=portfolio_exposures,
        factor_correlation=CorrelationResponse(**correlation_result),
    )


@router.post("/attribution", response_model=AttributionResponse)
def attribution(payload: AttributionRequest) -> AttributionResponse:
    returns = attribution_module.compute_position_returns(payload.start_prices, payload.end_prices)
    contributions = attribution_module.compute_contributions(payload.start_weights, returns)
    portfolio_return = attribution_module.compute_portfolio_return(contributions)
    sector_attribution = attribution_module.aggregate_by_group(contributions, payload.sectors or {})

    factor_attribution = None
    if payload.instrument_betas and payload.factor_period_returns:
        factor_attribution = attribution_module.compute_factor_attribution(
            payload.instrument_betas, payload.factor_period_returns, payload.start_weights
        )

    return AttributionResponse(
        portfolio_return=portfolio_return,
        relative_return=portfolio_return - payload.benchmark_return,
        position_contributions=contributions,
        sector_attribution=sector_attribution,
        factor_attribution=factor_attribution,
    )


@router.post("/optimize", response_model=OptimizationResponse)
def optimize(payload: OptimizationRequest) -> OptimizationResponse:
    kwargs = dict(
        max_weight=payload.constraints.max_weight,
        sector_caps=payload.constraints.sector_caps,
        region_caps=payload.constraints.region_caps,
        sectors=payload.sectors,
        regions=payload.regions,
    )
    if payload.objective == "min_variance":
        result = optimization.minimize_variance(payload.returns, **kwargs)
    elif payload.objective == "max_sharpe":
        result = optimization.maximize_sharpe(payload.returns, risk_free_rate=payload.risk_free_rate, **kwargs)
    else:
        result = optimization.risk_parity(payload.returns, **kwargs)

    return OptimizationResponse(objective=payload.objective, **result)


@router.post("/health", response_model=HealthCheckResponse)
def health(payload: HealthCheckRequest) -> HealthCheckResponse:
    return alerts_service.evaluate(payload)
