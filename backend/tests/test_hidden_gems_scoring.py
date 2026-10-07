import pytest

from app.hidden_gems.scoring import (
    MODERATE,
    NOT_A_GEM,
    STRONG,
    WATCHLIST,
    GemInputs,
    hidden_gem_score,
    institutional_score,
    label_for,
    market_cap_category,
    score_universe,
)


def _item(symbol: str, sector: str = "Technology", **overrides) -> GemInputs:
    base = dict(
        symbol=symbol,
        name=f"{symbol} Inc.",
        exchange="NASDAQ",
        sector=sector,
        industry="Software",
        market_cap=1_000_000_000,
        price=50.0,
        ma50=48.0,
        ma200=45.0,
        info={
            "revenue_growth": 0.10,
            "earnings_growth": 0.10,
            "roe": 0.10,
            "profit_margin": 0.10,
            "operating_margin": 0.10,
            "debt_to_equity": 50.0,
            "peg_ratio": 1.5,
            "trailing_pe": 20.0,
            "price_to_sales": 3.0,
            "ev_to_ebitda": 12.0,
            "beta": 1.0,
            "free_cash_flow": 1_000_000.0,
            "institutional_pct": 0.5,
        },
        prices={"return_1m": 0.02, "return_3m": 0.05, "ma20": 49.0, "atr_pct": 0.02, "volume_ratio": 1.0},
    )
    base.update(overrides)
    return GemInputs(**base)


def _by_symbol(scores):
    return {score.symbol: score for score in scores}


def test_fusion_uses_the_requested_weights_on_a_0_to_100_scale():
    # 10 * (0.20*8 + 0.20*7 + 0.15*6 + 0.15*5 + 0.10*4 + 0.10*3 + 0.05*2 + 0.05*1) = 55.0
    scores = {"F": 8, "G": 7, "V": 6, "M": 5, "S": 4, "N": 3, "I": 2, "R": 1}
    assert hidden_gem_score(scores) == pytest.approx(55.0)
    assert hidden_gem_score({key: 10 for key in scores}) == pytest.approx(100.0)


def test_label_boundaries():
    assert label_for(80.0) == STRONG
    assert label_for(79.99) == MODERATE
    assert label_for(60.0) == MODERATE
    assert label_for(59.99) == WATCHLIST
    assert label_for(40.0) == WATCHLIST
    assert label_for(39.99) == NOT_A_GEM


def test_market_cap_bands():
    assert market_cap_category(300_000_000) == "small"
    assert market_cap_category(1_999_999_999) == "small"
    assert market_cap_category(2_000_000_000) == "mid"
    assert market_cap_category(9_999_999_999) == "mid"
    assert market_cap_category(10_000_000_000) == "large"


def test_institutional_bands_reward_less_crowded_ownership():
    assert institutional_score(0.10) == 10.0
    assert institutional_score(0.45) == 7.0
    assert institutional_score(0.70) == 4.0
    assert institutional_score(0.90) == 1.0
    assert institutional_score(None) is None


def test_net_insider_buying_adds_to_institutional_positioning():
    scores = _by_symbol(
        score_universe(
            [
                _item("BUY", insider={"insider_buys_6m": 4, "insider_sells_6m": 1}),
                _item("SELL", insider={"insider_buys_6m": 0, "insider_sells_6m": 3}),
            ],
            macro_sentiment=0.0,
        )
    )
    assert scores["BUY"].scores["I"] == 8.0
    assert scores["SELL"].scores["I"] == 7.0
    assert scores["BUY"].inputs["insider"] == {"insider_buys_6m": 4, "insider_sells_6m": 1}


def test_parabolic_move_is_penalized_and_noted():
    calm = _item("CALM")
    hot = _item("HOT", price=80.0, ma50=60.0, ma200=50.0, prices={
        "return_1m": 0.45, "return_3m": 0.9, "ma20": 70.0, "atr_pct": 0.03, "volume_ratio": 2.0,
    })
    scores = _by_symbol(score_universe([calm, hot], macro_sentiment=0.0))
    assert scores["HOT"].inputs["parabolic"] is True
    assert any(note.startswith("Extended move") for note in scores["HOT"].risk_notes)
    # All four momentum parts maxed out (10.0) minus the 3.0 penalty.
    assert scores["HOT"].scores["M"] == pytest.approx(7.0)


def test_valuation_is_ranked_within_sector_and_losses_rank_worst():
    items = [
        _item("CHEAP", info={**_item("x").info, "trailing_pe": 10.0, "peg_ratio": 0.8}),
        _item("PRICEY", info={**_item("x").info, "trailing_pe": 40.0, "peg_ratio": 3.0}),
        _item("LOSS", info={**_item("x").info, "trailing_pe": -5.0, "peg_ratio": -1.0}),
        # A different sector with a very high P/E must not affect Technology's ranking.
        _item("UTIL", sector="Utilities", info={**_item("x").info, "trailing_pe": 90.0, "peg_ratio": 9.0}),
    ]
    scores = _by_symbol(score_universe(items, macro_sentiment=0.0))
    assert scores["CHEAP"].scores["V"] > scores["PRICEY"].scores["V"] > scores["LOSS"].scores["V"]
    assert scores["UTIL"].scores["V"] == pytest.approx(5.0)  # alone in its sector: every percentile is 0.5
    assert any(driver.startswith("PEG 0.80 vs Technology median") for driver in scores["CHEAP"].key_drivers)


def test_missing_inputs_score_neutral_with_recorded_assumptions():
    bare = GemInputs(
        symbol="BARE", name="Bare Co", exchange="NYSE", sector="Energy", industry="Oil",
        market_cap=500_000_000, price=None,
    )
    score = score_universe([bare], macro_sentiment=None)[0]
    for key in ("F", "G", "V", "M", "I", "R"):
        assert score.scores[key] == 5.0
    notes = " | ".join(score.assumptions)
    assert "fundamental strength set to neutral" in notes
    assert "valuation set to neutral" in notes
    assert "early momentum set to neutral" in notes
    assert "Institutional ownership unavailable" in notes
    assert "risk profile set to neutral" in notes
    assert score.risk_notes == []


def test_risk_notes_only_come_from_data_or_labeled_llm_flags():
    risky = _item(
        "RSK",
        info={**_item("x").info, "beta": 2.2, "debt_to_equity": 260.0, "free_cash_flow": -5_000_000.0},
        headline_flags=["litigation", "partnership"],
        company_sentiment=-0.2,
        is_finalist=True,
    )
    safe = _item("SAFE")
    scores = _by_symbol(score_universe([risky, safe], macro_sentiment=0.0))
    notes = scores["RSK"].risk_notes
    assert "Beta 2.20 (high volatility)" in notes
    assert "Debt/Equity 2.60x" in notes
    assert "Negative free cash flow (trailing twelve months)" in notes
    assert "Headline flag (LLM-scored): litigation" in notes
    # 10 - 2 (beta) - 2 (leverage) - 2 (negative FCF) - 1 (litigation flag)
    assert scores["RSK"].scores["R"] == pytest.approx(3.0)
    assert scores["SAFE"].risk_notes == []
    assert scores["SAFE"].scores["R"] == pytest.approx(10.0)


def test_growth_uses_three_year_cagr_and_positive_headline_flags():
    fast = _item(
        "FAST",
        statements={"revenue_cagr_3y": 0.40, "fcf_growth": 0.5, "roce": 0.25},
        headline_flags=["product_launch", "partnership"],
        company_sentiment=0.6,
        sentiment_rationale="launches new platform",
        is_finalist=True,
    )
    slow = _item("SLOW", statements={"revenue_cagr_3y": 0.02, "fcf_growth": -0.1, "roce": 0.05}, is_finalist=True)
    scores = _by_symbol(score_universe([fast, slow], macro_sentiment=0.0))
    assert scores["FAST"].scores["G"] == pytest.approx(10.0)
    assert scores["SLOW"].scores["G"] == pytest.approx(10 * (0.6 * 0 + 0.2 * 0 + 0.2 * 0.5))
    growth_driver = next(d for d in scores["FAST"].key_drivers if d.startswith("Revenue 3Y CAGR"))
    assert "40.0%" in growth_driver and "LLM-scored" in growth_driver


def test_key_drivers_are_capped_at_three_and_cite_numbers():
    strong = _item(
        "STAR",
        info={**_item("x").info, "revenue_growth": 0.6, "earnings_growth": 0.8, "roe": 0.35, "institutional_pct": 0.2},
        statements={"revenue_cagr_3y": 0.5, "fcf_growth": 0.4},
    )
    weak = _item(
        "DUD",
        info={**_item("x").info, "revenue_growth": -0.1, "earnings_growth": -0.5, "roe": 0.01},
        statements={"revenue_cagr_3y": -0.05, "fcf_growth": -0.4},
    )
    star = _by_symbol(score_universe([strong, weak], macro_sentiment=0.0))["STAR"]
    assert 1 <= len(star.key_drivers) <= 3
    assert all(any(ch.isdigit() for ch in driver) for driver in star.key_drivers)


def test_scores_are_sorted_highest_first():
    scores = score_universe(
        [
            _item("LOW", info={**_item("x").info, "revenue_growth": -0.2, "roe": 0.0}),
            _item("HIGH", info={**_item("x").info, "revenue_growth": 0.5, "roe": 0.4}),
        ],
        macro_sentiment=0.0,
    )
    assert [s.symbol for s in scores] == ["HIGH", "LOW"]


def test_institutional_ownership_over_100_percent_is_described_not_misprinted():
    crowded = _item("OVER", info={**_item("x").info, "institutional_pct": 1.159})
    over = _by_symbol(score_universe([crowded, _item("NORMAL")], macro_sentiment=0.0))["OVER"]
    assert "Institutional ownership over 100% (as reported) (already crowded)" in over.risk_notes
    assert over.scores["I"] == 1.0


def test_malformed_upstream_values_are_treated_as_missing_not_fatal():
    # Regression: one text value ("Infinity") aborted the first full scan.
    bad = _item(
        "BAD",
        info={**_item("x").info, "trailing_pe": "Infinity", "peg_ratio": float("nan"), "beta": "1.2",
              "institutional_pct": float("inf"), "debt_to_equity": True},
        prices={"return_1m": "n/a", "return_3m": 0.05, "ma20": 49.0, "atr_pct": None, "volume_ratio": 1.0},
        statements={"revenue_cagr_3y": "0.3", "fcf_growth": float("-inf")},
    )
    scores = _by_symbol(score_universe([bad, _item("OK1"), _item("OK2")], macro_sentiment=0.0))
    result = scores["BAD"]
    assert 0 <= result.hidden_gem_score <= 100
    assert result.scores["I"] == 5.0  # institutional % unusable -> neutral
    assert result.inputs["info"]["trailing_pe"] is None
    assert any("Institutional ownership unavailable" in note for note in result.assumptions)
