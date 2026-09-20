from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.core.exceptions import ValidationAppError
from app.model_portfolio import allocation, narration, screening, signals
from app.model_portfolio.fundamentals_classification import classify_valuation
from app.model_portfolio.schemas import ModelPortfolioRequest

DISCLAIMER = (
    "This model portfolio and the signals provided are for educational and informational purposes "
    "only. They are not financial advice. Markets involve risk, and all investment decisions are "
    "solely the responsibility of the user. Please consult a qualified financial advisor before "
    "making investment decisions."
)

# Practical presentation limits, not a statement about the optimizer's math: a "model
# portfolio for a normal investor" reads better as a dozen meaningful positions than
# as fifty slivers. Positions below the threshold are dropped and the remainder is
# renormalized to still sum to 100%.
MIN_DISPLAY_WEIGHT = 0.03
MAX_HOLDINGS = 12

UNSUPPORTED_PREFERENCE_NOTE = (
    "This system screens by sector/theme, real market-capitalization (blue-chip/mid-cap/small-cap), "
    "and real dividend-payer-vs-non-payer status, and allocates using real historical price data plus "
    "computed volatility, momentum, regime, and (portfolio-relative) valuation signals. It has no real "
    "ethical/ESG data (Yahoo Finance's free ESG feed returns nothing for any symbol tried, confirmed "
    "live) or news/sentiment data source, so those two preferences are not used as filters or signals — "
    "everything else in the original request is now genuinely real and computed, not invented."
)


def build_model_portfolio(db: Session, request: ModelPortfolioRequest) -> dict:
    eligible, universe_notes = screening.screen_universe(
        db,
        request.preferred_sectors,
        request.avoid_sectors,
        request.cap_preference,
        request.dividend_preference,
    )
    if len(eligible) < 2:
        raise ValidationAppError(
            "Fewer than two eligible, sector-classified symbols with enough real price history matched "
            "these criteria. Try widening the preferred sectors or removing an avoid-sector filter."
        )

    allocation_result = allocation.compute_allocation(db, [i.symbol for i in eligible], request.risk_tolerance)
    weights = allocation_result["weights"]

    ranked = sorted(weights.items(), key=lambda kv: kv[1], reverse=True)
    trimmed = [(symbol, weight) for symbol, weight in ranked if weight >= MIN_DISPLAY_WEIGHT][:MAX_HOLDINGS]
    if len(trimmed) < len(weights):
        universe_notes.append(
            f"Showing the {len(trimmed)} largest allocations (of {len(weights)} considered) — positions "
            f"under {MIN_DISPLAY_WEIGHT * 100:.0f}% were dropped and the rest re-normalized for readability."
        )
    total_shown = sum(weight for _, weight in trimmed) or 1.0
    final_weights = {symbol: weight / total_shown for symbol, weight in trimmed}

    instrument_by_symbol = {instrument.symbol: instrument for instrument in eligible}
    holdings_raw = []
    for symbol, weight in final_weights.items():
        instrument = instrument_by_symbol[symbol]
        signal_data = signals.compute_holding_signals(db, symbol)
        fundamentals_data = signals.compute_holding_fundamentals(symbol)
        holdings_raw.append(
            {
                "symbol": symbol,
                "name": instrument.name,
                "sector": instrument.sector,
                "weight": weight,
                "allocated_amount": weight * request.investment_amount,
                **signal_data,
                **fundamentals_data,
            }
        )

    # Valuation is judged relative to this specific portfolio's own median P/E (see
    # `fundamentals_classification.classify_valuation`'s docstring for why a fixed
    # threshold would be misleading), which only exists once every holding's P/E is
    # known — hence this second pass rather than computing it inside the loop above.
    valid_pes = [h["trailing_pe"] for h in holdings_raw if h["trailing_pe"] is not None and h["trailing_pe"] > 0]
    peer_median_pe = sorted(valid_pes)[len(valid_pes) // 2] if valid_pes else None
    for holding in holdings_raw:
        holding["valuation_label"] = classify_valuation(holding["trailing_pe"], peer_median_pe)

    narratives = narration.generate_holding_narratives(request.model_dump(), holdings_raw)
    holdings = [{**holding, **narratives[holding["symbol"]]} for holding in holdings_raw]

    return {
        "holdings": holdings,
        "expected_return": allocation_result["expected_return"],
        "expected_volatility": allocation_result["expected_volatility"],
        "universe_notes": universe_notes,
        "unsupported_preferences": [UNSUPPORTED_PREFERENCE_NOTE],
        "disclaimer": DISCLAIMER,
        "generated_at": datetime.now(timezone.utc),
    }
