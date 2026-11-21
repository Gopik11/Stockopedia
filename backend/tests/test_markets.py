import pytest

from app.markets.registry import IN, MARKETS, US, get_market


def test_default_market_is_us_with_todays_values(market):
    profile = market("US")
    assert profile is US
    assert (profile.currency, profile.locale, profile.timezone) == ("USD", "en-US", "America/New_York")
    assert profile.fiscal_year_start_month == 1
    assert profile.benchmark.symbol == "SPY"
    assert profile.features["research"] is True and profile.features["broker_import"] is True


def test_india_profile(market):
    profile = market("in")
    assert profile is IN
    assert (profile.currency, profile.locale, profile.timezone) == ("INR", "en-IN", "Asia/Kolkata")
    assert profile.fiscal_year_start_month == 4
    assert profile.benchmark.label == "NIFTY 50"
    assert profile.exchanges == ("NSE", "BSE")
    # Research and recommendations stay off until a SEBI path exists.
    assert profile.features["research"] is False
    assert profile.features["broker_import"] is False
    assert "not registered with SEBI" in profile.disclaimer


def test_every_market_declares_the_same_feature_flags():
    keys = {frozenset(profile.features) for profile in MARKETS.values()}
    assert len(keys) == 1


def test_unknown_market_fails_loudly(market):
    with pytest.raises(RuntimeError, match="Unknown MARKET"):
        market("UK")


def test_market_endpoint_is_public_and_returns_the_profile(raw_client, market):
    market("US")
    body = raw_client.get("/market").json()
    assert body["code"] == "US" and body["currency"] == "USD" and body["exchanges"] == ["NYSE", "NASDAQ", "NYSE American"]
    assert body["benchmark"] == {"symbol": "SPY", "label": "S&P 500 (SPY)"}

    market("IN")
    body = raw_client.get("/market").json()
    assert body["code"] == "IN" and body["locale"] == "en-IN" and body["fiscal_year_start_month"] == 4
    assert body["features"]["research"] is False


def test_market_endpoint_reports_the_deployments_opt_ins(raw_client, market, monkeypatch):
    from app.markets import router as market_router

    market("US")
    assert raw_client.get("/market").json()["capabilities"] == {"langgraph": False, "recommendations": False}
    monkeypatch.setattr(market_router.settings, "ENABLE_LANGGRAPH_GRAPHS", True)
    monkeypatch.setattr(market_router.settings, "ENABLE_RECOMMENDATIONS", True)
    assert raw_client.get("/market").json()["capabilities"] == {"langgraph": True, "recommendations": True}
