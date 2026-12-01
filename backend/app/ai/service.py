from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.ai.grounded_narrator import narrate
from app.ai.schemas import DailyBriefingRequest
from app.portfolio import crud


def build_context(db: Session, account_id: int) -> dict:
    positions = crud.list_positions(db, account_id)

    holdings = []
    total_value = 0.0
    sector_totals: dict[str, float] = {}

    for position in positions:
        market_value = position.quantity * position.avg_cost
        total_value += market_value
        sector = position.instrument.sector or "Unclassified"
        sector_totals[sector] = sector_totals.get(sector, 0.0) + market_value
        holdings.append(
            {
                "symbol": position.instrument.symbol,
                "quantity": position.quantity,
                "avg_cost": position.avg_cost,
                "market_value": market_value,
                "sector": sector,
            }
        )

    return {
        "account_id": account_id,
        "holdings": holdings,
        "total_value": total_value,
        "sector_totals": sector_totals,
    }


def generate_summary_template(context: dict) -> str:
    """Deterministic template summary — always available, fully testable."""
    holdings = context["holdings"]
    total_value = context["total_value"]

    if not holdings:
        return "This account currently holds no open positions."

    sorted_holdings = sorted(holdings, key=lambda h: h["market_value"], reverse=True)
    largest = sorted_holdings[0]
    largest_weight = (largest["market_value"] / total_value * 100) if total_value else 0.0

    sector_totals = context["sector_totals"]
    top_sector = max(sector_totals, key=sector_totals.get) if sector_totals else "Unclassified"
    top_sector_weight = (sector_totals.get(top_sector, 0.0) / total_value * 100) if total_value else 0.0

    lines = [
        f"Portfolio holds {len(holdings)} position(s) with an estimated total value of {total_value:,.2f}.",
        f"Largest position is {largest['symbol']} at {largest_weight:.1f}% of portfolio value.",
        f"Largest sector exposure is {top_sector} at {top_sector_weight:.1f}% of portfolio value.",
    ]
    return " ".join(lines)


def generate_summary(context: dict) -> str:
    """Portfolio summary: LLM narrative when available, otherwise the template."""
    fallback = generate_summary_template(context)
    holdings = context.get("holdings") or []
    if not holdings:
        return fallback

    total_value = context.get("total_value") or 0.0
    sector_totals = context.get("sector_totals") or {}
    sorted_holdings = sorted(holdings, key=lambda h: h["market_value"], reverse=True)

    facts = {
        "position_count": len(holdings),
        "estimated_total_value": round(total_value, 2),
        "largest_positions": [
            {
                "symbol": h["symbol"],
                "sector": h["sector"],
                "weight_pct": round((h["market_value"] / total_value * 100) if total_value else 0.0, 1),
                "market_value": round(h["market_value"], 2),
            }
            for h in sorted_holdings[:5]
        ],
        "sector_weights_pct": {
            sector: round((value / total_value * 100) if total_value else 0.0, 1)
            for sector, value in sorted(sector_totals.items(), key=lambda kv: kv[1], reverse=True)
        },
    }

    return narrate(
        facts=facts,
        task=(
            "Write a concise 3-5 sentence portfolio overview for an individual investor. "
            "Cover size (number of positions and total value), concentration in the largest "
            "holding(s), and the dominant sector exposure. End by noting that figures are "
            "based on cost-basis estimates when live prices are not available."
        ),
        fallback=fallback,
        max_tokens=350,
    )


def summarize_account(db: Session, account_id: int) -> dict:
    context = build_context(db, account_id)
    summary_text = generate_summary(context)
    return {
        "account_id": account_id,
        "summary": summary_text,
        "generated_at": datetime.now(timezone.utc),
    }


def generate_daily_briefing(payload: DailyBriefingRequest) -> dict:
    insights: list[str] = []

    if payload.volatility is not None and payload.previous_volatility is not None:
        change = payload.volatility - payload.previous_volatility
        direction = "up" if change > 0 else "down"
        insights.append(
            f"Volatility moved {direction} {abs(change) * 100:.2f} points to {payload.volatility * 100:.2f}%."
        )
    elif payload.volatility is not None:
        insights.append(f"Current volatility is {payload.volatility * 100:.2f}%.")

    if payload.factor_exposures:
        drifts = {
            factor: value - payload.previous_factor_exposures.get(factor, 0.0)
            for factor, value in payload.factor_exposures.items()
        }
        biggest_factor = max(drifts, key=lambda f: abs(drifts[f]))
        if abs(drifts[biggest_factor]) > 0:
            insights.append(
                f"Largest factor move: {biggest_factor} exposure shifted {drifts[biggest_factor]:+.2f}."
            )

    if payload.max_drawdown is not None:
        insights.append(f"Max drawdown over the period stands at {payload.max_drawdown * 100:.2f}%.")

    if payload.attribution_return is not None:
        insights.append(f"Portfolio return attribution for the period: {payload.attribution_return * 100:.2f}%.")

    if payload.top_contributors:
        top_symbol = max(payload.top_contributors, key=lambda s: payload.top_contributors[s])
        insights.append(
            f"Top return contributor: {top_symbol} ({payload.top_contributors[top_symbol] * 100:.2f}%)."
        )

    if payload.optimization_suggestion:
        top_target = max(payload.optimization_suggestion, key=lambda s: payload.optimization_suggestion[s])
        insights.append(
            f"Optimizer suggests the largest target weight in {top_target} "
            f"({payload.optimization_suggestion[top_target] * 100:.1f}%)."
        )

    if payload.alerts:
        insights.append(f"{len(payload.alerts)} active alert(s): {'; '.join(payload.alerts)}.")

    if not insights:
        insights.append("No material changes detected since the last briefing.")

    briefing = " ".join(insights)

    return {
        "account_id": payload.account_id,
        "briefing": briefing,
        "key_insights": insights,
        "generated_at": datetime.now(timezone.utc),
    }
