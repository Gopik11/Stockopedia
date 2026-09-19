from app.core.exceptions import ValidationAppError


def compute_position_returns(start_prices: dict[str, float], end_prices: dict[str, float]) -> dict[str, float]:
    returns: dict[str, float] = {}
    for symbol, start_price in start_prices.items():
        end_price = end_prices.get(symbol)
        if end_price is None or start_price == 0:
            continue
        returns[symbol] = (end_price - start_price) / start_price
    return returns


def compute_contributions(weights: dict[str, float], returns: dict[str, float]) -> dict[str, float]:
    total_weight = sum(weights.values())
    if total_weight == 0:
        raise ValidationAppError("Total starting weight must be greater than zero")

    return {
        symbol: (weight / total_weight) * returns.get(symbol, 0.0) for symbol, weight in weights.items()
    }


def compute_portfolio_return(contributions: dict[str, float]) -> float:
    return sum(contributions.values())


def aggregate_by_group(contributions: dict[str, float], group_of: dict[str, str]) -> dict[str, float]:
    aggregated: dict[str, float] = {}
    for symbol, contribution in contributions.items():
        group = group_of.get(symbol, "Unclassified")
        aggregated[group] = aggregated.get(group, 0.0) + contribution
    return aggregated


def compute_factor_attribution(
    instrument_betas: dict[str, dict[str, float]],
    factor_period_returns: dict[str, float],
    weights: dict[str, float],
) -> dict[str, float]:
    total_weight = sum(weights.values())
    if total_weight == 0:
        raise ValidationAppError("Total starting weight must be greater than zero")

    attribution: dict[str, float] = {}
    for symbol, betas in instrument_betas.items():
        normalized_weight = weights.get(symbol, 0.0) / total_weight
        for factor, factor_return in factor_period_returns.items():
            beta = betas.get(factor, 0.0)
            attribution[factor] = attribution.get(factor, 0.0) + normalized_weight * beta * factor_return
    return attribution
