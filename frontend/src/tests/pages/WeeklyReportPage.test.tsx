import { render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { WeeklyReportPage } from "../../pages/WeeklyReportPage";

vi.mock("../../hooks/usePortfolio", () => ({
  useAccounts: () => ({
    accounts: [{ id: 1, name: "Main", broker: null, base_currency: "USD", created_at: "2026-01-01T00:00:00Z" }],
    loading: false,
    error: null,
    refetch: vi.fn(),
  }),
}));

const weeklyReport = {
  id: "report-1",
  user_id: "user-1",
  portfolio_id: 1,
  week_start: "2026-01-05",
  week_end: "2026-01-11",
  created_at: "2026-01-11T23:00:00Z",
  has_pdf: true,
  report: {
    portfolio_id: 1,
    week_start: "2026-01-05",
    week_end: "2026-01-11",
    holdings: [{ asset: "AAPL", weight: 1000, weekly_return: 0.03 }],
    summary: {
      total_return: 0.03,
      previous_week_return: -0.01,
      volatility_forecast_avg: 0.22,
      volatility_change: 0.02,
      dominant_regime: "risk-on",
      alpha_score_avg: 0.4,
      alpha_score_change: 0.05,
    },
    contributors: {
      top: [{ asset: "AAPL", contribution: 0.02 }],
      bottom: [{ asset: "MSFT", contribution: -0.01 }],
    },
    signal_performance: { hit_rate: 0.65, alpha: 0.02, ml_precision: 0.7, ml_recall: 0.55, sample_size: 14 },
    risk_and_regime: {
      regime_history: [],
      regime_transitions: [{ date: "2026-01-08", from: "risk-on", to: "risk-off" }],
      stress_events: 2,
      correlation_spike_events: 1,
      expected_drawdown_avg: -0.06,
      expected_drawdown_change: 0.01,
    },
    factor_drift: { average_drift_score: 0.12, drift_by_asset: { AAPL: 0.1, MSFT: 0.14 } },
    alpha_rankings: [],
    generated_at: "2026-01-11T23:00:00Z",
    ai_analysis: {
      narrative_summary: "Portfolio gained 3.00% over the week.",
      key_insights: ["Portfolio gained 3.00% over the week."],
      recommended_actions: ["Review MSFT, the week's weakest contributor."],
      regime_outlook: "Portfolio spent the week predominantly in a 'risk-on' regime.",
      risk_commentary: "2 stress event(s) and 1 correlation spike(s) flagged.",
      top_three_this_week: ["Portfolio +3.00% for the week.", "AAPL was the top contributor."],
    },
  },
};

vi.mock("../../hooks/useWeeklyReport", () => ({
  useWeeklyReport: () => ({
    latest: weeklyReport,
    history: [weeklyReport],
    analysis: {
      week_start: "2026-01-05",
      week_end: "2026-01-11",
      narrative_summary: weeklyReport.report.ai_analysis.narrative_summary,
      key_insights: weeklyReport.report.ai_analysis.key_insights,
      recommended_actions: weeklyReport.report.ai_analysis.recommended_actions,
      regime_outlook: weeklyReport.report.ai_analysis.regime_outlook,
      risk_commentary: weeklyReport.report.ai_analysis.risk_commentary,
      top_three_this_week: weeklyReport.report.ai_analysis.top_three_this_week,
    },
    loading: false,
    runningReport: false,
    error: null,
    connected: true,
    runNow: vi.fn(),
    refresh: vi.fn(),
  }),
}));

describe("WeeklyReportPage", () => {
  it("renders all six panels with report and AI analysis data", async () => {
    render(
      <MemoryRouter>
        <WeeklyReportPage />
      </MemoryRouter>,
    );

    expect(screen.getByText("Weekly Report")).toBeInTheDocument();
    await waitFor(() => expect(screen.getByRole("combobox")).toHaveValue("1"));
    expect(screen.getByText("Weekly Summary")).toBeInTheDocument();
    expect(screen.getByText("Report Data Coverage")).toBeInTheDocument();
    expect(screen.getByText("Open holdings")).toBeInTheDocument();
    expect(screen.getByText("Holdings with weekly prices")).toBeInTheDocument();
    expect(screen.getByText("Signal observations")).toBeInTheDocument();
    expect(screen.getByText("Top Contributors")).toBeInTheDocument();
    expect(screen.getByText("Signal Performance")).toBeInTheDocument();
    expect(screen.getByText("Risk & Regime")).toBeInTheDocument();
    expect(screen.getByText("Factor Drift")).toBeInTheDocument();
    expect(screen.getByText("AI Weekly Analyst")).toBeInTheDocument();

    expect(screen.getByText("+3.00%")).toBeInTheDocument(); // total return
    expect(screen.getAllByText(/risk-on/).length).toBeGreaterThan(0); // dominant regime (also mentioned in the AI outlook)
    expect(screen.getAllByText("AAPL").length).toBeGreaterThan(0);
    expect(screen.getAllByText("MSFT").length).toBeGreaterThan(0);
    expect(screen.getByText("risk-off")).toBeInTheDocument(); // regime transition
    expect(screen.getByText(/Portfolio gained 3.00%/)).toBeInTheDocument();
    expect(screen.getByText(/Review MSFT/)).toBeInTheDocument();
  });

  it("shows the week's date range", () => {
    render(
      <MemoryRouter>
        <WeeklyReportPage />
      </MemoryRouter>,
    );

    expect(screen.getByText(/Week of 2026-01-05 to 2026-01-11/)).toBeInTheDocument();
  });
});
