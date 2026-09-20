"""Turns real fundamentals (`app.live_data.fetch_fundamentals`) into the
cap-bucket / dividend-growth / valuation labels the Model Portfolio Builder
screens and narrates by. Every threshold here is a documented, disclosed
heuristic — not a fitted value or an industry-standard definition (there is
no single agreed-upon market-cap cutoff for "blue-chip") — same spirit as
this codebase's other named heuristic constants (e.g.
`optimization.optimizer.HISTORICAL_TILT_SCALE`). A `None` input (fundamentals
unavailable for that symbol) always produces a `None`/"unavailable" label,
never a guess.
"""

# USD, not fitted — a commonly used rough large/mid/small-cap split.
LARGE_CAP_THRESHOLD = 10_000_000_000
MID_CAP_THRESHOLD = 2_000_000_000

CAP_BUCKET_LARGE = "Large-Cap/Blue-Chip"
CAP_BUCKET_MID = "Mid-Cap"
CAP_BUCKET_SMALL = "Small-Cap"

DIVIDEND_ORIENTED = "Dividend-oriented"
GROWTH_ORIENTED = "Growth-oriented"

VALUATION_ELEVATED = "Valuation appears elevated"
VALUATION_REASONABLE = "Valuation appears reasonable"
VALUATION_MODEST = "Valuation appears modest"
VALUATION_UNAVAILABLE = "Valuation unavailable"

# Relative to the final portfolio's own median P/E, not a fixed number — a fixed
# "P/E > 25 is expensive" threshold would ignore real sector/style differences
# (growth tech vs. staples), so each holding is judged only against its peers
# in this specific portfolio.
VALUATION_ELEVATED_MULTIPLE = 1.3
VALUATION_MODEST_MULTIPLE = 0.7


def classify_cap_bucket(market_cap: float | None) -> str | None:
    if market_cap is None:
        return None
    if market_cap >= LARGE_CAP_THRESHOLD:
        return CAP_BUCKET_LARGE
    if market_cap >= MID_CAP_THRESHOLD:
        return CAP_BUCKET_MID
    return CAP_BUCKET_SMALL


def classify_dividend_growth(dividend_yield_pct: float | None) -> str | None:
    if dividend_yield_pct is None:
        return None
    return DIVIDEND_ORIENTED if dividend_yield_pct > 0 else GROWTH_ORIENTED


def classify_valuation(trailing_pe: float | None, peer_median_pe: float | None) -> str:
    if trailing_pe is None or trailing_pe <= 0 or peer_median_pe is None or peer_median_pe <= 0:
        return VALUATION_UNAVAILABLE
    ratio = trailing_pe / peer_median_pe
    if ratio >= VALUATION_ELEVATED_MULTIPLE:
        return VALUATION_ELEVATED
    if ratio <= VALUATION_MODEST_MULTIPLE:
        return VALUATION_MODEST
    return VALUATION_REASONABLE


def matches_cap_preference(cap_bucket: str | None, preference: str) -> bool:
    if preference == "any":
        return True
    if cap_bucket is None:
        return False
    if preference == "blue_chip":
        return cap_bucket == CAP_BUCKET_LARGE
    if preference == "mid_cap":
        return cap_bucket == CAP_BUCKET_MID
    if preference == "small_cap":
        return cap_bucket == CAP_BUCKET_SMALL
    return True


def matches_dividend_preference(dividend_label: str | None, preference: str) -> bool:
    if preference == "any":
        return True
    if dividend_label is None:
        return False
    if preference == "dividend":
        return dividend_label == DIVIDEND_ORIENTED
    if preference == "growth":
        return dividend_label == GROWTH_ORIENTED
    return True
