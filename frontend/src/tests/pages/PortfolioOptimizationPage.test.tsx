import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { PortfolioOptimizationPage } from "../../pages/PortfolioOptimizationPage";

vi.mock("../../hooks/usePortfolio", () => ({
  useAccounts: () => ({
    accounts: [{ id: 1, name: "Main", broker: null, base_currency: "USD", created_at: "2026-01-01T00:00:00Z" }],
    loading: false,
    error: null,
    refetch: vi.fn(),
  }),
}));

const optimizationResult = {
  id: "opt-1",
  portfolio_id: 1,
  date: "2026-01-11",
  method: "mean_variance" as const,
  optimal_weights: { AAPL: 0.6, MSFT: 0.4 },
  current_weights: { AAPL: 0.5, MSFT: 0.5 },
  factor_exposures: { market: 1.15 },
  alpha_scores: { AAPL: 0.42, MSFT: 0.1 },
  regime_context: "risk-on",
  regime_adjustment: "'risk-on' regime detected; risk aversion reduced to 0.5x to favor expected-return capture.",
  factor_adjustment: "Net market beta targeted at 1.00; achieved 1.15.",
  constraints_applied: {},
  notes: [],
  symbols_used: ["AAPL", "MSFT"],
  symbols_excluded: [],
  risk_metrics: {
    expected_return: 0.09,
    expected_volatility: 0.18,
    sharpe_ratio: 0.5,
    expected_drawdown: -0.12,
    worst_case_drawdown_95pct: -0.25,
    risk_target: 0.2,
    risk_target_met: true,
  },
  rebalance: {
    trades: [
      { asset: "AAPL", current_weight: 0.5, target_weight: 0.6, delta_weight: 0.1, action: "BUY" as const, trade_value: 100 },
      { asset: "MSFT", current_weight: 0.5, target_weight: 0.4, delta_weight: -0.1, action: "SELL" as const, trade_value: -100 },
    ],
    turnover: 0.1,
    estimated_cost: 0.5,
    cost_bps_assumption: 5.0,
    portfolio_value: 1000.0,
  },
  created_at: "2026-01-11T00:00:00Z",
};

vi.mock("../../hooks/usePortfolioOptimization", () => ({
  usePortfolioOptimization: () => ({
    latest: optimizationResult,
    history: [optimizationResult],
    analysis: {
      date: "2026-01-11",
      allocation_rationale: "The mean-variance optimizer allocated across 2 asset(s).",
      risk_commentary: "Expected drawdown: -12.00%. Sharpe ratio: 0.50.",
      factor_commentary: "Portfolio net market beta is 1.15.",
      regime_alignment: "Optimization reflects a 'risk-on' regime.",
      top_recommended_adjustments: ["BUY AAPL (+10.0% weight change)", "SELL MSFT (-10.0% weight change)"],
    },
    loading: false,
    runningOptimization: false,
    error: null,
    runOptimization: vi.fn(),
    refresh: vi.fn(),
  }),
}));

describe("PortfolioOptimizationPage", () => {
  it("renders all five panels with optimization and AI analysis data", () => {
    render(
      <MemoryRouter>
        <PortfolioOptimizationPage />
      </MemoryRouter>,
    );

    expect(screen.getByText("Portfolio Optimization & Allocation")).toBeInTheDocument();
    expect(screen.getByText("Optimal Allocation")).toBeInTheDocument();
    expect(screen.getByText("Risk Metrics")).toBeInTheDocument();
    expect(screen.getByText("Alpha-Informed Allocation")).toBeInTheDocument();
    expect(screen.getByText("Rebalancing")).toBeInTheDocument();
    expect(screen.getByText("AI Allocation Analyst")).toBeInTheDocument();

    expect(screen.getAllByText("AAPL").length).toBeGreaterThan(0);
    expect(screen.getAllByText("MSFT").length).toBeGreaterThan(0);
    expect(screen.getAllByText(/risk-on/).length).toBeGreaterThan(0);
    expect(screen.getByText(/mean-variance optimizer/)).toBeInTheDocument();
    expect(screen.getByText(/BUY AAPL/)).toBeInTheDocument();
  });

  it("shows the rebalancing trades with buy/sell actions", () => {
    render(
      <MemoryRouter>
        <PortfolioOptimizationPage />
      </MemoryRouter>,
    );

    expect(screen.getByText("BUY")).toBeInTheDocument();
    expect(screen.getByText("SELL")).toBeInTheDocument();
  });
});
