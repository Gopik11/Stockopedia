from app.ai.service import generate_summary, generate_summary_template
from app.core.config import settings


def _sample_context():
    return {
        "account_id": 1,
        "total_value": 10000.0,
        "sector_totals": {"Technology": 7000.0, "Healthcare": 3000.0},
        "holdings": [
            {"symbol": "AAPL", "quantity": 10, "avg_cost": 500.0, "market_value": 5000.0, "sector": "Technology"},
            {"symbol": "MSFT", "quantity": 5, "avg_cost": 400.0, "market_value": 2000.0, "sector": "Technology"},
            {"symbol": "JNJ", "quantity": 30, "avg_cost": 100.0, "market_value": 3000.0, "sector": "Healthcare"},
        ],
    }


def test_generate_summary_template_empty_portfolio():
    text = generate_summary_template({"holdings": [], "total_value": 0.0, "sector_totals": {}})
    assert "no open positions" in text.lower()


def test_generate_summary_template_reports_largest_position_and_sector():
    text = generate_summary_template(_sample_context())
    assert "3 position" in text
    assert "AAPL" in text
    assert "Technology" in text


def test_generate_summary_uses_template_without_api_key(monkeypatch):
    monkeypatch.setattr(settings, "ANTHROPIC_API_KEY", "")
    text = generate_summary(_sample_context())
    assert "AAPL" in text
    assert "Technology" in text


def test_generate_summary_uses_llm_when_available(monkeypatch):
    monkeypatch.setattr(settings, "ANTHROPIC_API_KEY", "test-key")

    def fake_narrate(*, facts, task, fallback, max_tokens=500):
        assert facts["position_count"] == 3
        assert "AAPL" in [p["symbol"] for p in facts["largest_positions"]]
        return "Polished LLM portfolio overview."

    monkeypatch.setattr("app.ai.service.narrate", fake_narrate)
    text = generate_summary(_sample_context())
    assert text == "Polished LLM portfolio overview."
