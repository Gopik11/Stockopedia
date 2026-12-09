from app.alerts.schemas import Alert, HealthCheckRequest, HealthCheckResponse
from app.analytics.service import calculate_max_drawdown

_SEVERITY_PENALTY = {"critical": 25, "warning": 10, "info": 2}


def check_concentration(weights: dict[str, float], threshold: float = 0.25) -> list[dict]:
    return [
        {
            "type": "concentration",
            "severity": "warning",
            "message": f"{symbol} is {weight:.1%} of the portfolio (threshold {threshold:.0%})",
        }
        for symbol, weight in weights.items()
        if weight > threshold
    ]


def check_drawdown(prices: list[float], threshold: float = -0.15) -> list[dict]:
    if len(prices) < 2:
        return []
    result = calculate_max_drawdown(prices)
    if result["max_drawdown"] < threshold:
        return [
            {
                "type": "drawdown",
                "severity": "critical",
                "message": f"Max drawdown {result['max_drawdown']:.1%} exceeds threshold {threshold:.0%}",
            }
        ]
    return []


def check_correlation_spike(
    matrix: list[list[float]], symbols: list[str], threshold: float = 0.85
) -> list[dict]:
    alerts = []
    for i in range(len(symbols)):
        for j in range(i + 1, len(symbols)):
            if matrix[i][j] > threshold:
                alerts.append(
                    {
                        "type": "correlation_spike",
                        "severity": "warning",
                        "message": f"{symbols[i]} and {symbols[j]} are highly correlated ({matrix[i][j]:.2f})",
                    }
                )
    return alerts


def check_factor_drift(
    current_exposures: dict[str, float], baseline_exposures: dict[str, float], threshold: float = 0.15
) -> list[dict]:
    alerts = []
    for factor, current in current_exposures.items():
        baseline = baseline_exposures.get(factor, 0.0)
        drift = current - baseline
        if abs(drift) > threshold:
            alerts.append(
                {
                    "type": "factor_drift",
                    "severity": "warning",
                    "factor": factor,
                    "message": f"{factor} exposure drifted {drift:+.2f} from baseline",
                }
            )
    return alerts


def compute_health_score(alerts: list[dict]) -> int:
    score = 100 - sum(_SEVERITY_PENALTY.get(alert["severity"], 5) for alert in alerts)
    return max(0, min(100, score))


def evaluate(payload: HealthCheckRequest) -> HealthCheckResponse:
    """Score a portfolio's health from weights and optional analytics inputs.

    An empty book (no positive weights) is *not* a perfect score — it is
    "not enough data". Returning 100/100 for zero positions was the P0.9
    finding in the December 2026 product review.
    """
    positive_weights = {s: w for s, w in payload.weights.items() if w and w > 0}
    if not positive_weights:
        return HealthCheckResponse(
            health_score=None,
            alerts=[
                Alert(
                    type="insufficient_data",
                    severity="info",
                    message=(
                        "Not enough data to score portfolio health. "
                        "Record holdings (or select an account with positions) "
                        "before running concentration, drawdown, or correlation checks."
                    ),
                )
            ],
        )

    alerts: list[dict] = []
    alerts += check_concentration(positive_weights, payload.concentration_threshold)
    alerts += check_drawdown(payload.prices, payload.drawdown_threshold)
    if payload.correlation_matrix and payload.correlation_symbols:
        alerts += check_correlation_spike(
            payload.correlation_matrix, payload.correlation_symbols, payload.correlation_threshold
        )
    if payload.current_factor_exposures:
        alerts += check_factor_drift(
            payload.current_factor_exposures, payload.baseline_factor_exposures, payload.factor_drift_threshold
        )

    health_score = compute_health_score(alerts)
    return HealthCheckResponse(health_score=health_score, alerts=[Alert(**alert) for alert in alerts])
