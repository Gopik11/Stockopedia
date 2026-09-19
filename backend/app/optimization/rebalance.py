class RebalancingEngine:
    """Computes target-vs-current weights, required trades, turnover, and a
    cost-impact estimate. A pure, stateless computation wrapped in a class only to
    match the Phase 7 spec's naming — it holds no state and could equally be a
    module-level function."""

    DEFAULT_COST_BPS = 5.0  # a flat, documented assumption — 5 basis points of portfolio value per unit of turnover

    def compute_plan(
        self,
        current_weights: dict[str, float],
        target_weights: dict[str, float],
        portfolio_value: float,
        cost_bps: float | None = None,
    ) -> dict:
        cost_bps = cost_bps if cost_bps is not None else self.DEFAULT_COST_BPS
        symbols = sorted(set(current_weights) | set(target_weights))

        trades: list[dict] = []
        gross_delta = 0.0
        for symbol in symbols:
            current = current_weights.get(symbol, 0.0)
            target = target_weights.get(symbol, 0.0)
            delta = target - current
            if abs(delta) < 1e-9:
                continue
            trades.append(
                {
                    "asset": symbol,
                    "current_weight": current,
                    "target_weight": target,
                    "delta_weight": delta,
                    "action": "BUY" if delta > 0 else "SELL",
                    "trade_value": delta * portfolio_value,
                }
            )
            gross_delta += abs(delta)

        # Standard turnover convention: half the sum of absolute weight changes — a
        # dollar sold and the matching dollar bought represent one unit of
        # rebalancing, not two.
        turnover = gross_delta / 2.0
        estimated_cost = turnover * portfolio_value * (cost_bps / 10000.0)

        return {
            "trades": trades,
            "turnover": turnover,
            "estimated_cost": estimated_cost,
            "cost_bps_assumption": cost_bps,
            "portfolio_value": portfolio_value,
        }
