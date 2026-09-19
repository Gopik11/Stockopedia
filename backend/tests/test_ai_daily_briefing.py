from app.ai.schemas import DailyBriefingRequest
from app.ai.service import generate_daily_briefing


def test_generate_daily_briefing_with_no_data_reports_no_change():
    payload = DailyBriefingRequest(account_id=1)
    result = generate_daily_briefing(payload)
    assert result["account_id"] == 1
    assert "No material changes" in result["briefing"]
    assert result["key_insights"] == ["No material changes detected since the last briefing."]


def test_generate_daily_briefing_reports_volatility_change():
    payload = DailyBriefingRequest(account_id=2, volatility=0.25, previous_volatility=0.20)
    result = generate_daily_briefing(payload)
    assert any("Volatility moved up" in insight for insight in result["key_insights"])


def test_generate_daily_briefing_reports_factor_drift():
    payload = DailyBriefingRequest(
        account_id=3,
        factor_exposures={"market": 0.8, "size": 0.1},
        previous_factor_exposures={"market": 0.3, "size": 0.1},
    )
    result = generate_daily_briefing(payload)
    assert any("market" in insight for insight in result["key_insights"])


def test_generate_daily_briefing_reports_top_contributor_and_alerts():
    payload = DailyBriefingRequest(
        account_id=4,
        top_contributors={"AAPL": 0.05, "MSFT": 0.01},
        alerts=["Concentration risk in AAPL"],
    )
    result = generate_daily_briefing(payload)
    assert any("AAPL" in insight for insight in result["key_insights"])
    assert any("active alert" in insight for insight in result["key_insights"])
