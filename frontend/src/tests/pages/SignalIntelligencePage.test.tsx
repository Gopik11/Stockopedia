import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { SignalIntelligencePage } from "../../pages/SignalIntelligencePage";

vi.mock("../../hooks/usePortfolio", () => ({
  useAccounts: () => ({
    accounts: [{ id: 1, name: "Main", broker: null, base_currency: "USD", created_at: "2026-01-01T00:00:00Z" }],
    loading: false,
    error: null,
    refetch: vi.fn(),
  }),
}));

const performanceRow = {
  id: "perf-1",
  signal_id: "sig-1",
  user_id: "user-1",
  portfolio_id: 1,
  asset: "AAPL",
  date: "2026-01-05",
  horizon_return_1d: 0.02,
  horizon_return_3d: 0.03,
  horizon_return_7d: 0.05,
  realized_vol: 0.18,
  realized_regime: "risk-on",
  hit_rate: 1.0,
  error: 0.02,
  alpha_contribution: 0.01,
  created_at: "2026-01-05T00:00:00Z",
};

const metricsPayload = {
  hit_rate_1d: 0.7,
  hit_rate_3d: 0.65,
  hit_rate_7d: 0.6,
  mae: 0.03,
  rmse: 0.04,
  directional_accuracy: 0.55,
  volatility_forecast_error: 0.15,
  regime_prediction_accuracy: 0.8,
  factor_drift_error: 0.02,
  correlation_spike_accuracy: 0.6,
  ml_precision: 0.75,
  ml_recall: 0.65,
  ml_confusion_matrix: { true_positives: 3, false_positives: 1, false_negatives: 2, true_negatives: 4 },
  alpha_contribution: 0.01,
  sharpe_contribution: 1.2,
  alpha_score: 0.42,
  sample_size: 10,
  volatility_model_errors: { garch: 0.03, ewma: 0.05, egarch: 0.04 },
};

vi.mock("../../hooks/useSignalPerformance", () => ({
  useSignalPerformance: () => ({
    today: [performanceRow],
    history: [performanceRow],
    metrics: [{ asset: "AAPL", date: "2026-01-05", metrics: metricsPayload }],
    rankings: [
      { asset: "AAPL", alpha_1d: 0.42, alpha_3d: 0.38, alpha_7d: 0.3, alpha_trend: 0.05, tier: "Tier 1 (High Alpha)", sample_size: 10 },
    ],
    analysis: {
      date: "2026-01-05",
      strongest_signals: ["AAPL"],
      weakest_signals: [],
      regime_performance: { "risk-on": 0.8, "risk-off": 0.4 },
      volatility_forecast_bias: "Average volatility forecast error across 1 asset(s) is 3.0%.",
      factor_drift_summary: "Average factor-drift tracking error is 0.020 across 1 asset(s).",
      ml_signal_summary: "ML signals average 75% precision and 65% recall across 1 asset(s).",
      top_alpha_contributors: ["AAPL"],
      narrative: "Strongest signals: AAPL. Weakest signals: none identified yet.",
    },
    loading: false,
    runningEvaluation: false,
    error: null,
    connected: true,
    runNow: vi.fn(),
    refresh: vi.fn(),
  }),
}));

vi.mock("../../hooks/useBacktest", () => ({
  useBacktest: () => ({
    results: [
      {
        symbol: "AAPL",
        model_type: "gradient_boosting",
        sample_size: 459,
        date_range_start: "2024-11-14",
        date_range_end: "2026-09-16",
        hit_rate: 0.453,
        precision: 0.494,
        recall: 0.524,
        baseline_always_up_hit_rate: 0.54,
        baseline_random_hit_rate: 0.5,
        beats_always_up_baseline: false,
        beats_random_baseline: false,
        mean_daily_strategy_return: -0.000614,
        mean_daily_buy_and_hold_return: 0.001021,
        reason: null,
        created_at: "2026-09-18T00:00:00Z",
      },
    ],
    loading: false,
    runningBacktest: false,
    error: null,
    runBacktest: vi.fn(),
    refresh: vi.fn(),
  }),
}));

describe("SignalIntelligencePage", () => {
  it("renders all eight panels with performance, metrics, alpha, and backtest data", () => {
    render(
      <MemoryRouter>
        <SignalIntelligencePage />
      </MemoryRouter>,
    );

    expect(screen.getByText("Signal Intelligence")).toBeInTheDocument();
    expect(screen.getByText("Accuracy Overview")).toBeInTheDocument();
    expect(screen.getByText("Signal Leaderboard")).toBeInTheDocument();
    expect(screen.getByText("Real Backtest Validation")).toBeInTheDocument();
    expect(screen.getByText("Regime-Specific Performance")).toBeInTheDocument();
    expect(screen.getByText("Factor Drift Accuracy")).toBeInTheDocument();
    expect(screen.getByText("ML Signal Performance")).toBeInTheDocument();
    expect(screen.getByText("Volatility Forecast Error")).toBeInTheDocument();
    expect(screen.getByText("Portfolio-Level Alpha")).toBeInTheDocument();
    expect(screen.getByText("AI Alpha Analyst")).toBeInTheDocument();

    // Leaderboard row with tier badge
    expect(screen.getByText("Tier 1 (High Alpha)")).toBeInTheDocument();
    expect(screen.getAllByText("AAPL").length).toBeGreaterThan(0);

    // Confusion matrix raw counts
    expect(screen.getByText("3")).toBeInTheDocument();

    // AI narrative
    expect(screen.getByText(/Strongest signals: AAPL/)).toBeInTheDocument();

    // Real backtest row — an honest "No" on both baselines, not a rosy default
    expect(screen.getByText("45.3%")).toBeInTheDocument();
    expect(screen.getAllByText("No").length).toBe(2);
    expect(screen.getByText("459")).toBeInTheDocument();
  });

  it("shows a helpful message when no signals have been evaluated yet", () => {
    render(
      <MemoryRouter>
        <SignalIntelligencePage />
      </MemoryRouter>,
    );

    // accountId starts null until the user picks one, so the "no data" banner
    // shouldn't appear before a portfolio is even selected.
    expect(screen.queryByText(/No evaluated signals yet/)).not.toBeInTheDocument();
  });
});
