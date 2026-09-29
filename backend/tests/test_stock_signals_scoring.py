import pytest

from app.stock_signals.scoring import (
    LIKELY_DOWN,
    LIKELY_UP,
    NEUTRAL_LABEL,
    SymbolInputs,
    composite_score,
    direction_label,
    percentile_ranks,
    score_universe,
    sentiment_to_score,
)


def _linear(start: float, end: float, n: int) -> list[float]:
    step = (end - start) / (n - 1)
    return [start + step * i for i in range(n)]


def _flat(n: int = 130, price: float = 100.0) -> list[float]:
    return [price] * n


def _by_symbol(scores):
    return {score.symbol: score for score in scores}


def test_percentile_ranks_basic_ties_and_missing():
    assert percentile_ranks({"a": 1, "b": 2, "c": 3}) == {"a": 0.0, "b": 0.5, "c": 1.0}
    assert percentile_ranks({"a": 1, "b": 1, "c": 3}) == {"a": 0.25, "b": 0.25, "c": 1.0}
    assert percentile_ranks({"a": 5, "b": None}) == {"a": 0.5, "b": None}
    assert percentile_ranks({"a": 1, "b": 2}, higher_is_better=False) == {"a": 1.0, "b": 0.0}


def test_direction_label_boundaries():
    assert direction_label(70.0) == LIKELY_UP
    assert direction_label(69.99) == NEUTRAL_LABEL
    assert direction_label(40.0) == NEUTRAL_LABEL
    assert direction_label(39.99) == LIKELY_DOWN


def test_composite_uses_the_30_25_20_25_weights():
    # 10 * (0.30*8 + 0.25*6 + 0.20*4 + 0.25*5) = 59.5
    assert composite_score(8, 6, 4, 5) == pytest.approx(59.5)


def test_sentiment_mapping_and_clamping():
    assert sentiment_to_score(-1.0) == 0.0
    assert sentiment_to_score(0.0) == 5.0
    assert sentiment_to_score(1.0) == 10.0
    assert sentiment_to_score(2.0) == 10.0


def test_missing_fundamentals_score_neutral_with_an_assumption():
    scores = _by_symbol(
        score_universe(
            [
                SymbolInputs("AAA", "A Corp", "Energy", _flat(), fundamentals=None),
                SymbolInputs("BBB", "B Corp", "Energy", _flat(), fundamentals={"roe": 0.2}),
            ],
            macro_sentiment=0.0,
        )
    )
    for symbol in ("AAA", "BBB"):
        assert scores[symbol].financial_score == 5.0
        assert any("Fewer than 2 financial ratios" in note for note in scores[symbol].assumptions)


def test_negative_pe_ranks_worst_not_best():
    fundamentals = {
        "AAA": {"roe": 0.1, "trailing_pe": 10.0},
        "BBB": {"roe": 0.1, "trailing_pe": 20.0},
        "CCC": {"roe": 0.1, "trailing_pe": -5.0},
    }
    scores = _by_symbol(
        score_universe(
            [SymbolInputs(s, s, "Energy", _flat(), fundamentals=f) for s, f in fundamentals.items()],
            macro_sentiment=0.0,
        )
    )
    # ROE ties at 0.5 for all; P/E (lower is better, negative worst): AAA 1.0, BBB 0.5, CCC 0.0
    assert scores["AAA"].financial_score == pytest.approx(7.5)
    assert scores["BBB"].financial_score == pytest.approx(5.0)
    assert scores["CCC"].financial_score == pytest.approx(2.5)


def test_horizons_diverge_when_short_and_long_trends_disagree():
    # XXX: long decline then a sharp 5-day bounce. YYY: long rise then a 5-day pullback.
    bouncing = _linear(200, 100, 115) + _linear(105, 130, 6)
    pulling_back = _linear(100, 200, 115) + _linear(195, 170, 6)
    scores = _by_symbol(
        score_universe(
            [
                SymbolInputs("XXX", "X", "Energy", bouncing),
                SymbolInputs("YYY", "Y", "Energy", pulling_back),
            ],
            macro_sentiment=None,
        )
    )
    x, y = scores["XXX"], scores["YYY"]
    assert x.trend_scores["day"] > x.trend_scores["month"]
    assert y.trend_scores["month"] > y.trend_scores["day"]
    assert x.composites["day"] > x.composites["month"]


def test_short_history_is_neutral_and_recorded():
    scores = _by_symbol(
        score_universe(
            [SymbolInputs("NEW", "Newly listed", "Energy", [10.0, 11.0, 12.0])], macro_sentiment=0.0
        )
    )
    new = scores["NEW"]
    assert new.trend_scores == {"day": 5.0, "week": 5.0, "month": 5.0}
    assert any("days of price history" in note for note in new.assumptions)


def test_sector_momentum_is_relative_across_sectors():
    rising = _linear(100, 130, 130)
    falling = _linear(130, 100, 130)
    scores = _by_symbol(
        score_universe(
            [
                SymbolInputs("UP1", "U1", "Energy", rising),
                SymbolInputs("UP2", "U2", "Energy", rising),
                SymbolInputs("DN1", "D1", "Utilities", falling),
            ],
            macro_sentiment=0.0,
        )
    )
    assert scores["UP1"].sector_score == 10.0
    assert scores["DN1"].sector_score == 0.0


def test_sentiment_blends_company_sector_and_macro():
    scores = _by_symbol(
        score_universe(
            [
                SymbolInputs("AAA", "A", "Energy", _flat(), company_sentiment=1.0, sentiment_rationale="record orders"),
                SymbolInputs("BBB", "B", "Energy", _flat(), company_sentiment=-1.0),
            ],
            macro_sentiment=0.0,
        )
    )
    # AAA: 0.5*10 + 0.25*(sector mean 0 -> 5) + 0.25*(macro 0 -> 5) = 7.5
    assert scores["AAA"].sentiment_score == pytest.approx(7.5)
    assert scores["BBB"].sentiment_score == pytest.approx(2.5)


def test_key_reasons_cite_real_numbers_and_are_capped_at_three():
    strong = _linear(100, 160, 130)
    weak = _linear(160, 100, 130)
    scores = _by_symbol(
        score_universe(
            [
                SymbolInputs(
                    "WIN", "Winner", "Energy", strong,
                    fundamentals={"roe": 0.40, "roa": 0.20, "profit_margin": 0.30},
                    company_sentiment=0.8, sentiment_rationale="beat estimates",
                ),
                SymbolInputs(
                    "LOS", "Loser", "Utilities", weak,
                    fundamentals={"roe": 0.02, "roa": 0.01, "profit_margin": 0.01},
                    company_sentiment=-0.8,
                ),
            ],
            macro_sentiment=0.0,
        )
    )
    win = scores["WIN"]
    assert 1 <= len(win.key_reasons) <= 3
    joined = " | ".join(win.key_reasons)
    assert "%" in joined
    assert any(reason.startswith(("20-day return", "ROE", "ROA", "Profit margin", "Energy sector", "Headline sentiment")) for reason in win.key_reasons)


def test_reason_wording_uses_top_bottom_standing_and_readable_debt_to_equity():
    scores = _by_symbol(
        score_universe(
            [
                SymbolInputs("LEV", "Levered", "Utilities", _flat(), fundamentals={"debt_to_equity": 256.89, "roe": 0.1}),
                SymbolInputs("MID", "Mid", "Utilities", _flat(), fundamentals={"debt_to_equity": 50.0, "roe": 0.1}),
                SymbolInputs("LOW", "Low", "Utilities", _flat(), fundamentals={"debt_to_equity": 10.0, "roe": 0.1}),
            ],
            macro_sentiment=0.0,
        )
    )
    joined = " | ".join(scores["LEV"].key_reasons)
    assert "Debt/Equity 2.57x — bottom 1% of the universe" in joined
    assert "worse than" not in joined and "better than" not in joined


def test_scores_are_returned_ranked_by_week_composite():
    scores = score_universe(
        [
            SymbolInputs("LOW", "L", "Energy", _linear(160, 100, 130), company_sentiment=-0.5),
            SymbolInputs("HIGH", "H", "Energy", _linear(100, 160, 130), company_sentiment=0.5),
        ],
        macro_sentiment=0.0,
    )
    assert [s.symbol for s in scores] == ["HIGH", "LOW"]
    assert scores[0].composites["week"] >= scores[1].composites["week"]
