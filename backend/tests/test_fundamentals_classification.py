from app.model_portfolio import fundamentals_classification as fc


def test_classify_cap_bucket():
    assert fc.classify_cap_bucket(None) is None
    assert fc.classify_cap_bucket(15_000_000_000) == fc.CAP_BUCKET_LARGE
    assert fc.classify_cap_bucket(5_000_000_000) == fc.CAP_BUCKET_MID
    assert fc.classify_cap_bucket(500_000_000) == fc.CAP_BUCKET_SMALL


def test_classify_dividend_growth():
    assert fc.classify_dividend_growth(None) is None
    assert fc.classify_dividend_growth(0.0) == fc.GROWTH_ORIENTED
    assert fc.classify_dividend_growth(1.8) == fc.DIVIDEND_ORIENTED


def test_classify_valuation_relative_to_peer_median():
    assert fc.classify_valuation(None, 20) == fc.VALUATION_UNAVAILABLE
    assert fc.classify_valuation(20, None) == fc.VALUATION_UNAVAILABLE
    assert fc.classify_valuation(-5, 20) == fc.VALUATION_UNAVAILABLE
    assert fc.classify_valuation(30, 20) == fc.VALUATION_ELEVATED  # 1.5x median
    assert fc.classify_valuation(20, 20) == fc.VALUATION_REASONABLE  # 1.0x median
    assert fc.classify_valuation(10, 20) == fc.VALUATION_MODEST  # 0.5x median


def test_matches_cap_preference():
    assert fc.matches_cap_preference(None, "any") is True
    assert fc.matches_cap_preference(None, "blue_chip") is False
    assert fc.matches_cap_preference(fc.CAP_BUCKET_LARGE, "blue_chip") is True
    assert fc.matches_cap_preference(fc.CAP_BUCKET_MID, "blue_chip") is False
    assert fc.matches_cap_preference(fc.CAP_BUCKET_SMALL, "small_cap") is True


def test_matches_dividend_preference():
    assert fc.matches_dividend_preference(None, "any") is True
    assert fc.matches_dividend_preference(None, "dividend") is False
    assert fc.matches_dividend_preference(fc.DIVIDEND_ORIENTED, "dividend") is True
    assert fc.matches_dividend_preference(fc.GROWTH_ORIENTED, "dividend") is False
    assert fc.matches_dividend_preference(fc.GROWTH_ORIENTED, "growth") is True
