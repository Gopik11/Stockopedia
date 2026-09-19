import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { DailyIntelligencePage } from "../../pages/DailyIntelligencePage";

vi.mock("../../hooks/usePortfolio", () => ({
  useAccounts: () => ({
    accounts: [{ id: 1, name: "Main", broker: null, base_currency: "USD", created_at: "2026-01-01T00:00:00Z" }],
    loading: false,
    error: null,
    refetch: vi.fn(),
  }),
}));

vi.mock("../../hooks/useDailyIntelligence", () => ({
  useDailyIntelligence: () => ({
    signals: [
      {
        id: "1",
        user_id: null,
        portfolio_id: 1,
        asset: "AAPL",
        date: "2026-01-01",
        volatility_forecast: 0.2,
        regime: "risk-on",
        trend_direction: 0.01,
        factor_drift: { market: { current_beta: 1.1, drift_score: 0.4 } },
        correlation_spike_prob: 0.3,
        stress_impact: {
          shock_symbol: "AAPL",
          shock_pct: -0.1,
          position_impacts: { AAPL: -0.1 },
          portfolio_impact_pct: -0.1,
        },
        ml_prob_up: 0.55,
        ml_prob_down: 0.45,
        anomaly_score: -0.05,
        forward_volatility: 0.22,
        expected_drawdown: -0.08,
        actionable_insights: ["Hold current positioning"],
        created_at: "2026-01-01T00:00:00Z",
      },
    ],
    history: [],
    summary: {
      date: "2026-01-01",
      regime_summary: "Dominant regime across 1 tracked asset(s): risk-on.",
      volatility_outlook: "Average forward volatility is 22.0%.",
      factor_drift_summary: "No significant factor drift detected.",
      ml_signal_summary: "Average short-term up-probability across tracked assets: 55%.",
      forward_risk_summary: "Average expected drawdown over the forecast horizon: -8.0%.",
      top_recommendations: ["Hold current positioning"],
    },
    loading: false,
    runningPipeline: false,
    error: null,
    connected: true,
    runNow: vi.fn(),
    refresh: vi.fn(),
  }),
}));

describe("DailyIntelligencePage", () => {
  it("renders all seven panels with signal and summary data", () => {
    render(
      <MemoryRouter>
        <DailyIntelligencePage />
      </MemoryRouter>,
    );

    expect(screen.getByText("Daily Intelligence")).toBeInTheDocument();
    expect(screen.getByText("Today's Regime")).toBeInTheDocument();
    expect(screen.getByText("Volatility Outlook")).toBeInTheDocument();
    expect(screen.getByText("Factor Drift")).toBeInTheDocument();
    expect(screen.getByText("Correlation & Stress")).toBeInTheDocument();
    expect(screen.getByText("ML Signals")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Predictive Portfolio Risk" })).toBeInTheDocument();
    expect(screen.getByText("Actionable Insights")).toBeInTheDocument();

    expect(screen.getByText("risk-on")).toBeInTheDocument();
    expect(screen.getByText("Hold current positioning")).toBeInTheDocument();
    expect(screen.getByText(/Average forward volatility is 22.0%/)).toBeInTheDocument();
  });
});
